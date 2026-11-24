from __future__ import annotations

import base64
import json
import re
from typing import Any

import httpx

from qa_bot.config import QaConfig
from qa_bot.models import StepResult, StepStatus

QA_SYSTEM = """You are a senior QA engineer reviewing a DataKru product screenshot.
DataKru is a dark-themed data engineering dashboard (Disha voice agent, tools, onboarding).
Answer ONLY with valid JSON (no markdown fences):
{
  "pass": true or false,
  "severity": "none" | "minor" | "major" | "blocker",
  "issues": ["short bullet strings"],
  "notes": "one sentence summary"
}
Pass if the UI meets all criteria and has no blocker/major visual bugs (unreadable text, broken layout, error states)."""


def review_screenshot(
    cfg: QaConfig,
    *,
    step_id: str,
    png_bytes: bytes,
    criteria: list[str],
    page_url: str,
) -> StepResult:
    if not cfg.google_api_key:
        return StepResult(
            step_id,
            "vision",
            StepStatus.SKIP,
            "GOOGLE_API_KEY not set — skip vision layer",
        )

    criteria_text = "\n".join(f"- {c}" for c in criteria)
    user_text = f"Page URL: {page_url}\n\nCheck these criteria:\n{criteria_text}"

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{cfg.gemini_model}:generateContent?key={cfg.google_api_key}"
    )
    body = {
        "systemInstruction": {"parts": [{"text": QA_SYSTEM}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": user_text},
                    {
                        "inlineData": {
                            "mimeType": "image/png",
                            "data": base64.b64encode(png_bytes).decode("ascii"),
                        }
                    },
                ],
            }
        ],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }

    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, json=body)
            resp.raise_for_status()
            payload = resp.json()
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"^```json\s*|\s*```$", "", text.strip())
        verdict: dict[str, Any] = json.loads(text)
        ok = bool(verdict.get("pass"))
        issues = verdict.get("issues") or []
        notes = verdict.get("notes") or ""
        if ok:
            return StepResult(step_id, "vision", StepStatus.PASS, notes or "Vision OK", verdict)
        sev = verdict.get("severity", "major")
        return StepResult(
            step_id,
            "vision",
            StepStatus.FAIL if sev in ("blocker", "major") else StepStatus.WARN,
            f"{sev}: " + "; ".join(issues[:3]) or notes,
            verdict,
        )
    except Exception as exc:
        return StepResult(step_id, "vision", StepStatus.FAIL, f"Gemini vision error: {exc}")
