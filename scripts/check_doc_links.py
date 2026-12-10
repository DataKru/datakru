#!/usr/bin/env python3
"""Fail if relative markdown links from key docs point at missing files."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Entry-point docs introduced or relied on for OSS readiness.
DOC_FILES = [
    ROOT / "README.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "SECURITY.md",
    ROOT / "SUPPORT.md",
    ROOT / "CHANGELOG.md",
    ROOT / "docs" / "README.md",
    ROOT / "docs" / "LOCAL_INSTALL.md",
    ROOT / "docs" / "COMMUNITY_ROADMAP.md",
    ROOT / "docs" / "THIRD_PARTY_NOTICES.md",
]

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def _candidates(link: str, source: Path) -> list[Path]:
    raw = link.strip()
    if not raw or raw.startswith(("#", "mailto:", "http://", "https://")):
        return []
    if "://" in raw:
        return []
    path_part = raw.split("#", 1)[0].split("?", 1)[0]
    if not path_part:
        return []
    target = (source.parent / path_part).resolve()
    try:
        target.relative_to(ROOT)
    except ValueError:
        return [target]
    return [target]


def main() -> int:
    missing: list[str] = []
    checked = 0
    for doc in DOC_FILES:
        if not doc.is_file():
            missing.append(f"missing doc entrypoint: {doc.relative_to(ROOT)}")
            continue
        text = doc.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            for target in _candidates(match.group(1), doc):
                checked += 1
                if not target.exists():
                    missing.append(
                        f"{doc.relative_to(ROOT)} -> {match.group(1)} "
                        f"(resolved {target})"
                    )
    if missing:
        print("Broken documentation links:")
        for item in missing:
            print(f"  - {item}")
        return 1
    print(f"OK: checked {checked} relative links across {len(DOC_FILES)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
