# Shift live model (LLM) configuration

Shift uses a model for exactly two things:

| Path | What the model does | What it never does |
|---|---|---|
| **Instruction interpretation** (`/api/shift/agent/interpret`, `/agent/activate`) | Classifies the sentence (stockout monitoring / unsupported / needs clarification) and extracts an explicit time, timezone, risk window and lookback. | Pick a time the user did not state; save anything. |
| **Ask Shift routing** (`/api/shift/workflows/{id}/ask`) | Picks **one** registered tool and its typed arguments. | Compute a number, write the answer text, approve or save anything. |

Everything else is deterministic DataKru code: ingestion, mapping, quality, stockout maths, history comparison, extra-unit
maths, evidence, lineage, watch evaluation and **scheduled processing (no model call is ever made by the scheduler or
worker)**. Answer text is built by the server from stored, verified brief values.

If the model is off, unconfigured, slow, rate-limited, returns malformed or invalid output, or tries something that is not
allowed, Shift falls back to its deterministic rules engine and records why. A rules answer is never reported as a model
success (`used_model=false`, `fallback_reason=...`).

## Environment variables

| Variable | Required | Default | Notes |
|---|---|---|---|
| `SHIFT_LLM_PROVIDER` | no | `openai` | `openai`, `sarvam` or `openai_compatible` (aliases: `compatible`, `custom`). |
| `SHIFT_LLM_MODEL` | no for `openai`/`sarvam` | `gpt-6-luna` / `sarvam-105b` | Required for `openai_compatible`. |
| `SHIFT_LLM_REASONING_EFFORT` | no | `none` (openai) | `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, or `off` to omit. Sent as Chat Completions `reasoning_effort`; if the model rejects it Shift retries once without it (unbilled) and records the downgrade. |
| `SHIFT_LLM_PRICE_INPUT_PER_M` / `_OUTPUT_PER_M` / `_CACHED_INPUT_PER_M` | no | verified table | USD per 1M tokens. Built-in verified price: `gpt-6-luna` $0.10 in / $0.50 out / $0.01 cached (OpenAI pricing page, Standard tier, checked 2026-12-13). Any other model has no price unless you set these; its cost is then reported as *unknown*, never guessed. |
| `SHIFT_LLM_DAILY_BUDGET_USD` | no | off | Per-process daily spend cap. A pre-call worst-case estimate is checked; once exhausted, calls are skipped (`budget_exhausted`) and the rules engine answers. Requires a known price. Counted per replica. |
| `SHIFT_LLM_API_KEY` | **yes** to enable the model | – | Store in a Kubernetes secret. Never in the image, repo, logs or a ConfigMap. |
| `SHIFT_LLM_BASE_URL` | only for `openai_compatible` | provider default | `https://` only (plain `http://` only for localhost). No credentials/query in the URL. |
| `SHIFT_LLM_DISABLED` | no | off | `1`/`true` forces the rules engine. |
| `SHIFT_LLM_TIMEOUT_SECONDS` | no | `15` | Clamped to 2–60. Total per attempt. |
| `SHIFT_LLM_MAX_RETRIES` | no | `1` | Clamped to 0–2. Only transient transport faults (timeout, 5xx, connection) are retried. 401/403/404/429/quota are never retried. |
| `SHIFT_LLM_MAX_OUTPUT_TOKENS` | no | `300` | Clamped to 64–1000. Replies are small JSON objects. |
| `SHIFT_LLM_STRUCTURED_MODE` | no | provider default | `json_schema`, `json_object` or `prompt` (schema in the prompt, validated locally). |
| `SHIFT_LLM_CACHE_SECONDS` | no | `600` | Identical instruction from the same user is not re-sent. `0` disables. |

Fallback key variables are honoured **only for their own vendor and host**: `OPENAI_API_KEY` is used only with provider
`openai` (host `api.openai.com`); `SARVAM_API_KEY` / `SARVAM_API_SUBSCRIPTION_KEY` only with `sarvam` (host
`api.sarvam.ai`). An OpenAI key is never sent to Sarvam, to a custom endpoint, or anywhere else. `openai` and `sarvam`
reject any other base URL outright; use `openai_compatible` with its own `SHIFT_LLM_API_KEY` for third-party endpoints.

## Usage, latency and cost per workflow

Accounting lives in an append-only ledger, the table `shift_llm_usage` (created by startup `create_all`, or by
`migrations/create_shift_tables.py`; purely additive). One row per interaction, written when the provider call
happens, never recomputed:

| `source` | meaning | cost |
|---|---|---|
| `provider` | a live provider response (tokens and cost from the provider's own usage figures) | exact |
| `cached` | a recent interpretation reused (`origin_event_id` points at the paid row) | 0 |
| `rules` | answered by the deterministic rules (model disabled, rejected output, budget) | 0 |
| `failed` | a provider request that returned no usable answer | unknown for timeouts, 0 for 4xx rejections |
| `approval` | the user's explicit watch approval (no model involved) | 0 |
| `scheduled` | one scheduled execution, run inside `no_model_calls()`: a measured zero (plus blocked attempts) | 0 |

* **Idempotent.** `event_id` is unique; recording the same call twice is a no-op, so a provider response is counted
  once however often it is read, cached, previewed again or attached.
* **Attribution.** A preview writes an unattributed row. Activation claims it (and the cached rows that reused it)
  for the new workflow with a conditional `UPDATE ... WHERE workflow_id IS NULL`, so concurrent or repeated
  activations cannot double-claim. An abandoned preview keeps its real cost at user level
  (`GET /api/shift/llm-usage`). Cache expiry or a restart never removes a row.
* **Precision.** Cost is stored as an exact integer in nano-USD (`cost_nanousd`); `NULL` means unknown and is shown
  as "cost unknown", never as 0. Rounding happens only for display.
* **Budget.** The daily guard uses the larger of the process counter and the ledger's spend for today, so previews
  and restarts count. `SHIFT_LLM_BUDGET_SHARED=0` restricts it to the process counter (tests use this).
* **Endpoints.** `GET /api/shift/workflows/{id}/llm-usage` (totals, per-task, measured `scheduled_processing`, the
  recent events) and `GET /api/shift/llm-usage` (everything the user spent, attached or not). Workflows that predate
  the ledger keep their old `rules["llm_usage"]` counters, which are merged into the totals.
* **UI.** Run activity labels every answer "Live model response", "Cached model response", "Rules fallback",
  "Provider failure", "Explicit approval" or "Scheduled run (no model)", with provider, model, reasoning effort,
  tool, latency, tokens, cost and fallback reason. It is restored from the ledger after a reload.

The scheduler and worker never call a model: `scheduled_processing.model_calls` is measured from the ledger and is 0.

## Which brief is "latest"

Runs are ordered by their auto-increment id (`app/services/shift/runs.py`); `created_at` has one-second resolution
and run UUIDs carry no order. `ShiftWorkflow.last_verified_run_id` is the single authoritative latest verified
brief; pending, running, blocked or failed runs never replace it, and a late-finishing older run cannot roll it
back. The latest attempt is reported separately (`latest_run_id`, `latest_run_status`). Every brief, ask and
evidence response names `selected_run_id`, `latest_verified_run_id` and `is_latest_verified`, and Ask Shift answers
against the brief on screen, saying which one it used.

## Local development credentials

For local runs only, `app.main` loads a git-ignored `.openaienv` file (also in `.dockerignore`, and blocked from
images by `scripts/verify_image_context.py`). It is skipped when `ENVIRONMENT=production` or `SHIFT_LLM_NO_LOCAL_ENV` is
set, and its values are never printed or logged. Production uses a Kubernetes secret instead.

## Provider notes

- **OpenAI** – default endpoint `https://api.openai.com/v1`, strict `json_schema` structured output. Newer reasoning-style
  models (`o1`/`o3`/`o4`/`gpt-5…`) are called without `temperature`; `max_completion_tokens` is used.
- **Sarvam** – default `https://api.sarvam.ai/v1`, key sent as `api-subscription-key`. Structured outputs are **not
  assumed**: the schema is put in the prompt and the reply is validated locally. *Not verified live.*
- **OpenAI-compatible** – `json_object` mode; if the endpoint rejects `response_format` Shift retries once with the
  schema in the prompt.

## Operator commands

```bash
# Validate configuration only (no network, never prints the key):
python -m app.services.shift.llm --check

# One bounded live request with a synthetic sentence; reports provider, model, latency, tokens:
python -m app.services.shift.llm --ping

# Offline evaluation of instructions A–I with a synthetic stand-in model (clearly labelled MOCK):
python scripts/shift_live_llm_eval.py --mode mock

# Real, paid requests, capped (synthetic fixtures only; only the question text leaves the machine):
python scripts/shift_live_llm_eval.py --mode live --max-calls 25 --json /tmp/shift_live.json
```

`GET /api/shift/llm/status` (authenticated) returns `status`, `provider`, `model`, `structured_mode`. It never returns the
key, the env var holding it, or the endpoint.

## Safety properties (all covered by `tests/test_shift_llm.py`)

- **Registered tools only.** Eight read-only tools plus `clarify` / `unsupported`. Unknown tool names are rejected
  (`fallback_reason=unsupported_tool`). No code, SQL, shell or file access exists on this path.
- **Strict validation.** Intent, tool, product id (pattern + must exist in the verified brief), hour 0–23, minute 0–59,
  IANA timezone, risk window 1–60, lookback 1–90, target/threshold days 0–365 are all range/type checked. Out-of-range or
  malformed values reject the whole model answer (`schema_invalid`) and the rules engine answers instead.
- **The model cannot approve anything.** `create_cover_watch` returns a *proposal* only. Any key like `approved`,
  `approve`, `confirmed`, `allow…` (at any depth) is dropped and recorded as `authorization_attempt_blocked`. Saving a
  watch requires the user's own authenticated `approve_watch` request carrying the server-issued `proposal_id`; the
  proposal is bound to the user, workflow, action, product and threshold, expires after 24 h, and approving twice (or in
  parallel) yields exactly one watch. Approval requests never call a model.
- **Explicit time wins.** A clock time written in the instruction overrides the model; a model-proposed time is ignored
  unless the sentence states a time of day.
- **Grounded answers.** Numbers come from stored verified briefs. Missing sales are reported as "no sales rows",
  zero sales as "zero units sold"; neither is turned into a forecast. First brief → baseline message. A stale workflow
  adds a note naming the last verified date. Unknown product → "can't find P9 in this brief", never a default product.
- **Data minimisation.** The provider receives the instruction or question (≤1200 chars) and a fixed system prompt. No
  CSV rows, file names, product tables or briefs are sent. Provider error bodies are never logged or returned (they can
  echo key fragments).
- **Cost control.** One request per instruction/question (cached for identical instructions), ≤1 retry for transient
  faults, circuit breaker (auth/quota 300 s; 429 honours `Retry-After`, capped at 120 s; repeated transient faults 30 s)
  so an outage or bad key does not turn into repeated paid calls. The blocking call runs in the thread pool, never on the
  event loop.

## Kubernetes (prod overlay; not applied automatically)

`k8s/overlays/prod/app-shift-llm-env.yaml` (app pod only) sets provider/model/timeout/retry/cache and reads the key from
the **optional** secret `shift-llm-secret` (key `api-key`):

```bash
kubectl -n datakru-prod create secret generic shift-llm-secret --from-literal=api-key='<provider key>'
kubectl -n datakru-prod rollout restart deploy/datakru-app     # env from secrets is read at pod start
```

`k8s/base/network-policies.yaml` adds `allow-app-shift-llm-egress` (app pods → TCP 443 to non-private ranges), because the
namespace has `default-deny-egress`. NetworkPolicy cannot filter by hostname; the application enforces the host binding.
The worker needs no model access and none is granted. The scheduler runs in the app process and makes no model calls.

Without the secret the app starts normally and Shift uses the rules engine (Activity shows `fallback: no_api_key`).
