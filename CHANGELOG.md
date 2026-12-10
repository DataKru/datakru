# Changelog

All notable changes to DataKru are documented in this file.
Versioning follows informal product lines (`1.05`, `1.1`, `1.2`, …) aligned with
`deploy/RELEASE_VERSION` and git tags such as `v1.05`. A fully strict SemVer
scheme is a future cleanup item — do not invent tags without maintainer approval.

## Unreleased — OSS community readiness

Documentation and governance only (no intentional application behavior change):

- Apache License 2.0 (`LICENSE`) and `NOTICE`
- Professional README, local install guide, docs index, community roadmap
- `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SUPPORT.md`
- GitHub issue / PR templates; CI docs-link and dependency-audit jobs
- Third-party notices documentation

## 1.2 — Atlas rollout line

Application release line recorded in `deploy/RELEASE_VERSION` as `1.2`
(Atlas graph core / production rollout commits on `main`). See git history and
`changelog/` dated entries for operator-facing notes. FastAPI `app.main` may
still report `1.1.0` until versions are unified.

## 1.1 (in progress) — Disha Agent v1

- Disha can plan 2–4 steps, confirm once, and create Jobs (`triggered_by=agent`) instead of blocking on sync APIs.
- “Latest file” / `list_my_files` so operators do not type `uploads/sales.csv`.
- Short conversation memory (last 8 turns) on the voice-cache volume.
- Chat provider seam: default **sarvam-105b**; switch later with `BRAIN_PROVIDER=openai_compat`.
- Vision / photo-to-table is documented only: [docs/DISHA_MULTIMODAL.md](docs/DISHA_MULTIMODAL.md).

Rollback: `git checkout v1.05`.

## 1.05 — 2026-10-23

Tagged snapshot before the 1.1 agent work: Disha Sarvam brain, dashboard chat, health routes.
