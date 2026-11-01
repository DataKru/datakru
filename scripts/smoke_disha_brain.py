#!/usr/bin/env python3
"""Live smoke test: Sarvam-105b tool calling for Disha intents.

Usage (never commit the key):
  export SARVAM_API_KEY=sk_...
  python scripts/smoke_disha_brain.py

Optional:
  SARVAM_CHAT_MODEL=sarvam-105b
  SARVAM_CHAT_REASONING_EFFORT=low
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOICE_SRC = ROOT / "services" / "voice_service"
sys.path.insert(0, str(VOICE_SRC))

from voice_service.brain import plan_with_sarvam  # noqa: E402
from voice_service.schemas import VoiceIntent  # noqa: E402

CASES = [
    {
        "text": "help",
        "expect_intent": VoiceIntent.HELP,
        "require_path": False,
    },
    {
        "text": "run quality on uploads/sales.csv",
        "expect_intent": VoiceIntent.RUN_QUALITY,
        "expect_path": "uploads/sales.csv",
    },
    {
        "text": "is CSV pe EDA chalao uploads/orders.csv",
        "expect_intent": VoiceIntent.EDA_SUMMARY,
        "expect_path": "uploads/orders.csv",
        "language": "hi",
    },
    {
        "text": "show lineage for customers.csv",
        "expect_intent": VoiceIntent.LINEAGE_LOOKUP,
        "expect_name": "customers.csv",
    },
    {
        "text": "run pipeline for uploads/input.csv",
        "expect_intent": VoiceIntent.RUN_PIPELINE,
        "expect_path": "uploads/input.csv",
    },
    {
        "text": "open dashboard 12",
        "expect_intent": VoiceIntent.DASHBOARD_OPEN,
        "expect_dashboard_id": 12,
    },
    {
        "text": "mera data analyze karo",
        "expect_intent": VoiceIntent.EDA_SUMMARY,
        "expect_missing": "file_path",
        "language": "hi",
    },
    {
        "text": "what is the weather in Mumbai",
        "expect_intent": {VoiceIntent.HELP, VoiceIntent.UNKNOWN},
        "forbid_invented_path": True,
    },
]


def main() -> int:
    if not (os.getenv("SARVAM_API_KEY") or os.getenv("SARVAM_API_SUBSCRIPTION_KEY")):
        print("ERROR: set SARVAM_API_KEY first", file=sys.stderr)
        return 2

    os.environ.setdefault("VOICE_BRAIN", "sarvam")
    passed = 0
    failed = 0

    for i, case in enumerate(CASES, 1):
        text = case["text"]
        language = case.get("language")
        print(f"\n[{i}/{len(CASES)}] {text!r}")
        parsed = plan_with_sarvam(text, language=language)
        if parsed is None:
            print("  FAIL: planner returned None")
            failed += 1
            continue

        expect = case["expect_intent"]
        ok_intent = parsed.intent in expect if isinstance(expect, set) else parsed.intent == expect
        notes = [
            f"intent={parsed.intent.value}",
            f"action={parsed.action_name or '-'}",
            f"entities={json.dumps(parsed.entities, ensure_ascii=False)}",
            f"missing={parsed.missing_entities}",
        ]
        print("  " + " | ".join(notes))

        errors: list[str] = []
        if not ok_intent:
            errors.append(f"intent want {expect} got {parsed.intent}")
        if case.get("expect_path") and parsed.entities.get("file_path") != case["expect_path"]:
            errors.append(f"file_path want {case['expect_path']}")
        if case.get("expect_name") and parsed.entities.get("file_name") != case["expect_name"]:
            errors.append(f"file_name want {case['expect_name']}")
        if case.get("expect_dashboard_id") is not None:
            if parsed.entities.get("dashboard_id") != case["expect_dashboard_id"]:
                errors.append(f"dashboard_id want {case['expect_dashboard_id']}")
        if case.get("expect_missing") and case["expect_missing"] not in parsed.missing_entities:
            errors.append(f"missing want {case['expect_missing']}")
        if case.get("forbid_invented_path") and parsed.entities.get("file_path"):
            errors.append("invented file_path")

        if errors:
            print("  FAIL: " + "; ".join(errors))
            if parsed.assistant_message:
                print(f"  reply: {parsed.assistant_message[:200]}")
            failed += 1
        else:
            print("  PASS")
            passed += 1

    print(f"\nResult: {passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
