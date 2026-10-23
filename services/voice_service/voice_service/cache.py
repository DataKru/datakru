"""Static voice pack + disk cache for Disha TTS (hybrid: free static + cached Sarvam)."""
from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

VOICE_OPTIONS = {
    "ritu": {"label": "Ritu", "description": "Warm"},
    "priya": {"label": "Priya", "description": "Clear"},
    "shubh": {"label": "Shubh", "description": "Neutral"},
}
DEFAULT_SPEAKER = "ritu"

# Spoken lines (no personalization) — match static/voice/disha/*.wav
STATIC_LINES = {
    "hello_en": (
        "Hello. I'm Disha — DataKru's data agent. "
        "Tell me what you need — quality checks, pipelines, or lineage — and I'll guide you."
    ),
    "hello_hi": (
        "Namaste. Main Disha hoon — DataKru ki data agent. "
        "Batao kya chahiye — quality checks, pipelines, ya lineage — main guide karungi."
    ),
    "help_en": (
        "You can ask me to run data quality, run a pipeline, summarize EDA, "
        "look up lineage, or list dashboards. Use a path like uploads/sample.csv."
    ),
    "help_hi": (
        "Aap mujhse data quality, pipeline, EDA summary, lineage, ya dashboards maang sakte ho. "
        "Path aise do: uploads/sample.csv."
    ),
    "confirm_en": "I am ready to continue. Review the transcript and confirm to run this action.",
    "confirm_hi": "Main ready hoon. Transcript check karke Confirm dabao — tabhi action chalega.",
    "success_en": "Done. The action completed successfully.",
    "success_hi": "Ho gaya. Action successfully complete ho gaya.",
}


def _repo_static_disha() -> Path:
    # Prefer explicit env, then container path, then repo-relative paths when present.
    here = Path(__file__).resolve()
    candidates: list[Path] = []
    env_dir = os.getenv("VOICE_STATIC_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.append(Path("/app/static/voice/disha"))
    # Local/dev layouts: .../voice_service/voice_service/cache.py or .../services/...
    for idx in (2, 3, 4):
        if len(here.parents) > idx:
            candidates.append(here.parents[idx] / "static" / "voice" / "disha")
    for path in candidates:
        if (path / "hello_en.wav").is_file() or (path / "hello_en_ritu.wav").is_file():
            return path
    return Path("/app/static/voice/disha")


def static_pack_dir() -> Path:
    return _repo_static_disha()


def public_static_base() -> str:
    return os.getenv("VOICE_PUBLIC_STATIC_BASE", "/static/voice/disha").rstrip("/")


def cache_dir() -> Path:
    root = Path(os.getenv("VOICE_CACHE_DIR", "data/voice_cache"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _lang_key(language_hint: Optional[str]) -> str:
    lang = (language_hint or "en").lower().strip()
    if lang.startswith("hi") or lang == "hinglish":
        return "hi"
    return "en"


def static_pack_available(pack_dir: Optional[Path] = None) -> bool:
    pack = pack_dir or static_pack_dir()
    if (pack / "hello_en.wav").is_file():
        return True
    return any(pack.glob("hello_en_*.wav"))


def normalize_speaker(speaker: Optional[str]) -> str:
    value = (speaker or os.getenv("SARVAM_TTS_SPEAKER", DEFAULT_SPEAKER)).lower().strip()
    return value if value in VOICE_OPTIONS else DEFAULT_SPEAKER


def greeting_spoken_key(
    language_hint: Optional[str] = None,
    speaker: Optional[str] = None,
) -> str:
    return f"hello_{_lang_key(language_hint)}_{normalize_speaker(speaker)}"


def greeting_spoken_text(language_hint: Optional[str] = None) -> str:
    return STATIC_LINES[f"hello_{_lang_key(language_hint)}"]


def static_audio_url(key: str) -> Optional[str]:
    path = static_pack_dir() / f"{key}.wav"
    if not path.is_file():
        return None
    return f"{public_static_base()}/{key}.wav"


def static_audio_bytes(key: str) -> Optional[bytes]:
    path = static_pack_dir() / f"{key}.wav"
    if not path.is_file():
        return None
    return path.read_bytes()


def match_static_key(text: str, language_hint: Optional[str] = None) -> Optional[str]:
    """If text matches a known static line, return pack key."""
    normalized = " ".join((text or "").split()).strip().lower()
    if not normalized:
        return None
    lang = _lang_key(language_hint)
    for key, line in STATIC_LINES.items():
        if not key.endswith(f"_{lang}"):
            continue
        if " ".join(line.split()).strip().lower() == normalized:
            return key
    # Also match when language_hint empty: try both
    if not language_hint:
        for key, line in STATIC_LINES.items():
            if " ".join(line.split()).strip().lower() == normalized:
                return key
    return None


def cache_key(text: str, language_hint: Optional[str], speaker: str) -> str:
    raw = f"{(text or '').strip()}|{_lang_key(language_hint)}|{speaker.lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cache_get(text: str, language_hint: Optional[str] = None, speaker: str = "shubh") -> Optional[bytes]:
    key = cache_key(text, language_hint, speaker)
    path = cache_dir() / f"{key}.wav"
    if path.is_file():
        logger.info("voice cache hit key=%s", key[:12])
        return path.read_bytes()
    return None


def cache_put(text: str, audio: bytes, language_hint: Optional[str] = None, speaker: str = "shubh") -> Path:
    key = cache_key(text, language_hint, speaker)
    path = cache_dir() / f"{key}.wav"
    path.write_bytes(audio)
    logger.info("voice cache store key=%s bytes=%s", key[:12], len(audio))
    return path


def resolve_tts_audio(
    text: str,
    *,
    language_hint: Optional[str] = None,
    synthesize_fn=None,
    speaker: Optional[str] = None,
) -> tuple[bytes, str]:
    """
    Returns (audio_bytes, source) where source is static|cache|sarvam.
    synthesize_fn(text, language_hint) -> bytes when needed.
    """
    speaker = normalize_speaker(speaker)
    static_key = match_static_key(text, language_hint)
    if static_key:
        audio = static_audio_bytes(f"{static_key}_{speaker}")
        if not audio:
            # Backwards-compatible alias generated for the default voice.
            audio = static_audio_bytes(static_key)
        if audio:
            return audio, "static"

    cached = cache_get(text, language_hint, speaker)
    if cached:
        return cached, "cache"

    if synthesize_fn is None:
        raise RuntimeError(
            "No static match, no cache hit, and no synthesizer (set SARVAM_API_KEY)."
        )
    audio = synthesize_fn(text, language_hint=language_hint)
    cache_put(text, audio, language_hint, speaker)
    return audio, "sarvam"
