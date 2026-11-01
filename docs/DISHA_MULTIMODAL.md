# Disha multimodal (vision) — follow-on spec

**Status:** Documented for build-on-top. **Not in 1.1.**  
**Parent:** [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) · 1.1 agent loop (plan → confirm → Jobs)

Vision is a new **input**, not a new product. The loop stays:

```
photo or screenshot
    → extract a table
    → user confirms the preview
    → save CSV under uploads/user_*
    → same Disha plan (quality → pipeline → summary)
```

Do not auto-run jobs from an image.

---

## Why this exists

Small-company operators often do not have a CSV. They have:

- a photo of a paper register / khata
- an Excel screenshot on the phone
- a WhatsApp invoice image

1.1 still requires an uploaded file. This spec is how we remove that blocker **without** changing Jobs, confirm, or YAML execution.

Voice already counts as a second modality: STT → the same planner. Vision is the third.

---

## Provider (when we build it)

1.1 text planner stays **Sarvam-105b** (`BRAIN_PROVIDER=sarvam`).

Vision uses the **chat-provider seam**, not a second agent:

| Env | Role |
|-----|------|
| `BRAIN_PROVIDER=openai_compat` | HTTP `/v1/chat/completions` |
| `BRAIN_BASE_URL` | OpenAI, Groq, Gemini-compat, vLLM, etc. |
| `BRAIN_API_KEY` | Provider key |
| `BRAIN_MODEL` | A **vision-capable** model |

Message content parts (OpenAI shape):

```json
[
  {"type": "text", "text": "Extract a table from this sales register photo."},
  {"type": "image_url", "image_url": {"url": "https://..."}}
]
```

Sarvam can stay the default **text** brain even after vision ships. Speech (STT/TTS) is a separate adapter and can stay Sarvam regardless.

---

## Product flow (when we build it)

A. User attaches an image in Disha (or uploads on `/tools/ingestion` with “from photo”).

B. Backend stores the original under the user’s upload dir (not in chat logs).

C. Vision model returns a **preview table**: columns + first N rows + confidence.

D. UI shows the preview. User confirms or edits column names.

E. DataKru writes `uploads/user_{id}/from_photo_{timestamp}.csv`.

F. Disha continues with the existing 1.1 plan: “run quality, then pipeline” on that file after **Confirm**.

Cap image size (fair-use). Reject non-tabular images with a plain explanation.

---

## Safety

- Never create Jobs from an image without an explicit confirm of the **extracted table**.
- Do not persist raw image bytes in `agent_messages` or job logs; store a path/id only.
- Do not send customer photos to a second vendor unless `BRAIN_PROVIDER` is set for vision.
- Strip EXIF GPS before calling a hosted vision API.
- Fair-use: max bytes / images per day, same family as upload caps.

---

## Not in 1.1

- Image upload in the Disha widget
- GPT-4o / Gemini / other vision wiring
- PDF parser
- Handwriting OCR as a separate product
- Claiming “Disha can see pictures” in marketing

---

## Build-on-top checklist (later)

1. Chat provider already accepts multimodal `content` parts (1.1 seam).
2. `POST /api/ingestion/from-image` — store original, return preview table.
3. Confirm UI → write CSV to `uploads/user_*`.
4. Hand the new `file_path` into the existing Disha plan.
5. Honest positioning: “photo of a register → table → you confirm → same pipelines.”

*Written: 2026-10-23 so 1.1+ can implement without rediscovering the decision.*
