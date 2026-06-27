# Getting started — strangers (15 minutes)

Public URL: **https://datakru.com/docs#get-started**

## Path

1. **Register** — `/auth/register`
2. **Upload** — `/tools/ingestion` (CSV; see fair-use on `/pricing`)
3. **Pipeline** — `/tools/pipeline` (run a job on your file)
4. **Jobs** — `/tools/jobs` (verify completion)
5. **Optional** — `/tools/lineage`, `/tools/ml`

## Limits (beta)

Shown on `/pricing` and enforced in app (`413` upload/storage, `429` jobs). UI should show the server message, not a stack trace.

## Support

- `/support`
- hello@datakru.com

## Verify (engineering)

```bash
bash scripts/smoke_stranger_public.sh
python -m unittest tests.test_stranger_activation -v
```

Manual: fresh incognito account → steps 1–4 without 500 on tool pages.
