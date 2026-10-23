import base64
import logging
import time
from collections import defaultdict, deque
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from voice_service.asr import (
    ASRUnavailableError,
    SUPPORTED_AUDIO_TYPES,
    get_asr_status,
    transcribe_audio_bytes,
)
from voice_service.cache import (
    DEFAULT_SPEAKER,
    VOICE_OPTIONS,
    greeting_spoken_key,
    normalize_speaker,
    static_audio_url,
    static_pack_available,
    static_pack_dir,
    public_static_base,
)
from voice_service.brain import brain_status
from voice_service.orchestrator import has_session_cookie, process_transcript
from voice_service.schemas import TranscriptRequest, VoiceActionResult
from voice_service import sarvam
from voice_service.tts import (
    get_tts_status,
    greeting_audio_text,
    greeting_text,
    synthesize,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice-api")
MAX_AUDIO_SIZE_BYTES = 10 * 1024 * 1024
RATE_LIMIT_WINDOW_SECONDS = 300
RATE_LIMIT_REQUESTS = 30
_rate_limit_store: dict[str, deque[float]] = defaultdict(deque)


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    language_hint: str | None = None
    speaker: str | None = None


class GreetingRequest(BaseModel):
    name: str = Field(default="there", max_length=120)
    language_hint: str | None = None
    speaker: str | None = None
    speak: bool = True


def _identity_key(request: Request) -> str:
    cookie_header = request.headers.get("cookie", "")
    if has_session_cookie(cookie_header):
        return f"cookie:{hash(cookie_header)}"
    return f"ip:{request.client.host if request.client else 'unknown'}"


def _enforce_rate_limit(identity: str) -> None:
    now = time.time()
    entries = _rate_limit_store[identity]
    while entries and now - entries[0] > RATE_LIMIT_WINDOW_SECONDS:
        entries.popleft()
    if len(entries) >= RATE_LIMIT_REQUESTS:
        raise HTTPException(status_code=429, detail="Voice API rate limit exceeded. Please retry in a few minutes.")
    entries.append(now)


@router.get("/status")
async def voice_status() -> dict:
    tts = get_tts_status()
    pack = static_pack_dir()
    return {
        "enabled": True,
        "agent": {"name": "Disha", "brand": "DataKru's Disha"},
        "transcript_endpoint": True,
        "audio_upload": True,
        "audio_content_types": sorted(SUPPORTED_AUDIO_TYPES),
        "audio_max_bytes": MAX_AUDIO_SIZE_BYTES,
        "rate_limit": {
            "window_seconds": RATE_LIMIT_WINDOW_SECONDS,
            "requests": RATE_LIMIT_REQUESTS,
        },
        "privacy": {
            "stores_raw_audio": False,
            "stores_transcript_by_default": False,
        },
        "asr": get_asr_status(),
        "tts": tts.get("status", "not_configured"),
        "tts_detail": tts,
        "voice_options": [
            {"id": key, **value}
            for key, value in VOICE_OPTIONS.items()
        ],
        "default_voice": DEFAULT_SPEAKER,
        "static_pack": {
            "available": static_pack_available(pack),
            "base_url": public_static_base(),
        },
        "nlu": "sarvam_tools_with_rule_fallback" if brain_status().get("enabled") else "rule_based_allowlist",
        "brain": brain_status(),
    }


@router.post("/greeting")
async def voice_greeting(body: GreetingRequest, request: Request) -> dict:
    """Personalized text + static audio_url (no Sarvam for greeting)."""
    _enforce_rate_limit(_identity_key(request))
    text = greeting_text(body.name, body.language_hint)
    spoken = greeting_audio_text(body.language_hint)
    speaker = normalize_speaker(body.speaker)
    key = greeting_spoken_key(body.language_hint, speaker)
    audio_url = static_audio_url(key)
    result: dict = {
        "ok": True,
        "agent": "Disha",
        "message": text,
        "spoken_message": spoken,
        "language": body.language_hint or "en",
        "speaker": speaker,
        "tts": bool(audio_url),
        "audio_url": audio_url,
        "audio_base64": None,
        "audio_content_type": "audio/wav" if audio_url else None,
        "audio_source": "static" if audio_url else None,
    }
    if not body.speak:
        return result
    # Prefer URL (served by app static). Optionally embed bytes if client asks later.
    if not audio_url:
        # Last resort: try synthesize generic line (cache/static/sarvam)
        try:
            audio = synthesize(
                spoken,
                language_hint=body.language_hint,
                speaker=speaker,
            )
            result["tts"] = True
            result["audio_base64"] = base64.b64encode(audio).decode("ascii")
            result["audio_content_type"] = "audio/wav"
            result["audio_source"] = "fallback"
        except Exception as exc:
            logger.info("Greeting audio unavailable: %s", exc)
            result["tts_error"] = str(exc)
    return result


@router.post("/tts")
async def voice_tts(body: TtsRequest, request: Request):
    """Synthesize speech via static pack → disk cache → Sarvam."""
    _enforce_rate_limit(_identity_key(request))
    # Allow static/cache without Sarvam
    try:
        audio = synthesize(
            body.text,
            language_hint=body.language_hint,
            speaker=body.speaker,
        )
    except (sarvam.SarvamError, RuntimeError) as exc:
        # Static-only success path already handled inside synthesize when matched
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=audio, media_type="audio/wav")


@router.post("/transcript", response_model=VoiceActionResult)
async def voice_transcript(body: TranscriptRequest, request: Request) -> VoiceActionResult:
    cookie_header = request.headers.get("cookie")
    _enforce_rate_limit(_identity_key(request))
    request_id = f"voice-{uuid4().hex[:12]}"
    logger.info("voice transcript request_id=%s", request_id)
    result = await process_transcript(
        body.text,
        cookie_header=cookie_header,
        confirm=body.confirm,
        resume=body.resume,
        request_id=request_id,
        language=body.language_hint,
    )
    logger.info("voice transcript result request_id=%s intent=%s ok=%s", request_id, result.intent, result.ok)
    return result


@router.post("/audio", response_model=VoiceActionResult)
async def voice_audio(
    request: Request,
    file: UploadFile = File(...),
    confirm: bool = Form(default=False),
    language_hint: str | None = Form(default=None),
) -> VoiceActionResult:
    _enforce_rate_limit(_identity_key(request))
    request_id = f"voice-{uuid4().hex[:12]}"
    payload = await file.read()
    if len(payload) > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="Audio file is too large for the voice endpoint.")

    try:
        transcript = transcribe_audio_bytes(
            payload,
            filename=file.filename,
            content_type=file.content_type,
            language_hint=language_hint,
        )
    except ASRUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    result = await process_transcript(
        transcript["text"],
        cookie_header=request.headers.get("cookie"),
        confirm=confirm,
        request_id=request_id,
        language=transcript.get("language") or language_hint,
    )
    result.data = {**(result.data or {}), "asr": transcript}
    return result
