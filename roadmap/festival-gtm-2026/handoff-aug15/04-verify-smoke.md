# Smoke / verify

```bash
curl -fsS https://datakru.com/health; echo
curl -fsS https://datakru.com/api/platform/version; echo
curl -fsS https://datakru.com/voice-api/status; echo
```

Browser:
- https://datakru.com/tools — six tools, not Platform copy
- https://datakru.com/docs — no `roadmap/*.md` paths
- https://datakru.com/auth/dashboard — Welcome → **Disha** (Text/Voice) → First 15 minutes
- Click **Voice** or **Play greeting** → hear static WAV (no Sarvam bill)
- `curl -fsS -o /dev/null -w "%{http_code}\n" https://datakru.com/static/voice/disha/hello_en.wav` → 200
- Register throwaway → welcome mail from **DataKru Team**

Test welcome from server:
```bash
kubectl -n datakru-prod exec deploy/datakru-app -- python -c "
from app.services.welcome_email import send_welcome_email
print('SENT' if send_welcome_email('mail-test', 'YOU@email.com', 'Aditya') else 'FAIL')
"
```

SMTP env in pod:
```bash
kubectl -n datakru-prod exec deploy/datakru-app -- printenv | grep '^SMTP_'
```
