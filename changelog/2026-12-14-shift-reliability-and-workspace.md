---
date: 2026-12-14
title: Shift workspace, reliable publishing and recovery watches
slug: 2026-12-14-shift-reliability-and-workspace
excerpt: Shift now shows what it is doing, keeps verified briefs verified, and notifies you when a watched product recovers.
---

Shift is still launching soon. These changes are in the build we are preparing for release.

- **Verified briefs stay verified.** A run that succeeded is shown as succeeded everywhere: run, timeline and batch. A later problem cannot overwrite a published brief, and notification problems are reported separately.
- **Recovery watches that notify.** After every verified brief Shift checks your watches and, when a product crosses back to your threshold, posts an in-app notification that opens the exact brief. No duplicates on retry; a watch re-arms after the product dips again.
- **Pause what you mean to pause.** "Pause schedule" and "Pause watch" are separate controls, and both survive a reload.
- **A status area.** Name, state, last successful run, latest verified data date, next check with timezone, data freshness, pending deliveries and active watches. "Waiting for data" is a normal state, not an error.
- **Execution stages** from real backend events: receive, inspect, map, validate, calculate, verify, publish, evaluate watches.
- **Suggestions that fit the brief.** Ask Shift suggests questions from the brief on screen, never a fixed product, and without calling a model.
- **Named workflows, rename and archive.** Archiving stops the schedule and hides the workflow; history is kept and you can restore it.
- **Simpler evidence.** Source files, sales window, snapshot date, formula, quality and approval status up front; internal paths under Technical details.

Read the [Shift guide](/docs/shift) for delivery requirements and what Shift does not do.

## Privacy policy

- `/privacy` now covers the Shift workspace (delivered files, briefs, run history, watches, notifications), Shift retention and archiving, the optional model provider (OpenAI receives only the typed instruction or question and a fixed system prompt; no files, rows or briefs; scheduled runs make no model calls), and in-app-only notifications. Effective date updated to 14 December 2026.
