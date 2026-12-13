#!/usr/bin/env python3
"""Check what `docker build` would send into the release image, without needing Docker.

It applies the rules in .dockerignore (root-anchored, `*`, `?`, `**`, `!` re-includes, last match wins)
and fails if local databases, environment files, credentials, virtual environments, local uploads or
generated output are still in the build context, or if the bundled public demo datasets are missing.

Usage:  python scripts/verify_image_context.py
Exit code 0 means the context is clean.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Paths that must NOT be in the image (regexes on posix-style relative paths).
FORBIDDEN = [
    (r"(^|/)[^/]+\.(db|sqlite|sqlite3|duckdb)$", "local database"),
    (r"(^|/)[^/]*\.sqlite-(journal|wal|shm)$", "local database journal"),
    (r"^(.*/)?lineage_data(/|$)", "local lineage store"),
    (r"^(.*/)?(mlruns|mlartifacts)(/|$)", "ML experiment data"),
    (r"^tmp(/|$)", "temporary QA files"),
    (r"^data(/|$)", "local runtime data"),
    (r"^(.*/)?\.?venv[^/]*(/|$)", "virtual environment"),
    (r"^uploads(/|$)", "customer uploads"),
    (r"^output(/|$)", "generated output"),
    (r"^static/reports(/|$)", "generated reports"),
    (r"(^|/)\.env($|\.)", "environment file"),
    (r"(^|/)\.openaienv$", "provider credentials file"),
    (r"(^|/)[^/]+\.(pem|key|p12|pfx)$", "key material"),
    (r"(^|/)(id_rsa[^/]*|credentials[^/]*|secrets\.txt|passwords\.txt|\.deployment-secrets)$", "credentials"),
    (r"^tests/_", "temporary test files"),
    (r"^\.git(/|$)", "git history"),
    (r"^qa-bot(/|$)", "local QA bot"),
    (r"(^|/)node_modules(/|$)", "node modules"),
]

# Public demo datasets and runtime essentials that must stay.
REQUIRED = [
    "static/demo/shift/fixture_a/sales.csv",
    "static/demo/shift/fixture_a/inventory.csv",
    "static/demo/shift/fixture_e/sales.csv",
    "tests/fixtures/shift/fixture_a/sales.csv",  # runtime fallback for sample data
    "static/demo/messy-sales.csv",
    "main.py",
    "app/main.py",
    "requirements.txt",
    "templates/marketing_home.html",
    "static/brand/tokens.css",
    "config/master.yaml",
    "Dockerfile.prod",
]


def _to_regex(pattern: str) -> re.Pattern:
    pattern = pattern.strip().lstrip("/").rstrip("/")
    out, i = "", 0
    while i < len(pattern):
        ch = pattern[i]
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif ch == "*":
            out += "[^/]*"
            i += 1
        elif ch == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(ch)
            i += 1
    return re.compile(f"^{out}$")


def load_rules() -> list[tuple[bool, re.Pattern]]:
    rules = []
    for raw in (ROOT / ".dockerignore").read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        negate = line.startswith("!")
        rules.append((negate, _to_regex(line[1:] if negate else line)))
    return rules


def is_ignored(rel: str, rules: list[tuple[bool, re.Pattern]]) -> bool:
    parts = rel.split("/")
    prefixes = ["/".join(parts[: i + 1]) for i in range(len(parts))]
    ignored = False
    for negate, rx in rules:
        if any(rx.match(p) for p in prefixes):
            ignored = not negate
    return ignored


def build_context() -> list[str]:
    rules = load_rules()
    negations = [r for neg, r in rules if neg]
    kept: list[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = Path(dirpath).relative_to(ROOT).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        keep_dirs = []
        for d in dirnames:
            rel = f"{rel_dir}/{d}" if rel_dir else d
            # An excluded directory can still hold re-included files only if a `!` rule exists.
            if is_ignored(rel, rules) and not negations:
                continue
            if is_ignored(rel, rules) and not any(
                n.pattern.lstrip("^(?:.*/)?").startswith(re.escape(d)) for n in negations
            ):
                continue
            keep_dirs.append(d)
        dirnames[:] = keep_dirs
        for f in filenames:
            rel = f"{rel_dir}/{f}" if rel_dir else f
            if not is_ignored(rel, rules):
                kept.append(rel)
    return sorted(kept)


def main() -> int:
    context = build_context()
    print(f"Build context: {len(context)} files")
    problems = []
    for rel in context:
        for rx, label in FORBIDDEN:
            if re.search(rx, rel):
                problems.append(f"  FORBIDDEN ({label}): {rel}")
                break
    present = set(context)
    for rel in REQUIRED:
        if rel not in present:
            problems.append(f"  MISSING required file: {rel}")
    if problems:
        print("Release image context check FAILED:")
        print("\n".join(problems[:80]))
        return 1
    print("Release image context check passed: no local databases, env files, credentials, venvs,")
    print("uploads or generated output; public demo datasets and runtime files are present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
