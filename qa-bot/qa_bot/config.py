from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_QA_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_QA_ROOT / ".env")


@dataclass(frozen=True)
class QaConfig:
    base_url: str
    voice_url: str
    username: str
    password: str
    session_cookie: str
    google_api_key: str
    gemini_model: str
    headless: bool
    slow_mo_ms: int
    screenshot_dir: Path
    report_dir: Path


def load_config() -> QaConfig:
    base = os.getenv("DATAKRU_BASE_URL", "https://datakru.com").rstrip("/")
    voice = os.getenv("DATAKRU_VOICE_URL", f"{base}/voice-api").rstrip("/")
    screenshot_dir = Path(os.getenv("QA_SCREENSHOT_DIR", _QA_ROOT / "artifacts/screenshots"))
    report_dir = Path(os.getenv("QA_REPORT_DIR", _QA_ROOT / "artifacts/reports"))
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    return QaConfig(
        base_url=base,
        voice_url=voice,
        username=os.getenv("DATAKRU_QA_USERNAME", ""),
        password=os.getenv("DATAKRU_QA_PASSWORD", ""),
        session_cookie=os.getenv("DATAKRU_SESSION_COOKIE", ""),
        google_api_key=os.getenv("GOOGLE_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_VISION_MODEL", "gemini-2.0-flash"),
        headless=os.getenv("QA_HEADLESS", "true").lower() in ("1", "true", "yes"),
        slow_mo_ms=int(os.getenv("QA_SLOW_MO_MS", "0")),
        screenshot_dir=screenshot_dir,
        report_dir=report_dir,
    )
