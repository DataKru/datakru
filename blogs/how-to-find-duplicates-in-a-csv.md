---
slug: how-to-find-duplicates-in-a-csv
title: "How to find duplicates in a CSV"
seo_title: "How to Find Duplicates in a CSV (Excel, Sheets, Python, CLI)"
author: "Aditya Narayan Padhi"
published_date: "2026-11-11"
date_modified: "2026-11-11"
category: Data Quality
tags:
  - Data Quality
excerpt: "Find duplicate rows in a CSV fast: Excel and Google Sheets, pandas, sort | uniq and csvkit, plus exact vs fuzzy duplicates. Try it on a free sample file."
quick_answer: "For exact duplicate rows, use df[df.duplicated(keep=False)] in pandas, sort file.csv | uniq -d on the command line, or Conditional Formatting → Duplicate values in Excel. For near-duplicates (\"Delhi\" vs \"delhi \"), normalize the values first (trim, lowercase, standardize dates) and then check again, or use fuzzy matching."
faq:
  - question: "How do I find duplicate rows in a CSV without Excel?"
    answer: "Use sort file.csv | uniq -d on Mac or Linux, or df[df.duplicated(keep=False)] in pandas. Both work on files far larger than Excel handles comfortably."
  - question: "How do I find duplicates based on one column only?"
    answer: "In pandas, pass subset=[\"column\"] to duplicated(). In Excel, apply Conditional Formatting → Duplicate Values to just that column."
  - question: "Why doesn't my tool detect duplicates that I can see?"
    answer: "They're probably fuzzy duplicates: different case, trailing spaces, or different date formats. Standardize the values first, then check again."
  - question: "Should I delete duplicates or flag them?"
    answer: "Flag first. Some apparent duplicates are real, like two identical orders on the same day. Confirm with the data owner or the source system before you drop rows, and keep the original file."
featured: false
featured_image: "/static/blog/find-duplicates-csv-cover.png"
---

Duplicates are one of the quietest ways a CSV can mislead you. A repeated order row inflates revenue. A repeated customer row skews your counts. And they're rarely obvious when you scroll.

To follow along, use our public sample file, [messy-sales.csv](https://datakru.com/static/demo/messy-sales.csv). It has 10 rows, and one of them is an exact copy of another:

```csv
city,units,score,order_date
Delhi,12,,2026-10-02
Mumbai,5,80,2026-10-03
Delhi,12,,2026-10-02
...
```

## First decide what "duplicate" means

**Exact duplicate:** every column matches, byte for byte.

**Key duplicate:** the same ID or business key (for example `order_id`) shows up twice, even if other columns differ.

**Fuzzy duplicate:** the same real-world record written differently, like Delhi vs delhi vs New Delhi, or 2026-10-02 vs 02/10/2026.

Most tools catch the first kind easily. The second needs you to choose the key columns. The third needs cleanup before any comparison means anything.

## Method 1: Excel or Google Sheets

**Highlight duplicates in one column (Excel):** select the column, then Home → Conditional Formatting → Highlight Cells Rules → Duplicate Values.

**Find full-row duplicates:** add a helper column that joins the row, then count it:

```excel
=A2&"|"&B2&"|"&C2&"|"&D2
=COUNTIF(E:E, E2)>1
```

Filter for TRUE to see every duplicated row.

**Remove them:** Excel has Data → Remove Duplicates. Google Sheets has Data → Data cleanup → Remove duplicates. Both let you choose which columns count. Work on a copy, because removal is hard to audit afterwards.

Good for small files and one-off checks. It gets slow past a few hundred thousand rows, and Excel can silently reformat dates and leading zeros when it opens a CSV.

## Method 2: Python with pandas

```python
import pandas as pd
df = pd.read_csv("messy-sales.csv")
# Every row that has an exact twin (shows both copies)
print(df[df.duplicated(keep=False)])
# How many extra copies exist
print(df.duplicated().sum())
# Duplicates on a key, e.g. city + order_date
print(df[df.duplicated(subset=["city", "order_date"], keep=False)])
# Drop exact duplicates, keep the first
clean = df.drop_duplicates()
```

On the sample file, `df.duplicated().sum()` returns 1: the second Delhi,12,,2026-10-02 row.

Watch out for one thing: pandas compares values as loaded. "Delhi " and "Delhi" are different, and so are an empty cell and a single space. Normalize first if you care about those:

```python
df["city"] = df["city"].str.strip().str.lower()
df = df.replace(r"^\s*$", pd.NA, regex=True)
```

## Method 3: the command line

Classic Unix (exact full-line duplicates):

```bash
# Skip the header, then show lines that appear more than once
tail -n +2 messy-sales.csv | sort | uniq -d
# With counts
tail -n +2 messy-sales.csv | sort | uniq -c | sort -rn | head
```

This is fast on huge files and needs nothing installed. But it compares raw text lines, so quoting, whitespace and column order all matter, and it can't see columns.

csvkit (column-aware):

```bash
pip install csvkit
# Count values in a key column
csvcut -c city messy-sales.csv | tail -n +2 | sort | uniq -c | sort -rn
# Quick profile of every column, including unique counts
csvstat messy-sales.csv
```

`csvstat` reports unique values per column, which is a fast way to spot an ID column that should be unique but isn't.

## Exact vs fuzzy duplicates

Exact matching misses most real-world duplicates. Common causes:

- Trailing spaces and case: Delhi vs delhi
- Mixed date formats: 2026-10-02 vs 02/10/2026
- Blanks written differently: empty vs a single space vs N/A
- Abbreviations: Bengaluru vs Bangalore

The reliable order is **standardize first, then deduplicate**: trim whitespace, lowercase text, parse dates into one format, and map known synonyms. For what's left, fuzzy matching libraries (for example rapidfuzz in Python) can score similar strings, but review those matches by hand before you delete anything.

## How to do it in DataKru

DataKru is built for exactly this first look at a messy file. Using the same sample:

1. Sign up for the free beta at [datakru.com](https://datakru.com/auth/register).
2. Upload [messy-sales.csv](https://datakru.com/static/demo/messy-sales.csv). It shows up in Recent Files.
3. Ask Disha, the in-product data agent: "what's wrong with my latest file?" She flags the duplicate Delhi row and the missing values in each column.
4. Click **Show analytics** to run the Auto EDA report on the file. Disha asks you to confirm before it runs.

Today Disha checks duplicates and missing values. She doesn't yet flag whitespace-only cells, invalid numbers like `abc`, or bad dates like `32/13/2026`, so use the pandas and csvkit checks above for those.

You can watch the whole flow in the 30-second demo on the [homepage](https://datakru.com/). It's the live UI, not a mockup.

## Related

[Don't Deploy on Diwali. Do Open the Sales CSV](/blogs/dont-deploy-on-diwali-open-the-sales-csv)
