# Disha QA report (voice + brain)

Generated after Sarvam brain deploy and UI/orchestrator bugfix pass.

## Automated tests

Run locally:

```bash
cd services/voice_service
python3 -m venv /tmp/disha-voice-venv
/tmp/disha-voice-venv/bin/pip install -q httpx==0.25.2 'pydantic>=2.6.0'
PYTHONPATH=. /tmp/disha-voice-venv/bin/python -m unittest discover -s tests -v
```

Live brain smoke (requires `SARVAM_API_KEY`):

```bash
python scripts/smoke_disha_brain.py
```

## Bugs fixed in this pass

| Issue | Fix |
|-------|-----|
| Confirm stayed visible after success | `requires_confirmation=false` after executed actions |
| Confirm shown when path missing | Hidden when `missing_entities` or `!ok` |
| Engine row wrong in Run details | Shows `Sarvam brain` / `Rules fallback` / STT |
| Brain clarifications shown as errors | Sarvam text replies → `ok=true` (not red globe) |
| Raw intent in chat (`run_quality`) | Human labels (Data quality, etc.) |
| Generic confirm copy | Preview uses action-specific `assistant_message` |
| `static_pack.available` false | Detect `hello_en_*.wav` |
| Hinglish greeting key | Maps to Hindi static hello |
| Mic before `/status` | Refresh ASR status before Voice mode |
| Non-JSON API errors crashed widget | Safe `readJsonResponse` |
| Dashboard copy “Rules-based” | Updated for Sarvam brain |

## Known limitations (not bugs)

- Mic upload does not send `confirm=true`; user must tap **Confirm action** after voice (by design).
- Anonymous API returns HTTP 200 + `error=auth_required` (not 401).
- Rate limit: 30 requests / 5 min shared across greeting, status, transcript.

## Manual checklist (logged-in dashboard)

1. **Help** — type `help` → intent Help, engine Sarvam brain, no Confirm.
2. **Hinglish EDA** — `mera data analyze karo` → asks for path, no Confirm, soft warning (not red error).
3. **Quality path** — `run quality on uploads/yourfile.csv` → preview + Confirm; after Confirm, Confirm hides.
4. **Weather** — off-topic → polite reply, ok=true if Sarvam brain.
5. **Voice mode** — mic works when ASR enabled; Run details Engine shows STT when from audio.
6. **Hard refresh** — Cmd+Shift+R if UI looks old (app image must include `voice_widget.js`).

## Deploy

Voice service: brain + orchestrator fixes.  
App image: dashboard HTML + `static/js/voice_widget.js` (use `?v=202608291` cache buster).

Both must roll for full UX fix.

**Latest prod tag (complete pass):** `release-20260829-0f41c3a-disha-complete`
