"""Short Disha memory: last N turns + pending plan, keyed by session cookie."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

MAX_TURNS = 8


def _cache_dir() -> str:
    return os.getenv("VOICE_CACHE_DIR", "data/voice_cache")


def _session_id(cookie_header: str | None) -> Optional[str]:
    if not cookie_header:
        return None
    match = re.search(r"session_token=([^;]+)", cookie_header)
    token = (match.group(1) if match else cookie_header).strip()
    if not token:
        return None
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:32]


def _path(session_id: str) -> str:
    root = os.path.join(_cache_dir(), "sessions")
    os.makedirs(root, exist_ok=True)
    return os.path.join(root, f"{session_id}.json")


def _empty() -> dict[str, Any]:
    return {"messages": [], "pending_plan": None}


def load(cookie_header: str | None) -> dict[str, Any]:
    session_id = _session_id(cookie_header)
    if not session_id:
        return _empty()
    path = _path(session_id)
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
        if isinstance(payload, dict):
            payload.setdefault("messages", [])
            payload.setdefault("pending_plan", None)
            return payload
    except FileNotFoundError:
        return _empty()
    except (OSError, json.JSONDecodeError) as exc:
        logger.info("session load failed: %s", exc)
    return _empty()


def save(cookie_header: str | None, payload: dict[str, Any]) -> None:
    session_id = _session_id(cookie_header)
    if not session_id:
        return
    path = _path(session_id)
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
    except OSError as exc:
        logger.info("session save failed: %s", exc)


def recent_messages(cookie_header: str | None, limit: int = MAX_TURNS) -> list[dict[str, str]]:
    messages = load(cookie_header).get("messages") or []
    return messages[-limit:]


def append_turn(cookie_header: str | None, role: str, content: str) -> None:
    if not content:
        return
    payload = load(cookie_header)
    payload["messages"] = (payload.get("messages") or [])[-MAX_TURNS + 1 :]
    payload["messages"].append(
        {
            "role": role,
            "content": content,
            "at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save(cookie_header, payload)


def set_pending_plan(cookie_header: str | None, plan: dict[str, Any] | None) -> None:
    payload = load(cookie_header)
    payload["pending_plan"] = plan
    save(cookie_header, payload)


def get_pending_plan(cookie_header: str | None) -> Optional[dict[str, Any]]:
    plan = load(cookie_header).get("pending_plan")
    return plan if isinstance(plan, dict) else None
