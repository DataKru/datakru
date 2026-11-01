# Pitch 2 — Airbyte + dbt stitch / tool sprawl

**Use when:** Team already stitches Airbyte (or similar) + dbt + notebooks; wants one surface for jobs + lineage without enterprise tax.

```text
Subject: DataKru — architecture sprint for [Company] (fewer tools, clearer lineage)

Hi [Name],

Many teams at [Company’s stage] land data with Airbyte (or exports), transform in
dbt or notebooks, then lose the thread when something breaks in prod. The bill
and the glue grow faster than the platform team.

DataKru’s wedge: **one governed path**—quality → YAML transforms → pipeline →
jobs → OpenLineage → MLflow—without competing on Databricks feature parity.

I’d like to offer a fixed **Architecture & Restructure Sprint** ($2,000, 1–2 weeks):

• Current-state diagram of your stitch
• Where lineage/jobs/ML reproducibility actually break
• Target reference architecture (SaaS / dedicated k8s / hybrid)
• Prioritized 90-day backlog + readout workshop

No pressure to rip out warehouses. We clarify the path; Phase 2 SOW is optional
if you want us to build.

Worth a 20-minute call this week or next? I can send the one-page SOW afterward.

Best,
Aditya Padhi
aditya.padhi@datakru.com
https://datakru.com
```

**Talk track (30 sec):** “We’re not replacing your warehouse. We’re the governed middle for small teams who are tired of stitching five vendors for one pipeline story.”
