import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Optional


class ASRUnavailableError(RuntimeError):
    """Raised when ASR cannot run in the current environment."""


SUPPORTED_LANGUAGE_HINTS = ["en", "hi", "hinglish"]
SUPPORTED_AUDIO_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
}


def normalize_audio_content_type(content_type: Optional[str]) -> Optional[str]:
    """Return the base MIME type, ignoring browser codec parameters."""
    if not content_type:
        return None
    return content_type.split(";", 1)[0].strip().lower() or None


def get_asr_status() -> dict:
    provider = os.getenv("VOICE_ASR_PROVIDER", "faster_whisper")
    enabled = os.getenv("VOICE_ASR_ENABLED", "false").lower() == "true"
    # Prefer Sarvam when key exists and provider is sarvam (or auto with key)
    from voice_service import sarvam

    if provider == "auto":
        provider = "sarvam" if sarvam.is_configured() else "faster_whisper"
    if provider == "sarvam":
        configured = sarvam.is_configured()
        # Enable Sarvam STT when key is present unless explicitly disabled
        if os.getenv("VOICE_ASR_ENABLED") is None and configured:
            enabled = True
        elif not configured:
            enabled = False
        return {
            "provider": "sarvam",
            "enabled": enabled and configured,
            "configured": configured,
            "model": os.getenv("SARVAM_STT_MODEL", "saaras:v3"),
            "supported_language_hints": SUPPORTED_LANGUAGE_HINTS,
        }

    model_name = os.getenv("VOICE_ASR_MODEL", "small")
    return {
        "provider": provider,
        "enabled": enabled,
        "model": model_name,
        "supported_language_hints": SUPPORTED_LANGUAGE_HINTS,
    }


@lru_cache(maxsize=1)
def _load_model():
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ASRUnavailableError(
            "ASR dependency not installed. Add faster-whisper to the environment to enable audio transcription."
        ) from exc

    return WhisperModel(
        os.getenv("VOICE_ASR_MODEL", "small"),
        device=os.getenv("VOICE_ASR_DEVICE", "cpu"),
        compute_type=os.getenv("VOICE_ASR_COMPUTE_TYPE", "int8"),
    )


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    language_hint: Optional[str] = None,
) -> dict:
    status = get_asr_status()
    if not status["enabled"]:
        raise ASRUnavailableError(
            "Audio transcription is disabled. Set VOICE_ASR_ENABLED=true "
            "(or configure SARVAM_API_KEY with VOICE_ASR_PROVIDER=sarvam) to enable speech-to-text."
        )
    content_type = normalize_audio_content_type(content_type)
    if content_type and content_type not in SUPPORTED_AUDIO_TYPES:
        raise ASRUnavailableError(f"Unsupported audio format: {content_type}")

    if status["provider"] == "sarvam":
        from voice_service import sarvam

        try:
            return sarvam.transcribe_audio(
                audio_bytes,
                filename=filename,
                content_type=content_type,
                language_hint=language_hint,
            )
        except sarvam.SarvamError as exc:
            raise ASRUnavailableError(str(exc)) from exc

    suffix = Path(filename or "voice-input.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
        handle.write(audio_bytes)
        temp_path = handle.name

    try:
        model = _load_model()
        language = None if not language_hint or language_hint == "hinglish" else language_hint
        segments, info = model.transcribe(
            temp_path,
            beam_size=1,
            vad_filter=True,
            language=language,
            condition_on_previous_text=False,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        return {
            "text": text,
            "language": getattr(info, "language", language_hint or "unknown"),
            "language_probability": getattr(info, "language_probability", None),
            "provider": status["provider"],
            "model": status["model"],
        }
    finally:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
