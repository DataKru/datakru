"""Live Disha checks against local app :8000 and voice :8001.

Skipped automatically when those servers are down.
Run: PYTHONPATH=services/voice_service pytest services/voice_service/tests/test_disha_live.py -m live
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib import error, parse, request
from http.cookiejar import CookieJar

import pytest

APP = "http://127.0.0.1:8000"
VOICE = "http://127.0.0.1:8001"
USER = "localtest"
PASSWORD = "localtest123"
CSV = "city,sku,units,score\nMumbai,A,10,10\nDelhi,B,5,\nPune,A,20,30\n"


def _probe(url: str) -> bool:
    try:
        with request.urlopen(url, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def _live_available() -> bool:
    return _probe(f"{APP}/health") and _probe(f"{VOICE}/health")


pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not _live_available(), reason="local app :8000 or voice :8001 is down"),
]


class LiveSession:
    def __init__(self):
        self.jar = CookieJar()
        self.opener = request.build_opener(request.HTTPCookieProcessor(self.jar))

    def call(self, url: str, method: str = "GET", data=None, headers=None, timeout=30):
        req = request.Request(url, data=data, headers=headers or {}, method=method)
        try:
            with self.opener.open(req, timeout=timeout) as resp:
                return resp.status, resp.read()
        except error.HTTPError as exc:
            return exc.code, exc.read()

    def login(self):
        form = parse.urlencode({"username": USER, "password": PASSWORD}).encode()
        status, _ = self.call(
            f"{APP}/auth/login",
            method="POST",
            data=form,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert status in {200, 302}, f"login failed: {status}"
        assert any(cookie.name == "session_token" for cookie in self.jar)

    def upload(self, path: Path):
        boundary = "----DkLiveBoundary"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
            f"Content-Type: text/csv\r\n\r\n"
            f"{path.read_text()}\r\n"
            f"--{boundary}--\r\n"
        ).encode()
        status, raw = self.call(
            f"{APP}/api/ingestion/upload-file",
            method="POST",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        payload = json.loads(raw.decode())
        assert status == 200, payload
        return payload

    def ask(self, text: str, confirm: bool = False) -> dict:
        status, raw = self.call(
            f"{VOICE}/voice-api/transcript",
            method="POST",
            data=json.dumps({"text": text, "confirm": confirm}).encode(),
            headers={"Content-Type": "application/json"},
            timeout=60,
        )
        payload = json.loads(raw.decode())
        payload["_http"] = status
        return payload


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    session = LiveSession()
    session.login()
    csv_path = tmp_path_factory.mktemp("disha") / "disha_live_suite.csv"
    csv_path.write_text(CSV)
    upload = session.upload(csv_path)
    session.upload_info = upload
    return session


def test_live_health_and_status():
    app = json.loads(request.urlopen(f"{APP}/health", timeout=2).read())
    voice = json.loads(request.urlopen(f"{VOICE}/health", timeout=2).read())
    status = json.loads(request.urlopen(f"{VOICE}/voice-api/status", timeout=2).read())
    assert app["status"] == "healthy"
    assert voice.get("service") == "datakru-voice-service"
    assert status["enabled"] is True
    assert status["transcript_endpoint"] is True


def test_live_anonymous_transcript_rejected():
    req = request.Request(
        f"{VOICE}/voice-api/transcript",
        data=json.dumps({"text": "show lineage for orders.csv"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode())
            status = resp.status
    except error.HTTPError as exc:
        status = exc.code
        payload = json.loads(exc.read().decode())
    assert status in {401, 403} or payload.get("error") == "auth_required"


@pytest.mark.parametrize(
    ("text", "intent", "needs_confirm"),
    [
        ("help", "help", False),
        ("what files do I have", "list_files", False),
        ("show my jobs", "list_jobs", False),
        ("clean my latest file", "run_quality", True),
        ("run quality on my latest file", "run_quality", True),
        ("run pipeline on my latest file", "run_pipeline", True),
        ("run eda on my latest file", "eda_summary", True),
        ("summarize my latest file", "eda_summary", True),
        ("mera data analyze karo", "eda_summary", True),
        ("clean my latest file then run the pipeline", "run_plan", True),
        ("show lineage for orders.csv", "lineage_lookup", False),
        ("show my dashboards", "dashboard_open", False),
    ],
)
def test_live_every_shipped_phrase(live, text, intent, needs_confirm):
    payload = live.ask(text)
    assert payload["_http"] == 200
    assert payload.get("intent") == intent
    assert payload.get("requires_confirmation") is needs_confirm
    if intent == "list_files":
        names = [item.get("name") for item in (payload.get("data") or {}).get("files") or []]
        assert "disha_live_suite.csv" in names


@pytest.mark.parametrize(
    "text",
    [
        "what is the total units in my latest file?",
        "which city has a missing score?",
        "what is the weather in Mumbai",
    ],
)
def test_live_talk_with_data_not_shipped(live, text):
    payload = live.ask(text)
    assert payload["_http"] == 200
    assert payload.get("intent") == "unknown"
    message = (payload.get("message") or "").lower()
    assert "35" not in message
    assert "delhi" not in message
    assert payload.get("requires_confirmation") is False
