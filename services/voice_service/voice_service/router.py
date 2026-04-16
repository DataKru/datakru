import logging
import time
from collections import defaultdict, deque
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from voice_service.asr import (
    ASRUnavailableError,
    SUPPORTED_AUDIO_TYPES,
    get_asr_status,
    transcribe_audio_bytes,
)
from voice_service.orchestrator import has_session_cookie, process_transcript
from voice_service.schemas import TranscriptRequest, VoiceActionResult

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice-api")
MAX_AUDIO_SIZE_BYTES = 10 * 1024 * 1024
RATE_LIMIT_WINDOW_SECONDS = 300
RATE_LIMIT_REQUESTS = 30
_rate_limit_store: dict[str, deque[float]] = defaultdict(deque)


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
    return {
        "enabled": True,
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
        "tts": "not_configured",
        "nlu": "rule_based_allowlist",
    }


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
        language=transcript.get("language"),
    )
    result.data = {**(result.data or {}), "asr": transcript}
    return result
