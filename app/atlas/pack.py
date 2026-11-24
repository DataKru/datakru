"""Load and validate Atlas ontology packs."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

import yaml

PACK_DIR = Path(__file__).resolve().parents[2] / "config" / "atlas"


@lru_cache(maxsize=8)
def load_pack(pack_id: str = "auto_v0") -> Dict[str, Any]:
    path = PACK_DIR / f"{pack_id}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"Atlas pack not found: {path}")
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict) or data.get("pack_id") != pack_id:
        raise ValueError(f"Invalid pack file: {path}")
    return data


def motif_ids(pack_id: str = "auto_v0") -> List[str]:
    motifs = load_pack(pack_id).get("motifs") or []
    return [m["id"] for m in motifs if isinstance(m, dict) and m.get("id")]


def starter_chips(pack_id: str = "auto_v0") -> List[Dict[str, str]]:
    motifs = load_pack(pack_id).get("motifs") or []
    chips = []
    for motif in motifs:
        if not isinstance(motif, dict) or not motif.get("id"):
            continue
        chips.append(
            {
                "id": motif["id"],
                "label": motif.get("label") or motif["id"],
                "starter": motif.get("starter") or "",
            }
        )
    return chips


def schema_prompt_fragment(pack_id: str = "auto_v0") -> str:
    """Labels and edges the text-to-Cypher prompt is allowed to use."""
    pack = load_pack(pack_id)
    lines = [f"Pack: {pack_id}", "Node labels:"]
    for name, meta in (pack.get("entities") or {}).items():
        attrs = ", ".join(meta.get("attributes") or [])
        lines.append(f"  (:{name} {{id, {attrs}}})")
    lines.append("Relationships (direction fixed):")
    for edge, meta in (pack.get("edges") or {}).items():
        lines.append(f"  (:{meta['from']})-[:{edge}]->(:{meta['to']})")
    lines.append("Rules: MATCH only. No CREATE, MERGE, DELETE, SET, REMOVE, or CALL.")
    return "\n".join(lines)
