"""Text-to-Cypher for Atlas v1.

v1 ships with:
- starter chips → known-good motifs (always work)
- free-text → schema-bound generation when an LLM key is present; otherwise
  a clear rephrase response pointing at the starters

Generated queries are read-only. Unknown labels are rejected before execute.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from app.atlas.motifs import match_starter_question, run_motif
from app.atlas.pack import load_pack, schema_prompt_fragment, starter_chips

logger = logging.getLogger(__name__)

WRITE_RE = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD|CALL)\b",
    re.IGNORECASE,
)


def allowed_labels(pack_id: str = "auto_v0") -> Tuple[set, set]:
    pack = load_pack(pack_id)
    nodes = set((pack.get("entities") or {}).keys())
    edges = set((pack.get("edges") or {}).keys())
    return nodes, edges


def validate_cypher(cypher: str, pack_id: str = "auto_v0") -> Optional[str]:
    """Return an error message if the query is not allowed, else None."""
    text = (cypher or "").strip()
    if not text:
        return "Empty Cypher."
    if WRITE_RE.search(text):
        return "Only read-only MATCH queries are allowed."
    nodes, edges = allowed_labels(pack_id)
    for label in re.findall(r"\(\s*[A-Za-z0-9_]*\s*:\s*([A-Za-z_][A-Za-z0-9_]*)", text):
        if label not in nodes:
            return f"Unknown node label '{label}'."
    for rel in re.findall(r"\[\s*[A-Za-z0-9_]*\s*:\s*([A-Za-z_][A-Za-z0-9_]*)", text):
        if rel not in edges:
            return f"Unknown relationship '{rel}'."
    return None


def _llm_cypher(question: str, pack_id: str) -> Optional[str]:
    """Optional OpenAI-compatible generation. Returns None if unavailable."""
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("ATLAS_LLM_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        logger.info("openai package not installed; free-text Cypher disabled")
        return None
    try:
        client = OpenAI(api_key=api_key, base_url=os.getenv("ATLAS_LLM_BASE_URL") or None)
        model = os.getenv("ATLAS_LLM_MODEL", "gpt-4o-mini")
        schema = schema_prompt_fragment(pack_id)
        completion = client.chat.completions.create(
            model=model,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You write a single openCypher MATCH query for DataKru Atlas. "
                        "Return only the Cypher, no markdown. "
                        f"Schema:\n{schema}"
                    ),
                },
                {"role": "user", "content": question},
            ],
        )
        content = (completion.choices[0].message.content or "").strip()
        content = re.sub(r"^```(?:cypher)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
        return content.strip()
    except Exception:
        logger.warning("Atlas text-to-Cypher LLM call failed", exc_info=True)
        return None


def ask(
    user_id: int,
    question: str,
    *,
    pack_id: str = "auto_v0",
    motif_id: Optional[str] = None,
    base: str | None = None,
) -> Dict[str, Any]:
    chips = starter_chips(pack_id)
    resolved = motif_id or match_starter_question(question, pack_id)

    if resolved:
        payload = run_motif(user_id, resolved, pack_id=pack_id, base=base)
        return {
            "status": "ok",
            "mode": "motif",
            "question": question or payload.get("starter"),
            "cypher": payload["cypher"],
            "validation_error": None,
            "starters": chips,
            **payload,
        }

    generated = _llm_cypher(question, pack_id)
    if not generated:
        return {
            "status": "rephrase",
            "mode": "text2cypher",
            "question": question,
            "message": (
                "Ask one of the starter questions, or set ATLAS_LLM_API_KEY "
                "(or OPENAI_API_KEY) to enable free-text Cypher."
            ),
            "cypher": None,
            "validation_error": None,
            "starters": chips,
            "leads": [],
            "lead_count": 0,
        }

    error = validate_cypher(generated, pack_id)
    if error:
        # one retry with the error in the prompt
        retry_q = f"{question}\n\nPrevious Cypher was rejected: {error}. Fix it."
        generated2 = _llm_cypher(retry_q, pack_id) or generated
        error2 = validate_cypher(generated2, pack_id)
        if error2:
            return {
                "status": "rephrase",
                "mode": "text2cypher",
                "question": question,
                "message": "Could not produce a valid read-only query. Try a starter question.",
                "cypher": generated2,
                "validation_error": error2,
                "starters": chips,
                "leads": [],
                "lead_count": 0,
            }
        generated = generated2

    # PuppyGraph execute lands in week 2/3; until then free-text returns
    # validated Cypher without execution so the contract is visible.
    return {
        "status": "cypher_ready",
        "mode": "text2cypher",
        "question": question,
        "message": (
            "Cypher validated against auto-v0. Wire PuppyGraph to execute "
            "free-text queries; starter motifs already return leads."
        ),
        "cypher": generated,
        "validation_error": None,
        "starters": chips,
        "leads": [],
        "lead_count": 0,
        "engine": "pending_puppygraph",
    }
