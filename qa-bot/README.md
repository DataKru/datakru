# DataKru QA bot

Automated QA like a human engineer: **API smoke → Playwright E2E → optional Gemini Flash vision** on screenshots.

## What it does

| Layer | Tool | Like a QA engineer… |
|-------|------|---------------------|
| **API** | `httpx` | Hits `/health`, `/voice-api/status`, Disha `/transcript` |
| **Atlas local** | FastAPI TestClient | Pack → refresh → ask starters (no deploy) |
| **Browser** | Playwright | Opens pages, checks copy, full-page screenshots |
| **Vision** | Gemini Flash | Judges contrast, layout, broken UI from PNGs |

Scenarios live in YAML (`scenarios/*.yaml`) so you add flows without rewriting code.

## Setup (once)

```bash
cd qa-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
```

Edit `.env`:

- `DATAKRU_BASE_URL` — usually `https://datakru.com`
- For **logged-in** dashboard tests: `DATAKRU_QA_USERNAME` + `DATAKRU_QA_PASSWORD`, **or** `DATAKRU_SESSION_COOKIE=session_token=...` from DevTools
- For **vision**: `GOOGLE_API_KEY` from [Google AI Studio](https://aistudio.google.com/apikey)
- `GEMINI_VISION_MODEL=gemini-2.0-flash` (cheap, fast; swap to `gemini-2.5-flash` when available on your key)

## QA agent brief (beta release)

Hand **[AGENT_BRIEF.md](AGENT_BRIEF.md)** to a QA agent. It has P0/P1 checklists, honest-positioning rules, manual E2E, and report format.

Thorough automated pack:

```bash
./run.sh --pack scenarios/beta_release.yaml --api-only
./run.sh --pack scenarios/beta_release.yaml
./run.sh --pack scenarios/beta_release.yaml --vision   # needs GOOGLE_API_KEY
```

## Run

```bash
./run.sh --pack scenarios/full_smoke.yaml --api-only   # one-liner (creates .venv)

# Atlas context graph — required green before push
./run.sh --pack scenarios/atlas_local.yaml --atlas-local
```

Or manually:
# API + public pages (no login)
python -m qa_bot.runner --pack scenarios/full_smoke.yaml --api-only

# Full pack without vision (fast)
python -m qa_bot.runner --pack scenarios/full_smoke.yaml

# Full + Gemini visual review (slower, costs a few cents)
python -m qa_bot.runner --pack scenarios/full_smoke.yaml --vision
```

Reports: `qa-bot/artifacts/reports/report-*.md`  
Screenshots: `qa-bot/artifacts/screenshots/`

Exit code `1` if any step **fail** (good for CI).

## Ship in CI (GitHub Actions sketch)

```yaml
# .github/workflows/qa-bot.yml (add when ready)
jobs:
  qa-smoke:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -r qa-bot/requirements.txt
      - run: playwright install chromium --with-deps
      - run: python -m qa_bot.runner --pack scenarios/full_smoke.yaml --api-only
        working-directory: qa-bot
        env:
          DATAKRU_BASE_URL: https://datakru.com
      # Optional nightly with secrets:
      # DATAKRU_QA_USERNAME, DATAKRU_QA_PASSWORD, GOOGLE_API_KEY
```

## Roadmap (next iterations)

1. **Tool flows** — upload CSV → pipeline → jobs (Playwright + file fixture)
2. **Disha UI** — click Send, assert Run details Engine = `Sarvam brain`
3. **Regression pack** — map `docs/VOICE_TEST_MATRIX.md` + `docs/ops/DISHA_QA_REPORT.md` to YAML
4. **Slack/email** — post report markdown on fail
5. **Compare screenshots** — pixel diff + Gemini only on diff regions

## Security

- Never commit `.env` or API keys
- Use a **dedicated QA user** on prod (read-only uploads if possible)
- Vision sends screenshots to Google — avoid real customer data in screenshots

## Related docs

- `docs/VOICE_TEST_MATRIX.md`
- `docs/ops/DISHA_QA_REPORT.md`
- `scripts/smoke_disha_brain.py` (Sarvam brain only)
