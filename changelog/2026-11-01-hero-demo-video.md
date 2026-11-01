---
date: 2026-11-01
title: Homepage hero now plays a real product demo
slug: 2026-11-01-hero-demo-video
excerpt: The muted hero clip is a 30-second capture of the live product — upload a messy CSV, ask Disha, see the missing-value flags.
---

Public homepage media only. Pricing, auth, and product features are unchanged.

- Replaced the short still-image placeholder at `/static/demo/disha-demo.mp4`, `.webm`, and `disha-demo-poster.png` with a real ~30s capture (each file under 2 MB, `preload="metadata"`).
- The clip is the live UI: homepage, file upload, `messy-sales.csv` in Recent Files, then Disha answering “what's wrong with my latest file?” with the pandas row/column and missing-value summary.
- The dummy CSV used for that capture is at `/static/demo/messy-sales.csv`. It is sample data, not a customer file.
