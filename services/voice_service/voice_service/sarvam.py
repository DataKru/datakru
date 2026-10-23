"""Thin Sarvam AI speech adapter (TTS + STT). Fail-soft when SARVAM_API_KEY is missing."""
from __future__ import annotations

import base64
import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_CHAT_URL = "https://api.sarvam.ai/v1/chat/completions"

# Map UI language hints → Sarvam BCP-47
_LANG_MAP = {
    "en": "en-IN",
    "en-in": "en-IN",
    "en-IN": "en-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "hi-IN": "hi-IN",
    "hinglish": "en-IN",
}


def sarvam_api_key() -> Optional[str]:
    return os.getenv("SARVAM_API_KEY") or os.getenv("SARVAM_API_SUBSCRIPTION_KEY") or None


def is_configured() -> bool:
    return bool(sarvam_api_key())


def map_language_code(language_hint: Optional[str]) -> str:
    if not language_hint:
        return "en-IN"
    return _LANG_MAP.get(language_hint.strip(), language_hint if "-" in language_hint else "en-IN")


class SarvamError(RuntimeError):
    """Raised when a Sarvam API call fails."""


def synthesize_speech(
    text: str,
    *,
    language_hint: Optional[str] = None,
    speaker: Optional[str] = None,
) -> bytes:
    """Return WAV/MP3 audio bytes from Sarvam TTS. Raises SarvamError on failure."""
    key = sarvam_api_key()
    if not key:
        raise SarvamError("SARVAM_API_KEY is not configured")
    text = (text or "").strip()
    if not text:
        raise SarvamError("Empty text for TTS")
    # bulbul:v3 max ~2500 chars
    if len(text) > 2400:
        text = text[:2400]

    model = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3")
    payload = {
        "text": text,
        "target_language_code": map_language_code(language_hint),
        "speaker": (speaker or os.getenv("SARVAM_TTS_SPEAKER", "shubh")).lower(),
        "model": model,
        "pace": float(os.getenv("SARVAM_TTS_PACE", "1.0")),
    }
    # API field is language_code in current docs
    body = {
        "text": payload["text"],
        "language_code": payload["target_language_code"],
        "speaker": payload["speaker"],
        "model": payload["model"],
        "pace": payload["pace"],
    }

    timeout = float(os.getenv("SARVAM_TIMEOUT_SECONDS", "30"))
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                SARVAM_TTS_URL,
                headers={
                    "api-subscription-key": key,
                    "Content-Type": "application/json",
                },
                json=body,
            )
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        logger.warning("Sarvam TTS HTTP error: %s", exc)
        raise SarvamError(f"Sarvam TTS request failed: {exc}") from exc

    audios = data.get("audios") or []
    if not audios:
        raise SarvamError("Sarvam TTS returned no audio")
    try:
        return base64.b64decode(audios[0])
    except Exception as exc:
        raise SarvamError("Failed to decode Sarvam TTS audio") from exc


def transcribe_audio(
    audio_bytes: bytes,
    *,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    language_hint: Optional[str] = None,
) -> dict:
    """Transcribe audio via Sarvam STT. Returns {text, language, provider, model}."""
    key = sarvam_api_key()
    if not key:
        raise SarvamError("SARVAM_API_KEY is not configured")
    if not audio_bytes:
        raise SarvamError("Empty audio for STT")

    model = os.getenv("SARVAM_STT_MODEL", "saaras:v3")
    lang = map_language_code(language_hint) if language_hint else None
    timeout = float(os.getenv("SARVAM_TIMEOUT_SECONDS", "45"))
    name = filename or "voice-input.webm"
    mime = content_type or "application/octet-stream"

    files = {"file": (name, audio_bytes, mime)}
    data: dict[str, str] = {"model": model, "mode": "transcribe"}
    if lang:
        data["language_code"] = lang

    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                SARVAM_STT_URL,
                headers={"api-subscription-key": key},
                files=files,
                data=data,
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        logger.warning("Sarvam STT HTTP error: %s", exc)
        raise SarvamError(f"Sarvam STT request failed: {exc}") from exc

    text = (payload.get("transcript") or "").strip()
    return {
        "text": text,
        "language": payload.get("language_code") or language_hint or "unknown",
        "language_probability": payload.get("language_probability"),
        "provider": "sarvam",
        "model": model,
    }


def chat_completions(
    *,
    messages: list[dict],
    model: Optional[str] = None,
    tools: Optional[list[dict]] = None,
    tool_choice: Optional[str | dict] = None,
    temperature: float = 0.2,
    max_tokens: int = 512,
    reasoning_effort: Optional[str] = "low",
) -> dict:
    """OpenAI-compatible chat completions (tool calling for Disha brain)."""
    key = sarvam_api_key()
    if not key:
        raise SarvamError("SARVAM_API_KEY is not configured")

    body: dict = {
        "model": model or os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b"),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
        "n": 1,
    }
    if tools:
        body["tools"] = tools
    if tool_choice is not None:
        body["tool_choice"] = tool_choice
    # Explicit None disables reasoning; omit key only if unset.
    if reasoning_effort is None or str(reasoning_effort).lower() in ("none", "off", "false"):
        body["reasoning_effort"] = None
    else:
        body["reasoning_effort"] = reasoning_effort

    timeout = float(os.getenv("SARVAM_CHAT_TIMEOUT_SECONDS", os.getenv("SARVAM_TIMEOUT_SECONDS", "45")))
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                SARVAM_CHAT_URL,
                headers={
                    "Authorization": f"Bearer {key}",
                    "api-subscription-key": key,
                    "Content-Type": "application/json",
                },
                json=body,
            )
            if response.status_code >= 400:
                detail = response.text[:500]
                logger.warning("Sarvam chat HTTP %s: %s", response.status_code, detail)
                raise SarvamError(f"Sarvam chat request failed ({response.status_code}): {detail}")
            return response.json()
    except httpx.HTTPError as exc:
        logger.warning("Sarvam chat HTTP error: %s", exc)
        raise SarvamError(f"Sarvam chat request failed: {exc}") from exc

