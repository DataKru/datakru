#!/usr/bin/env python3
"""DataKru QA bot — run like a QA engineer: API → browser → Gemini vision.

Examples:
  cd qa-bot && pip install -r requirements.txt && playwright install chromium
  cp .env.example .env   # fill credentials
  python -m qa_bot.runner --pack scenarios/full_smoke.yaml
  python -m qa_bot.runner --pack scenarios/full_smoke.yaml --vision
  python -m qa_bot.runner --api-only
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from qa_bot.api_smoke import run_api_steps, run_disha_api
from qa_bot.atlas_local import run_atlas_local
from qa_bot.config import load_config
from qa_bot.models import RunReport, StepStatus


def _expand_env(obj):
    if isinstance(obj, str):
        if obj.startswith("${") and obj.endswith("}"):
            return os.getenv(obj[2:-1], "")
        return obj
    if isinstance(obj, dict):
        return {k: _expand_env(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_env(x) for x in obj]
    return obj


def load_pack(path: Path) -> dict:
    data = yaml.safe_load(path.read_text())
    return _expand_env(data)


def main() -> int:
    parser = argparse.ArgumentParser(description="DataKru QA bot")
    parser.add_argument("--pack", type=Path, default=Path("scenarios/full_smoke.yaml"))
    parser.add_argument("--vision", action="store_true", help="Run Gemini Flash on screenshots")
    parser.add_argument("--api-only", action="store_true")
    parser.add_argument("--browser-only", action="store_true")
    parser.add_argument(
        "--atlas-local",
        action="store_true",
        help="Run in-process Atlas QA (TestClient). No deploy required.",
    )
    args = parser.parse_args()

    cfg = load_config()
    pack_path = args.pack
    if not pack_path.is_absolute():
        pack_path = Path(__file__).resolve().parents[1] / pack_path
    pack = load_pack(pack_path)

    report = RunReport(pack_name=pack.get("name", pack_path.name), base_url=cfg.base_url)

    if args.atlas_local or pack.get("atlas_local"):
        run_atlas_local(report)

    if not args.browser_only and not args.atlas_local:
        run_api_steps(cfg, report, pack.get("api") or [])
        run_disha_api(cfg, report, pack.get("disha_text") or [])

    if not args.api_only and not args.atlas_local:
        from qa_bot.browser import run_browser_pack

        run_browser_pack(
            cfg,
            report,
            public_pages=pack.get("pages_public") or [],
            auth_pages=pack.get("pages_auth") or [],
            use_vision=args.vision,
            disha_ui=bool(pack.get("disha_ui")),
        )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    md_path = cfg.report_dir / f"report-{ts}.md"
    md_path.write_text(report.to_markdown(), encoding="utf-8")

    print(report.to_markdown())
    print(f"\nWrote {md_path}")
    print(f"Screenshots: {cfg.screenshot_dir}")

    if any(s.status == StepStatus.FAIL for s in report.steps):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
