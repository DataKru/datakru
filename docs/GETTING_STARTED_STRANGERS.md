# Getting started — strangers (15 minutes)

Public URL: **https://datakru.com/docs#get-started**

## Path (golden path)

1. **Register** — `/auth/register`
2. **Upload** — `/tools/ingestion?guide=1&step=ingest` (CSV; see fair-use on `/pricing`)
3. **Pipeline** — `/tools/pipeline?guide=1&step=pipeline` (run a job on your file)
4. **Jobs** — `/tools/jobs?guide=1&step=jobs` (verify status `succeeded`)
5. **Lineage** — `/tools/lineage?guide=1&step=lineage` (OpenLineage; run id = job id)
6. **Optional** — `/tools/ml` after you have a labeled CSV

In-app: shared checklist partial `templates/partials/first_pipeline_checklist.html` on dashboard + tool pages when `?guide=1`.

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

Manual: fresh incognito account → steps 1–5 without 500 on tool pages.
