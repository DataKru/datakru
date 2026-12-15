---
slug: introducing-datakru-shift
title: "Introducing DataKru Shift: know what could sell out first"
seo_title: "Introducing DataKru Shift: Your AI Inventory Analyst | DataKru"
author: "Aditya Narayan Padhi"
author_title: "Founder, DataKru"
published_date: "2026-12-15"
date_modified: "2026-12-15"
category: Product Updates
tags:
  - Product Updates
excerpt: "Shift is DataKru's AI inventory analyst. It checks your sales and inventory files every morning, flags products with less than 7 days of stock, and tells you when they recover. Free in beta."
meta_description: "Shift is DataKru's AI inventory analyst. It checks your sales and inventory files every morning, flags products with less than 7 days of stock, and tells you when they recover. Free in beta."
faq:
  - question: "What is DataKru Shift?"
    answer: "Shift is DataKru's AI inventory analyst. It checks your sales and inventory files on a daily schedule, flags products with less than 7 days of stock, answers questions about them, and alerts you in the app when they recover."
  - question: "What files do I need?"
    answer: "A sales export and an inventory export, as CSV files. Shift maps the columns for you."
  - question: "Does Shift connect to Shopify?"
    answer: "Not yet. Shift is upload-first today. Connectors are on the roadmap."
  - question: "How does Shift calculate days of cover?"
    answer: "It divides the units in stock by your recent average daily sales. For example, 5 units at 1 sale a day is 5 days of cover."
  - question: "Can I see how Shift got an answer?"
    answer: "Yes. Every answer links back to the source files and the numbers used."
  - question: "Is Shift free?"
    answer: "Yes, during the DataKru beta, with fair-use limits."
featured: false
featured_image: "/static/blog/shift-launch-cover.png"
featured_image_alt: "DataKru Shift, your AI inventory analyst, with Kru the mascot"
cta_url: "/auth/register?next=/tools/shift"
cta_label: "Try Shift free →"
---

Every morning, someone opens two spreadsheets and asks the same question: what's about to run out?

If you run an online store, a D2C brand or a small retail team, you probably know the routine. Export yesterday's sales. Export current stock. Line them up, work out how many days each product has left, and hope you spot the problem before the shelf is empty.

Today we're launching [DataKru Shift](/shift), an AI inventory analyst that does that check for you, every morning, and shows its work.

<figure class="dk-article-figure">
<video controls muted playsinline preload="none" width="1920" height="1080" poster="/static/blog/shift-launch-cover.png" aria-label="DataKru Shift launch film">
<source src="/static/blog/kru-launch-1080p.mp4" type="video/mp4">
<track kind="captions" src="/static/blog/kru-launch-captions.vtt" srclang="en" label="English">
</video>
</figure>

## What Shift does

You give Shift one instruction, like "Every morning at 8:30, flag products that could run out in the next 7 days." Then it gets to work:

- **Reads your two files.** Upload sales.csv and inventory.csv. Shift maps the columns and checks the data quality before it calculates anything.
- **Runs on a schedule.** It checks again on a daily schedule when fresh files arrive, so you're not re-doing the spreadsheet every morning.
- **Publishes a brief.** You get a short list of products with less than 7 days of stock, plus what changed since the last brief.
- **Answers follow-up questions.** Ask Shift things like "How many more units does P2 need for 14 days of cover?"
- **Shows the evidence.** Every answer traces back to the rows in your source files that produced it.
- **Watches for recovery.** Set a [recovery watch](/docs/shift) on a product, and Shift alerts you in the app when it climbs back above the threshold.

## A real example (sample data)

Here's how it plays out with one product, P2, from our sample files:

- **Dec 13:** 20 units in stock, selling about 1 a day. 20 days of cover. Healthy.
- **Dec 14:** Stock drops to 5 units. 5 days of cover, below the 7-day threshold, so P2 shows up in the morning brief as at risk.
- **You ask:** "How many more units does P2 need for 14 days of cover?" Shift answers 9 extra units: 14 needed minus 5 in stock. It shows the sales file (1 unit a day) and the inventory file (5 on hand) behind that number.
- **Dec 15:** A fresh delivery lands. 10 units in stock, with 8 sold over the last 7 days, gives 8.75 days of cover. Your recovery watch sends an alert.

No formulas to maintain. No guessing where a number came from.

## Why "always on Shift"

Most stockouts aren't a surprise in hindsight. The numbers were there, but nobody had time to look that morning. Shift's job is to look every morning, flag what matters, and let you check its reasoning before you act.

## What Shift doesn't do yet

We'd rather tell you now than have you find out later:

- **Upload-first.** You bring CSV files. Shopify, warehouse and API connectors aren't live yet.
- **Alerts stay in the app.** There are no email or WhatsApp alerts yet.
- **It doesn't place orders.** Shift tells you what's at risk and how much you'd need. You decide what to buy.
- **It doesn't forecast everything.** It looks at the next 7 days of stock cover based on your recent sales, not long-term demand forecasts.

## Try it free

Shift is part of the DataKru free beta, with fair-use limits. Bring yesterday's sales export and today's stock file, and see your first brief in a few minutes.

<p class="dk-article-cta"><a class="dk-btn dk-btn-primary" data-blog-cta="inline" href="/auth/register?next=/tools/shift">Try Shift free →</a></p>

Want to start smaller? Our [guide on finding duplicates in a CSV](/blogs/how-to-find-duplicates-in-a-csv) shows the kind of data check Shift runs before it calculates anything.
