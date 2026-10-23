"""TTS status + synthesize helpers (hybrid static/cache + optional Sarvam)."""
from __future__ import annotations

import os
from typing import Optional

from voice_service import sarvam
from voice_service.cache import (
    DEFAULT_SPEAKER,
    greeting_spoken_text,
    normalize_speaker,
    resolve_tts_audio,
)


def get_tts_status() -> dict:
    configured = sarvam.is_configured()
    enabled = os.getenv("VOICE_TTS_ENABLED", "true").lower() == "true"
    provider = os.getenv("VOICE_TTS_PROVIDER", "sarvam")
    hybrid = True
    if not enabled:
        return {
            "provider": provider,
            "enabled": False,
            "configured": configured,
            "hybrid": hybrid,
            "status": "disabled",
        }
    if configured and provider == "sarvam":
        return {
            "provider": "sarvam",
            "enabled": True,
            "configured": True,
            "hybrid": hybrid,
            "status": "sarvam",
            "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
            "speaker": normalize_speaker(os.getenv("SARVAM_TTS_SPEAKER")),
        }
    return {
        "provider": "static_hybrid",
        "enabled": True,
        "configured": configured,
        "hybrid": hybrid,
        "status": "static",
        "speaker": normalize_speaker(os.getenv("SARVAM_TTS_SPEAKER")),
    }


def synthesize(
    text: str,
    language_hint: Optional[str] = None,
    speaker: Optional[str] = None,
) -> bytes:
    """Prefer static/cache; call Sarvam only on miss when configured."""
    status = get_tts_status()
    selected_speaker = normalize_speaker(
        speaker or status.get("speaker") or os.getenv("SARVAM_TTS_SPEAKER", DEFAULT_SPEAKER)
    )

    def _sarvam(t: str, language_hint: Optional[str] = None) -> bytes:
        if not sarvam.is_configured():
            raise sarvam.SarvamError(
                "TTS cache miss and SARVAM_API_KEY is not configured."
            )
        return sarvam.synthesize_speech(
            t,
            language_hint=language_hint,
            speaker=selected_speaker,
        )

    audio, _source = resolve_tts_audio(
        text,
        language_hint=language_hint,
        synthesize_fn=_sarvam if sarvam.is_configured() else None,
        speaker=selected_speaker,
    )
    return audio


def greeting_text(name: str, language_hint: Optional[str] = None) -> str:
    """Personalized greeting for the chat UI (text)."""
    display = (name or "").strip() or "there"
    display = display.split()[0]
    lang = (language_hint or "en").lower()
    if lang.startswith("hi") or lang == "hinglish":
        return (
            f"Namaste {display}. Main Disha hoon — DataKru ki data agent. "
            "Batao kya chahiye — quality checks, pipelines, ya lineage — main guide karungi."
        )
    return (
        f"Hello {display}. I'm Disha — DataKru's data agent. "
        "Tell me what you need — quality checks, pipelines, or lineage — and I'll guide you."
    )


def greeting_audio_text(language_hint: Optional[str] = None) -> str:
    """Generic spoken greeting (matches static WAV pack)."""
    return greeting_spoken_text(language_hint)
