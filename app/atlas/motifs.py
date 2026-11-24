"""Known-good motif runners for auto-v0 (DuckDB SQL; Cypher twins in cypher/)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.atlas.pack import load_pack
from app.atlas.store import connect

CYPHER_DIR = Path(__file__).resolve().parent / "cypher"

MOTIF_SQL = {
    "replacement_cycle": """
        SELECT
            p.id AS person_id,
            v.id AS vehicle_id,
            v.make AS make,
            v.model AS model,
            v.segment AS segment,
            v.age_years AS age_years,
            l.id AS listing_id,
            l.model AS listing_model,
            l.segment AS listing_segment,
            vw.view_count AS view_count,
            (
                p.id || ' -[:OWNS]-> ' || v.id ||
                ' -[:VIEWED]-> ' || l.id
            ) AS evidence_path,
            (
                p.id || ' owns a ' || CAST(v.age_years AS VARCHAR) ||
                '-year ' || v.segment || ' (' || v.make || ' ' || v.model ||
                ') and viewed ' || l.model || ' ' || CAST(vw.view_count AS VARCHAR) || ' times.'
            ) AS why_sentence,
            (v.age_years * 10 + vw.view_count) AS score
        FROM person p
        JOIN owns o ON o.person_id = p.id
        JOIN vehicle v ON v.id = o.vehicle_id
        JOIN viewed vw ON vw.person_id = p.id
        JOIN listing l ON l.id = vw.listing_id
        WHERE p.consent = TRUE
          AND v.age_years >= 5
          AND vw.view_count >= 2
          AND l.segment <> v.segment
        ORDER BY score DESC
    """,
    "stock_match": """
        SELECT
            p.id AS person_id,
            l.id AS listing_id,
            l.model AS listing_model,
            vw.view_count AS view_count,
            d.id AS dealer_id,
            d.location AS location,
            (
                p.id || ' -[:VIEWED]-> ' || l.id ||
                ' -[:STOCKED_AT]-> ' || d.id ||
                ' ; ' || p.id || ' -[:LIVES_IN]-> ' || g.id
            ) AS evidence_path,
            (
                p.id || ' viewed ' || l.model || ' ' || CAST(vw.view_count AS VARCHAR) ||
                ' times; ' || d.id || ' has it in ' || d.location || '.'
            ) AS why_sentence,
            (vw.view_count * 12) AS score
        FROM person p
        JOIN viewed vw ON vw.person_id = p.id
        JOIN listing l ON l.id = vw.listing_id
        JOIN stocked_at sa ON sa.listing_id = l.id
        JOIN dealer d ON d.id = sa.dealer_id
        JOIN lives_in li ON li.person_id = p.id
        JOIN geo_area g ON g.id = li.geo_id
        WHERE p.consent = TRUE
          AND vw.view_count >= 3
          AND d.geo_id = p.geo_id
        ORDER BY score DESC
    """,
    "finance_ready": """
        SELECT
            p.id AS person_id,
            liq.id AS loan_inquiry_id,
            liq.model_interest AS model_interest,
            liq.status AS status,
            l.id AS listing_id,
            l.model AS listing_model,
            vw.view_count AS view_count,
            (
                p.id || ' -[:INQUIRED]-> ' || liq.id ||
                ' -[:VIEWED]-> ' || l.id
            ) AS evidence_path,
            (
                p.id || ' inquired about ' || liq.model_interest ||
                ' financing and viewed matching listings; inquiry status is ' ||
                liq.status || '.'
            ) AS why_sentence,
            (vw.view_count * 15) AS score
        FROM person p
        JOIN inquired iq ON iq.person_id = p.id
        JOIN loan_inquiry liq ON liq.id = iq.loan_inquiry_id
        JOIN viewed vw ON vw.person_id = p.id
        JOIN listing l ON l.id = vw.listing_id
        WHERE p.consent = TRUE
          AND liq.status = 'open'
          AND (
                lower(l.model) = lower(liq.model_interest)
                OR lower(l.model) LIKE '%' || lower(liq.model_interest) || '%'
              )
        ORDER BY score DESC
    """,
}


def cypher_for(motif_id: str) -> str:
    path = CYPHER_DIR / f"{motif_id}.cypher"
    if not path.is_file():
        raise FileNotFoundError(f"Cypher motif missing: {path}")
    return path.read_text(encoding="utf-8").strip()


def run_motif(
    user_id: int,
    motif_id: str,
    *,
    pack_id: str = "auto_v0",
    base: str | None = None,
    limit: int = 25,
) -> Dict[str, Any]:
    pack = load_pack(pack_id)
    known = {m["id"]: m for m in (pack.get("motifs") or []) if m.get("id")}
    if motif_id not in known:
        raise ValueError(f"Unknown motif: {motif_id}")
    sql = MOTIF_SQL.get(motif_id)
    if not sql:
        raise ValueError(f"No SQL runner for motif: {motif_id}")

    con = connect(user_id, pack_id, base)
    try:
        result = con.execute(sql).fetchdf()
    finally:
        con.close()

    if limit and len(result) > limit:
        result = result.head(limit)

    leads: List[Dict[str, Any]] = []
    for _, row in result.iterrows():
        leads.append(
            {
                "person_id": row["person_id"],
                "score": float(row["score"]),
                "motif_id": motif_id,
                "evidence_path": row["evidence_path"],
                "why_sentence": row["why_sentence"],
                "status": "new",
                "details": {
                    k: (None if (isinstance(v, float) and v != v) else v)
                    for k, v in row.items()
                    if k
                    not in (
                        "person_id",
                        "score",
                        "evidence_path",
                        "why_sentence",
                    )
                },
            }
        )

    return {
        "pack_id": pack_id,
        "motif_id": motif_id,
        "label": known[motif_id].get("label") or motif_id,
        "starter": known[motif_id].get("starter") or "",
        "cypher": cypher_for(motif_id),
        "engine": "duckdb_sql",
        "lead_count": len(leads),
        "leads": leads,
    }


def materialize_leads(
    user_id: int,
    *,
    pack_id: str = "auto_v0",
    base: str | None = None,
) -> Dict[str, Any]:
    """Write atlas_leads from all v1 motifs into the DuckDB file."""
    import duckdb
    from app.atlas.paths import duckdb_path

    all_leads: List[Dict[str, Any]] = []
    for motif_id in MOTIF_SQL:
        payload = run_motif(user_id, motif_id, pack_id=pack_id, base=base)
        all_leads.extend(payload["leads"])

    path = duckdb_path(user_id, pack_id, base)
    con = duckdb.connect(str(path))
    try:
        rows = [
            {
                "person_id": lead["person_id"],
                "score": lead["score"],
                "motif_id": lead["motif_id"],
                "evidence_path": lead["evidence_path"],
                "why_sentence": lead["why_sentence"],
                "status": lead["status"],
                "details_json": json.dumps(lead.get("details") or {}),
            }
            for lead in all_leads
        ]
        import pandas as pd

        frame = pd.DataFrame(rows)
        if frame.empty:
            frame = pd.DataFrame(
                columns=[
                    "person_id",
                    "score",
                    "motif_id",
                    "evidence_path",
                    "why_sentence",
                    "status",
                    "details_json",
                ]
            )
        con.register("_leads", frame)
        con.execute("CREATE OR REPLACE TABLE atlas_leads AS SELECT * FROM _leads")
        con.unregister("_leads")
    finally:
        con.close()

    return {"pack_id": pack_id, "lead_count": len(all_leads), "leads": all_leads}


def match_starter_question(question: str, pack_id: str = "auto_v0") -> Optional[str]:
    """Map a starter chip (or close paraphrase) to a motif id."""
    text = (question or "").strip().lower()
    if not text:
        return None
    for motif in load_pack(pack_id).get("motifs") or []:
        starter = (motif.get("starter") or "").strip().lower()
        if starter and starter == text:
            return motif["id"]
        if motif["id"].replace("_", " ") in text:
            return motif["id"]
    # Soft matches for the three locked starters
    if "aging" in text or ("owns" in text and "looked" in text):
        return "replacement_cycle"
    if "stock" in text or "nearby" in text:
        return "stock_match"
    if "loan" in text or "financ" in text:
        return "finance_ready"
    return None
