"""Load Atlas CSV tables into a per-user DuckDB file."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import duckdb
import pandas as pd

from app.atlas.pack import load_pack
from app.atlas.paths import duckdb_path, ensure_dirs
from app.atlas.synthetic import write_auto_v0_csvs


def _load_csvs(csv_dir: Path) -> Dict[str, pd.DataFrame]:
    frames: Dict[str, pd.DataFrame] = {}
    for path in sorted(csv_dir.glob("*.csv")):
        frames[path.stem] = pd.read_csv(path)
    if not frames:
        raise FileNotFoundError(f"No Atlas CSVs in {csv_dir}")
    return frames


def _props(row: pd.Series, keys: List[str]) -> str:
    payload = {}
    for key in keys:
        if key in row.index:
            value = row[key]
            if pd.isna(value):
                continue
            if hasattr(value, "item"):
                value = value.item()
            payload[key] = value
    return json.dumps(payload, default=str)


def _build_nodes(frames: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    specs = [
        ("person", "Person", ["email_hash", "consent", "last_seen", "household_id", "geo_id"]),
        ("vehicle", "Vehicle", ["make", "model", "segment", "age_years", "odometer_km"]),
        ("listing", "Listing", ["model", "segment", "price_band", "dealer_id"]),
        ("dealer", "Dealer", ["brand", "location", "geo_id", "territory"]),
        ("geo_area", "GeoArea", ["pincode", "name"]),
        ("loan_inquiry", "LoanInquiry", ["person_id", "amount_band", "model_interest", "status"]),
        ("service_visit", "ServiceVisit", ["vehicle_id", "workshop", "visited_on"]),
        ("ad_click", "AdClick", ["person_id", "campaign", "landing_model", "clicked_at"]),
        ("campaign", "Campaign", ["channel", "offer"]),
        ("household", "Household", ["geo_id"]),
        ("search_session", "SearchSession", ["person_id", "models_viewed", "duration_sec", "channel", "started_at"]),
    ]
    for table, label, keys in specs:
        frame = frames.get(table)
        if frame is None:
            continue
        for _, row in frame.iterrows():
            rows.append(
                {
                    "id": str(row["id"]),
                    "type": label,
                    "props_json": _props(row, keys),
                }
            )
    return pd.DataFrame(rows)


def _build_edges(frames: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    edge_specs = [
        ("owns", "OWNS", "person_id", "vehicle_id", ["observed_at"]),
        ("viewed", "VIEWED", "person_id", "listing_id", ["view_count", "observed_at"]),
        ("lives_in", "LIVES_IN", "person_id", "geo_id", ["observed_at"]),
        ("inquired", "INQUIRED", "person_id", "loan_inquiry_id", ["observed_at"]),
        ("stocked_at", "STOCKED_AT", "listing_id", "dealer_id", ["observed_at"]),
        ("has_member", "HAS_MEMBER", "household_id", "person_id", ["observed_at"]),
        ("clicked", "CLICKED", "person_id", "ad_click_id", ["observed_at"]),
        ("serviced_at", "SERVICED_AT", "vehicle_id", "service_visit_id", ["observed_at"]),
    ]
    for table, edge_type, src, dst, keys in edge_specs:
        frame = frames.get(table)
        if frame is None:
            continue
        for _, row in frame.iterrows():
            rows.append(
                {
                    "src_id": str(row[src]),
                    "edge_type": edge_type,
                    "dst_id": str(row[dst]),
                    "props_json": _props(row, keys),
                    "observed_at": str(row.get("observed_at", "")),
                }
            )
    return pd.DataFrame(rows)


def refresh_duckdb(
    user_id: int,
    *,
    pack_id: str = "auto_v0",
    source_dir: str | None = None,
    use_synthetic: bool = True,
    base: str | None = None,
) -> Dict[str, Any]:
    """Materialize pack tables into DuckDB.

    Consent-false people stay in the store; motif runners drop them from answers.
    """
    pack = load_pack(pack_id)
    if use_synthetic and not source_dir:
        written = write_auto_v0_csvs(user_id, base=base)
        csv_dir = Path(next(iter(written.values()))).parent
    elif source_dir:
        csv_dir = Path(source_dir)
        if not csv_dir.is_dir():
            raise FileNotFoundError(f"Atlas source_dir not found: {csv_dir}")
        written = {p.stem: str(p) for p in csv_dir.glob("*.csv")}
    else:
        csv_dir = ensure_dirs(user_id, pack_id, base)
        written = {p.stem: str(p) for p in csv_dir.glob("*.csv")}
        if not written:
            raise FileNotFoundError(
                f"No CSVs for pack {pack_id}. Pass use_synthetic=true or source_dir."
            )

    frames = _load_csvs(csv_dir)
    if "person" in frames and "consent" in frames["person"].columns:
        frames["person"]["consent"] = frames["person"]["consent"].astype(str).str.lower().isin(
            ("true", "1", "yes")
        )
    expected = set()
    for meta in (pack.get("entities") or {}).values():
        expected.add(meta["table"])
    for meta in (pack.get("edges") or {}).values():
        expected.add(meta["table"])
    missing = sorted(expected - set(frames))
    if missing:
        raise ValueError(f"Pack {pack_id} missing tables: {', '.join(missing)}")

    nodes = _build_nodes(frames)
    edges = _build_edges(frames)
    db_file = duckdb_path(user_id, pack_id, base)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    if db_file.exists():
        db_file.unlink()

    table_counts = {name: len(frame) for name, frame in frames.items()}
    con = duckdb.connect(str(db_file))
    try:
        for table_name, frame in frames.items():
            con.register("_tmp_df", frame)
            con.execute(f'CREATE OR REPLACE TABLE "{table_name}" AS SELECT * FROM _tmp_df')
            con.unregister("_tmp_df")

        con.register("_nodes", nodes)
        con.execute("CREATE OR REPLACE TABLE atlas_nodes AS SELECT * FROM _nodes")
        con.unregister("_nodes")

        con.register("_edges", edges)
        con.execute("CREATE OR REPLACE TABLE atlas_edges AS SELECT * FROM _edges")
        con.unregister("_edges")

        meta = {
            "pack_id": pack_id,
            "refreshed_at": datetime.now(timezone.utc).isoformat(),
            "user_id": user_id,
            "csv_dir": str(csv_dir),
            "table_counts": table_counts,
            "node_count": int(len(nodes)),
            "edge_count": int(len(edges)),
        }
        con.execute(
            "CREATE OR REPLACE TABLE atlas_meta AS SELECT ? AS payload",
            [json.dumps(meta)],
        )
    finally:
        con.close()

    return {
        "pack_id": pack_id,
        "duckdb_path": str(db_file),
        "csv_dir": str(csv_dir),
        "csv_files": written,
        "table_counts": table_counts,
        "node_count": int(len(nodes)),
        "edge_count": int(len(edges)),
    }


def connect(
    user_id: int, pack_id: str = "auto_v0", base: str | None = None
) -> duckdb.DuckDBPyConnection:
    path = duckdb_path(user_id, pack_id, base)
    if not path.is_file():
        raise FileNotFoundError(
            f"Atlas store missing at {path}. Run atlas_refresh first."
        )
    return duckdb.connect(str(path), read_only=True)


def list_tables(user_id: int, pack_id: str = "auto_v0", base: str | None = None) -> List[str]:
    con = connect(user_id, pack_id, base)
    try:
        rows = con.execute("SHOW TABLES").fetchall()
        return [r[0] for r in rows]
    finally:
        con.close()
