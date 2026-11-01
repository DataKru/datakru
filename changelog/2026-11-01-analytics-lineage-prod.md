---
date: 2026-11-01
title: Analytics and lineage now reach Metabase and Marquez
slug: 2026-11-01-analytics-lineage-prod
excerpt: DataKru can talk to Metabase and Marquez from inside the cluster, so Show analytics, Open dashboards, and lineage search use the live services.
---

Workspace only. Pricing, auth, and Autopilot are unchanged.

- The app now calls Metabase and Marquez on the in-cluster network. Public dashboard and lineage URLs stay on metabase.datakru.com and marquez.datakru.com.
- Open dashboards lists real Metabase dashboards. Lineage search reads the shared OpenLineage store and reports whether Marquez is connected.
- You still confirm before Disha runs analytics.
