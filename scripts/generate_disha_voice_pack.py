#!/usr/bin/env python3
"""
Generate static Disha voice pack (WAV) under static/voice/disha/.

Preferred: SARVAM_API_KEY (same API as prod TTS).
Fallback (Mac): `say` + afconvert for offline pack generation.

Usage:
  export SARVAM_API_KEY=...
  python scripts/generate_disha_voice_pack.py --speakers ritu,priya,shubh

  # or without Sarvam on macOS:
  python scripts/generate_disha_voice_pack.py --fallback-say
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT_DIR = REPO / "static" / "voice" / "disha"
sys.path.insert(0, str(REPO / "services" / "voice_service"))

DEFAULT_SPEAKERS = ("ritu", "priya", "shubh")
FALLBACK_VOICES = {
    "ritu": {"en": "Tara", "hi": "Lekha"},
    "priya": {"en": "Samantha", "hi": "Lekha"},
    "shubh": {"en": "Aman", "hi": "Rishi"},
}

# Fixed lines — no personalization (name stays in UI text only).
LINES: dict[str, dict[str, str]] = {
    "hello_en": {
        "lang": "en",
        "text": (
            "Hello. I'm Disha — DataKru's data agent. "
            "Tell me what you need — quality checks, pipelines, or lineage — and I'll guide you."
        ),
    },
    "hello_hi": {
        "lang": "hi",
        "text": (
            "Namaste. Main Disha hoon — DataKru ki data agent. "
            "Batao kya chahiye — quality checks, pipelines, ya lineage — main guide karungi."
        ),
    },
    "help_en": {
        "lang": "en",
        "text": (
            "You can ask me to run data quality, run a pipeline, summarize EDA, "
            "look up lineage, or list dashboards. Use a path like uploads/sample.csv."
        ),
    },
    "help_hi": {
        "lang": "hi",
        "text": (
            "Aap mujhse data quality, pipeline, EDA summary, lineage, ya dashboards maang sakte ho. "
            "Path aise do: uploads/sample.csv."
        ),
    },
    "confirm_en": {
        "lang": "en",
        "text": "I am ready to continue. Review the transcript and confirm to run this action.",
    },
    "confirm_hi": {
        "lang": "hi",
        "text": "Main ready hoon. Transcript check karke Confirm dabao — tabhi action chalega.",
    },
    "success_en": {
        "lang": "en",
        "text": "Done. The action completed successfully.",
    },
    "success_hi": {
        "lang": "hi",
        "text": "Ho gaya. Action successfully complete ho gaya.",
    },
}


def _via_sarvam(text: str, lang: str, speaker: str) -> bytes:
    from voice_service.sarvam import synthesize_speech

    return synthesize_speech(text, language_hint=lang, speaker=speaker)


def _via_say(text: str, lang: str, speaker: str) -> bytes:
    """macOS say → WAV (offline fallback for committing a pack)."""
    language = "hi" if lang.startswith("hi") else "en"
    voice = FALLBACK_VOICES.get(speaker, FALLBACK_VOICES["ritu"])[language]
    with tempfile.TemporaryDirectory() as tmp:
        aiff = Path(tmp) / "out.aiff"
        wav = Path(tmp) / "out.wav"
        subprocess.run(
            ["say", "-v", voice, "-o", str(aiff), text],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["afconvert", "-f", "WAVE", "-d", "LEI16", str(aiff), str(wav)],
            check=True,
            capture_output=True,
        )
        return wav.read_bytes()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Disha static voice pack")
    parser.add_argument(
        "--fallback-say",
        action="store_true",
        help="Use macOS say instead of Sarvam (for offline pack commits)",
    )
    parser.add_argument(
        "--speakers",
        default=",".join(DEFAULT_SPEAKERS),
        help="Comma-separated Sarvam voices (default: ritu,priya,shubh)",
    )
    parser.add_argument(
        "--manifest-only",
        action="store_true",
        help="Refresh manifest from existing WAVs without generating audio",
    )
    parser.add_argument(
        "--source-label",
        default=None,
        help="Manifest source when using --manifest-only (e.g. sarvam)",
    )
    args = parser.parse_args()
    speakers = tuple(
        speaker.strip().lower()
        for speaker in args.speakers.split(",")
        if speaker.strip()
    )
    if not speakers:
        parser.error("--speakers must contain at least one voice")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    use_say = args.fallback_say or not (
        os.getenv("SARVAM_API_KEY") or os.getenv("SARVAM_API_SUBSCRIPTION_KEY")
    )
    if use_say and not args.fallback_say and not args.manifest_only:
        print("No SARVAM_API_KEY — using macOS say fallback")
        if sys.platform != "darwin":
            print("ERROR: need SARVAM_API_KEY on non-macOS", file=sys.stderr)
            return 1

    manifest = {
        "default_speaker": speakers[0],
        "speakers": list(speakers),
        "files": {},
    }
    for speaker in speakers:
        for key, meta in LINES.items():
            pack_key = f"{key}_{speaker}"
            path = OUT_DIR / f"{pack_key}.wav"
            if args.manifest_only:
                if not path.is_file():
                    print(f"ERROR: missing {path}", file=sys.stderr)
                    return 1
                audio = path.read_bytes()
                source = args.source_label or "existing"
            else:
                print(f"Generating {path.name} …")
                if use_say:
                    audio = _via_say(meta["text"], meta["lang"], speaker)
                    source = "macos_say"
                else:
                    audio = _via_sarvam(meta["text"], meta["lang"], speaker)
                    source = "sarvam"
                path.write_bytes(audio)
            manifest["files"][pack_key] = {
                "file": path.name,
                "speaker": speaker,
                "lang": meta["lang"],
                "text": meta["text"],
                "source": source,
                "bytes": len(audio),
            }
            action = "found" if args.manifest_only else "wrote"
            print(f"  {action} {len(audio)} bytes ({source}, {speaker})")

    # Stable aliases keep older clients working and point to the default speaker.
    default_speaker = speakers[0]
    for key in LINES:
        source_path = OUT_DIR / f"{key}_{default_speaker}.wav"
        alias_path = OUT_DIR / f"{key}.wav"
        alias_path.write_bytes(source_path.read_bytes())

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Done → {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
