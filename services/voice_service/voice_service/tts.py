"""TTS status + synthesize helpers (Sarvam-backed, fail-soft)."""
from __future__ import annotations

import os
from typing import Optional

from voice_service import sarvam


def get_tts_status() -> dict:
    configured = sarvam.is_configured()
    enabled = os.getenv("VOICE_TTS_ENABLED", "true").lower() == "true"
    provider = os.getenv("VOICE_TTS_PROVIDER", "sarvam")
    if not configured or not enabled or provider != "sarvam":
        return {
            "provider": provider,
            "enabled": False,
            "configured": configured,
            "status": "not_configured" if not configured else "disabled",
        }
    return {
        "provider": "sarvam",
        "enabled": True,
        "configured": True,
        "status": "sarvam",
        "model": os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
        "speaker": os.getenv("SARVAM_TTS_SPEAKER", "shubh"),
    }


def synthesize(text: str, language_hint: Optional[str] = None) -> bytes:
    status = get_tts_status()
    if not status["enabled"]:
        raise sarvam.SarvamError("TTS is not configured. Set SARVAM_API_KEY to enable Disha voice.")
    return sarvam.synthesize_speech(text, language_hint=language_hint)


def greeting_text(name: str, language_hint: Optional[str] = None) -> str:
    display = (name or "").strip() or "there"
    # First name only for natural speech
    display = display.split()[0]
    lang = (language_hint or "en").lower()
    if lang.startswith("hi"):
        return (
            f"Namaste {display}. Main Disha hoon — DataKru ki data agent. "
            "Batao kya chahiye — quality checks, pipelines, ya lineage — main guide karungi."
        )
    return (
        f"Hello {display}. I'm Disha — DataKru's data agent. "
        "Tell me what you need — quality checks, pipelines, or lineage — and I'll guide you."
    )
