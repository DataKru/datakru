---
slug: dont-deploy-on-diwali-open-the-sales-csv
title: "Don't Deploy on Diwali. Do Open the Sales CSV"
author: "Aditya Narayan Padhi"
published_date: "2026-11-08"
date_modified: "2026-11-08"
category: Data Quality
tags:
  - Data Quality
excerpt: "Festive-season sales exports are full of duplicate bills, blank units, and messy dates. Here's how to check a Diwali sales CSV before you trust any dashboard — in Excel, Sheets, or DataKru."
quick_answer: "Don't deploy, migrate, or drop tables on Diwali. Do open the festive sales CSV. Duplicate bills, blank units, and empty cells are common after a rush, and they quietly break any revenue number you publish tomorrow. Upload the file to DataKru and ask Disha what's wrong before you trust a dashboard."
faq:
  - question: "Is it safe to deploy on Diwali?"
    answer: "Better not. Festive on-call plus prod access is how weekends disappear."
  - question: "Can DataKru analyze Diwali / festival demand automatically?"
    answer: "Not yet. Festival demand analytics is on the roadmap, not live. What works today is upload → quality → pipeline → jobs → lineage."
  - question: "What does Disha actually find today?"
    answer: "Duplicates and missing values on the file you uploaded."
  - question: "Is DataKru free?"
    answer: "Yes, free beta with fair-use limits. One account per person."
featured: false
featured_image: "/static/blog/diwali-sales-csv-cover.png"
---

Diwali is a bad day to touch production. No deploys. No migrations. No “quickly drop a table.” It is a good day to open the festive sales export you already have.

Rushed billing creates dirty CSVs. Dashboards built on that file will lie about the weekend.

## Why festive CSVs lie

After a rush at the counter, the export often looks fine until you actually look:

- **Duplicate rows.** A bill printed twice, or the same export run twice, shows up as two identical lines. Revenue doubles for free. Nobody asked for that.
- **Blank units / missing amounts.** Someone was in a hurry. The row still exports. Your total quietly skips it—or worse, treats blank as zero.
- **Dates typed by hand.** Mixed formats (day/month, month/day, typos) are common in festive week. Watch for them yourself before you chart “by day.” DataKru’s quality pass today is strong on **duplicates and missing values**, not a full date auditor.

None of this is exotic. It is just what happens when people sell hard and export once at midnight.

## How to check it yourself (Excel / Google Sheets)

For a small file, you can do this by hand:

1. **Duplicates.** Select the table. In Excel use *Data → Remove Duplicates* (or keep a copy and use `COUNTIF` on a key column). In Sheets, *Data → Data cleanup → Remove duplicates*, or `UNIQUE`.
2. **Blanks.** Filter the units, amount, and date columns for empty cells. Fix or exclude those rows before you paste a total into a slide.

That is fine for one small export. It gets painful once the file is large, or once you have to repeat the same check every morning of the festive week.

## How to check it in DataKru (what is live)

What works today is boring on purpose: upload a file, run quality, ask Disha.

1. [Sign up for the free beta](/auth/register) (one account per person).
2. Upload the sales CSV. CSV, Excel, and JSON uploads work today.
3. Ask **Disha**: “what's wrong with my latest file?”
4. Disha runs a quality check and flags **duplicates and missing values**, usually in about a minute.

Optional: try the public sample at [/static/demo/messy-sales.csv](https://datakru.com/static/demo/messy-sales.csv). That file has a **duplicate Delhi row** and **blank cells**—enough to see the flow without using your real sales file.

Festival demand analytics, warehouse connectors, team workspaces, and voice are **not** live. Do not wait for them tonight. Check the file you already have.

## Day-after-Diwali checklist (9 Nov)

- Export sales from POS / Shopify / Excel.
- Do not paste totals into a slide until you have checked duplicates and blanks.
- Upload to DataKru and ask Disha.
- Only then build or refresh a dashboard.

Happy Diwali—then open the CSV.
