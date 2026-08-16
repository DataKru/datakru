# Pitch 1 — scripts / spreadsheet fatigue

**Use when:** Lone data person or small team living in Excel + ad-hoc scripts; no platform team.

```text
Subject: DataKru — architecture sprint for [Company] (scripts → governed pipelines)

Hi [Name],

I noticed [Company] is moving a lot of data through [spreadsheets / scripts / a few
warehouse extracts]. That works until quality, lineage, or a first ML experiment
needs to be repeatable.

DataKru is a governed path from upload → pipeline → jobs → lineage → MLflow —
without a Databricks-style lakehouse bill. Open stack under the hood (YAML +
jobs + OpenLineage).

Before any build, I recommend a fixed **Architecture & Restructure Sprint**:

• Map how data moves today (sources → transforms → consumers)
• Gap analysis vs a small-team governed stack
• Target architecture + 90-day backlog
• Written report + 60–90 min readout

Investment: **USD 2,000**, 1–2 weeks remote.
Implementation is a separate SOW only if you want us hands-on after.

If useful, I can send a one-page SOW and propose kickoff weeks of [dates].

Best,
Aditya Padhi
aditya.padhi@datakru.com
https://datakru.com
```

**Talk track (30 sec):** “You don’t need a lakehouse to get lineage and jobs. We map what you have, then give you a backlog you can run—on DataKru or alongside what you already own.”
