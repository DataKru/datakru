# Voice Test Matrix

This checklist tracks the first release scope for the DataKru voice workflow.

Current production routing assumption:
- Browser hits the monolith UI at `/auth/dashboard`
- Voice requests go to the dedicated microservice under `/voice-api/*`

## Supported Intents

- `help`
- `run_quality`
- `run_pipeline`
- `lineage_lookup`
- `eda_summary`
- `dashboard_open`

## Required Entities

- `run_quality`: `file_path`
- `run_pipeline`: `file_path`
- `lineage_lookup`: `file_name`
- `eda_summary`: `file_path`
- `dashboard_open`: optional `dashboard_id`

## Confirmation Rules

- Confirmation required:
  - `run_quality`
  - `run_pipeline`
  - `eda_summary`
- No confirmation required:
  - `help`
  - `lineage_lookup`
  - `dashboard_open`

## Manual Test Checklist

- Transcript intent routing
  - [ ] `help`
  - [ ] `run quality on uploads/sample.csv`
  - [ ] `run pipeline for uploads/sample.csv`
  - [ ] `show lineage for sample.csv`
  - [ ] `run eda on uploads/sample.csv`
  - [ ] `show my dashboards`

- Clarification and fallback
  - [ ] Unknown utterance returns `unknown_intent`
  - [ ] Missing file path returns `missing_entities`
  - [ ] Side-effect intent without confirmation returns `requires_confirmation=true`

- Auth and policy
  - [ ] Anonymous transcript requests are rejected with `401`
  - [ ] Voice service only forwards allowlisted actions to the monolith
  - [ ] Voice requests over the rate limit are rejected with `429`

- Audio / ASR
  - [ ] `VOICE_ASR_ENABLED=false` returns a clear `503` for `/voice-api/audio`
  - [ ] Hindi audio transcribes successfully when ASR is enabled
  - [ ] English audio transcribes successfully when ASR is enabled
  - [ ] Hinglish command is usable for at least one supported action
  - [ ] Oversized upload returns `413`

- UI
  - [ ] Typed command submit works from the dashboard widget
  - [ ] Browser microphone permission denial shows a useful error
  - [ ] Recorded audio sends to `/voice-api/audio`
  - [ ] Confirmation button replays the transcript with `confirm=true`
  - [ ] Result cards show links or paths returned by the API

## Recommended Sample Commands

- `run quality on uploads/customers.csv`
- `run pipeline for uploads/orders.csv`
- `show lineage for orders.csv`
- `run eda on uploads/sales.csv`
- `show my dashboards`
- `open dashboard 12`

## Environment Notes

- Set `VOICE_ASR_ENABLED=true` to allow server-side audio transcription.
- Default ASR provider is `faster_whisper`.
- Default model is `small`, which is a good starting point for Hindi and English evaluation.
