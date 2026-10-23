# Changelog

## 1.1 (in progress) — Disha Agent v1

- Disha can plan 2–4 steps, confirm once, and create Jobs (`triggered_by=agent`) instead of blocking on sync APIs.
- “Latest file” / `list_my_files` so operators do not type `uploads/sales.csv`.
- Short conversation memory (last 8 turns) on the voice-cache volume.
- Chat provider seam: default **sarvam-105b**; switch later with `BRAIN_PROVIDER=openai_compat`.
- Vision / photo-to-table is documented only: [docs/DISHA_MULTIMODAL.md](docs/DISHA_MULTIMODAL.md).

Rollback: `git checkout v1.05`.

## 1.05 — 2026-10-23

Tagged snapshot before the 1.1 agent work: Disha Sarvam brain, dashboard chat, health routes.
