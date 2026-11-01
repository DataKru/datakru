# Sarvam voice (Disha) — hybrid static + cache + optional API

DataKru’s **Disha** uses a **hybrid** voice stack:

1. **Static pack** (free, committed): `static/voice/disha/*.wav` — greetings + fixed help/confirm/success in three voices
2. **Disk cache**: `data/voice_cache/` — hashed Sarvam results so the same sentence is not billed twice
3. **Sarvam API** (optional): dynamic TTS/STT when cache/static miss and `SARVAM_API_KEY` is set

Without `SARVAM_API_KEY`, **text + static greeting audio still work**. Dynamic TTS fails soft.

## Generate / refresh the static pack

```bash
# Preferred (Sarvam quality):
export SARVAM_API_KEY=...
python scripts/generate_disha_voice_pack.py --speakers ritu,priya,shubh

# Offline Mac fallback (for committing a pack without API):
python scripts/generate_disha_voice_pack.py --fallback-say --speakers ritu,priya,shubh
```

Commit the WAVs under `static/voice/disha/`. Prod serves them at `/static/voice/disha/...`.

## Founder: Sarvam secret (dynamic TTS / STT only)

```bash
kubectl -n datakru-prod create secret generic sarvam-secret \
  --from-literal=api-key='YOUR_SARVAM_API_KEY'

kubectl -n datakru-prod set env deployment/datakru-voice-service \
  SARVAM_API_KEY="$(kubectl -n datakru-prod get secret sarvam-secret -o jsonpath='{.data.api-key}' | base64 -d)"

kubectl -n datakru-prod rollout restart deployment/datakru-voice-service
```

Also rebuild **app** image so dashboard UI + static WAVs ship.

## Env reference

| Variable | Default | Purpose |
|----------|---------|---------|
| `SARVAM_API_KEY` | — | TTS / STT / chat brain (same key) |
| `VOICE_BRAIN` | `off` | Set `sarvam` to enable LLM tool router (rules remain fallback) |
| `BRAIN_PROVIDER` | `sarvam` | Chat backend: `sarvam` (default) or `openai_compat` / `ollama` |
| `BRAIN_BASE_URL` | — | Required for `openai_compat` (OpenAI-compatible `/v1`) |
| `BRAIN_API_KEY` | — | Key for non-Sarvam providers |
| `BRAIN_MODEL` | — | Overrides `SARVAM_CHAT_MODEL` when set |
| `SARVAM_CHAT_MODEL` | `sarvam-105b` | Chat model for tool picking (`sarvam-105b-conversations` optional) |
| `SARVAM_CHAT_REASONING_EFFORT` | `low` | Keep low for latency/cost on tool routing |
| `VOICE_TTS_ENABLED` | `true` | Master TTS switch |
| `VOICE_TTS_PROVIDER` | `sarvam` | TTS backend label |
| `SARVAM_TTS_MODEL` | `bulbul:v3` | TTS model |
| `SARVAM_TTS_SPEAKER` | `ritu` | Default voice; UI offers Ritu, Priya, Shubh |
| `VOICE_CACHE_DIR` | `data/voice_cache` | Disk cache for dynamic TTS |
| `VOICE_PUBLIC_STATIC_BASE` | `/static/voice/disha` | Public URL prefix for pack |
| `VOICE_ASR_PROVIDER` | `sarvam` | STT backend |
| `VOICE_ASR_ENABLED` | `true` | Mic path |

## Brain (tool router) smoke test

```bash
export SARVAM_API_KEY=...   # same key as voice; do not commit
python scripts/smoke_disha_brain.py
```

When `VOICE_BRAIN=sarvam`, transcript handling uses Sarvam chat tools first, then falls back to the rule parser. Run details show `data.engine` as `sarvam` or `rules`.

## Dashboard UX

- Default **Text** mode: personalized greeting text, no autoplay
- **Voice** mode (user click): choose **Ritu (Warm)**, **Priya (Clear)**, or **Shubh (Neutral)**
- English and Hindi clips are static per voice, e.g. `hello_en_ritu.wav`, `hello_hi_priya.wav`
- **Play greeting** button: same static pack
- Replies: static match → cache → Sarvam once

## Verify

```bash
curl -fsS https://datakru.com/voice-api/status
# static_pack.available true; tts may be sarvam or static

curl -fsS -o /dev/null -w "%{http_code}\n" https://datakru.com/static/voice/disha/hello_en.wav
# 200

# Logged-in: /auth/dashboard — Welcome → Disha → First 15 minutes
# Click Voice → hear greeting without a Sarvam bill
```

## Endpoints

- `GET /voice-api/status` — agent, tts, asr, `static_pack`
- `POST /voice-api/greeting` — personalized `message` + `audio_url` (static)
- `POST /voice-api/tts` — static → cache → Sarvam
- `POST /voice-api/transcript` — text commands
- `POST /voice-api/audio` — mic (503 if ASR off)

## Analytics / vector DB

- **Do not** store WAV blobs in MySQL or a vector DB
- Dynamic WAV cache uses the `voice-cache-pvc` (1 GiB) at `/app/data/voice_cache`
- **No new MySQL table is required now**
- Future analytics can add lightweight MySQL rows (`voice_events`) + optional transcript TEXT
- Vector DB only when you need semantic search over many transcripts (not yet)
