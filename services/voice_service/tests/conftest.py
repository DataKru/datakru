import os
from pathlib import Path

import pytest

VOICE_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _rules_engine(monkeypatch):
    """Keep unit tests on the allowlist parser unless a test opts into the brain."""
    monkeypatch.setenv("VOICE_BRAIN", "off")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.delenv("SARVAM_API_SUBSCRIPTION_KEY", raising=False)


@pytest.fixture
def session_dir(tmp_path, monkeypatch):
    cache = tmp_path / "voice_cache"
    cache.mkdir()
    monkeypatch.setenv("VOICE_CACHE_DIR", str(cache))
    return cache


@pytest.fixture
def cookie():
    return "session_token=disha-pytest"
