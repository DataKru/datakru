# Uptime monitoring — `/health`

External monitor so you get email/SMS when prod is down.

## Recommended: UptimeRobot (free tier)

1. Sign up: https://uptimerobot.com/
2. **Add monitor**
   - Type: **HTTP(s)**
   - Friendly name: `DataKru prod health`
   - URL: `https://datakru.com/health`
   - Interval: **5 minutes**
   - Alert contacts: your email (and optional SMS)
3. **Keyword monitoring (optional):** response body contains `"healthy"` or `"status"`
4. Save and wait for first **Up** check.

## What to monitor (minimum)

| URL | Why |
|-----|-----|
| `https://datakru.com/health` | App liveness (Tier 1 gate) |
| `https://datakru.com/health/db` | Optional deep check (DB). Add after health-router deploy |

Optional later: voice `/health` if exposed publicly. Dev/staging host is deferred — see [DEV_ENVIRONMENT_DEFERRED.md](DEV_ENVIRONMENT_DEFERRED.md).

## Verify locally

```bash
curl -fsS https://datakru.com/health
# {"status":"healthy"}
curl -fsS https://datakru.com/health/db
# {"status":"healthy","database":"connected",...}
```

Script: `bash scripts/smoke_prod.sh`

Founder steps: [P0_FOUNDER_CHECKLIST.md](P0_FOUNDER_CHECKLIST.md).

## Sign-off

| Monitor | Created | Alert contact | Date verified |
|---------|---------|---------------|---------------|
| UptimeRobot → `/health` | | | |
| UptimeRobot → `/health/db` (optional) | | | |
