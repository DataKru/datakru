from __future__ import annotations

import json
from typing import Any

import httpx

from qa_bot.config import QaConfig
from qa_bot.models import RunReport, StepResult, StepStatus


def _get_nested(data: dict, dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _auth_headers(cfg: QaConfig, step: dict) -> dict[str, str]:
    headers: dict[str, str] = {}
    if step.get("json") is not None:
        headers["Content-Type"] = "application/json"
    if step.get("auth") and cfg.session_cookie:
        cookie = cfg.session_cookie
        if not cookie.lower().startswith("session_token="):
            cookie = f"session_token={cookie}"
        headers["Cookie"] = cookie
    return headers


def run_api_steps(cfg: QaConfig, report: RunReport, steps: list[dict]) -> None:
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        for step in steps:
            sid = step.get("id", "api")
            if step.get("auth") and not cfg.session_cookie:
                report.steps.append(
                    StepResult(
                        sid,
                        "api",
                        StepStatus.FAIL,
                        "auth step needs DATAKRU_SESSION_COOKIE in qa-bot/.env",
                    )
                )
                continue
            method = (step.get("method") or "GET").upper()
            path = step.get("path", "/")
            url = path if path.startswith("http") else f"{cfg.base_url}{path}"
            expect_status = int(step.get("expect_status", 200))
            headers = _auth_headers(cfg, step)
            try:
                resp = client.request(
                    method,
                    url,
                    headers=headers or None,
                    json=step.get("json"),
                )
                if resp.status_code != expect_status:
                    report.steps.append(
                        StepResult(
                            sid,
                            "api",
                            StepStatus.FAIL,
                            f"HTTP {resp.status_code}, expected {expect_status}",
                            {"url": url, "body": resp.text[:500]},
                        )
                    )
                    continue
                body: Any = None
                if resp.headers.get("content-type", "").startswith("application/json"):
                    body = resp.json()
                failed = False
                for key in step.get("expect_json_keys") or []:
                    if not isinstance(body, dict) or key not in body:
                        report.steps.append(
                            StepResult(sid, "api", StepStatus.FAIL, f"Missing JSON key: {key}")
                        )
                        failed = True
                        break
                if failed:
                    continue
                for dotted, expected in (step.get("expect_json") or {}).items():
                    actual = _get_nested(body, dotted) if isinstance(body, dict) else None
                    if actual != expected:
                        report.steps.append(
                            StepResult(
                                sid,
                                "api",
                                StepStatus.FAIL,
                                f"JSON {dotted}: got {actual!r}, want {expected!r}",
                                {"body": body},
                            )
                        )
                        failed = True
                        break
                if not failed:
                    report.steps.append(
                        StepResult(sid, "api", StepStatus.PASS, f"HTTP {expect_status} OK")
                    )
            except Exception as exc:
                report.steps.append(
                    StepResult(sid, "api", StepStatus.FAIL, str(exc), {"url": url})
                )


def run_disha_api(cfg: QaConfig, report: RunReport, steps: list[dict]) -> None:
    voice = cfg.voice_url.rstrip("/")
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if cfg.session_cookie:
        headers["Cookie"] = cfg.session_cookie
    with httpx.Client(timeout=90.0) as client:
        for step in steps:
            sid = step.get("command", "disha")[:40]
            payload = {
                "text": step["command"],
                "confirm": bool(step.get("confirm")),
                "language_hint": step.get("language_hint"),
            }
            try:
                resp = client.post(f"{voice}/transcript", headers=headers, json=payload)
                data = resp.json()
                if step.get("expect_ok") is True and not data.get("ok"):
                    report.steps.append(
                        StepResult(sid, "disha_api", StepStatus.FAIL, f"ok=false: {data.get('message')}", data)
                    )
                    continue
                for sub in step.get("expect_substrings") or []:
                    msg = (data.get("message") or "") + json.dumps(data)
                    if sub.lower() not in msg.lower():
                        report.steps.append(
                            StepResult(sid, "disha_api", StepStatus.FAIL, f"Missing substring: {sub}", data)
                        )
                        break
                else:
                    if step.get("expect_no_confirm") and data.get("requires_confirmation"):
                        report.steps.append(
                            StepResult(sid, "disha_api", StepStatus.FAIL, "Confirm should be hidden", data)
                        )
                    else:
                        engine = (data.get("data") or {}).get("engine", "—")
                        report.steps.append(
                            StepResult(
                                sid,
                                "disha_api",
                                StepStatus.PASS,
                                f"intent={data.get('intent')} engine={engine}",
                                data,
                            )
                        )
            except Exception as exc:
                report.steps.append(StepResult(sid, "disha_api", StepStatus.FAIL, str(exc)))
