# Sarvam voice (Disha TTS / optional STT)

DataKru’s **Disha** uses [Sarvam](https://docs.sarvam.ai/) for text-to-speech and optional speech-to-text.

Without `SARVAM_API_KEY`, the text Assistant still works; TTS/STT fail soft (503 on `/voice-api/tts` and `/voice-api/audio`).

## Founder: create the secret

```bash
kubectl -n datakru-prod create secret generic sarvam-secret \
  --from-literal=api-key='YOUR_SARVAM_API_KEY'

# Wire into voice deployment (uncomment SARVAM_API_KEY in k8s/base/voice-service.yaml
# or patch):
kubectl -n datakru-prod set env deployment/datakru-voice-service \
  --from=secret/sarvam-secret --keys=api-key --prefix=SARVAM_
# Note: secret key must be named api-key → env SARVAM_API_KEY if using:
kubectl -n datakru-prod set env deployment/datakru-voice-service \
  SARVAM_API_KEY="$(kubectl -n datakru-prod get secret sarvam-secret -o jsonpath='{.data.api-key}' | base64 -d)"

kubectl -n datakru-prod rollout restart deployment/datakru-voice-service
```

Prefer editing `k8s/base/voice-service.yaml` to uncomment the `secretKeyRef` block, then apply via your usual deploy workflow.

## Env reference

| Variable | Default | Purpose |
|----------|---------|---------|
| `SARVAM_API_KEY` | — | Required for TTS/STT |
| `VOICE_TTS_ENABLED` | `true` | Master TTS switch |
| `VOICE_TTS_PROVIDER` | `sarvam` | TTS backend |
| `SARVAM_TTS_MODEL` | `bulbul:v3` | TTS model |
| `SARVAM_TTS_SPEAKER` | `shubh` | Voice |
| `VOICE_ASR_PROVIDER` | `sarvam` (prod yaml) | `sarvam` or `faster_whisper` |
| `VOICE_ASR_ENABLED` | `true` (prod yaml) | Mic path; needs key for Sarvam |
| `SARVAM_STT_MODEL` | `saaras:v3` | STT model |

## Verify

```bash
curl -fsS https://datakru.com/voice-api/status
# Expect tts: "sarvam" and asr.enabled true when key is set

# Logged-in dashboard should greet: Hello {Name}. I'm Disha — DataKru's data agent…
```

## Endpoints

- `GET /voice-api/status` — includes `agent`, `tts`, `asr`
- `POST /voice-api/greeting` — `{ name, language_hint, speak }` → text + optional `audio_base64`
- `POST /voice-api/tts` — `{ text, language_hint }` → `audio/wav`
- `POST /voice-api/transcript` — text commands (always works)
- `POST /voice-api/audio` — mic path (503 if ASR off / no key)
