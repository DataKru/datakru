"""atlas_refresh job: synthetic or source CSVs → DuckDB + atlas_leads + lineage."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, Optional

from app.atlas.motifs import materialize_leads
from app.atlas.store import refresh_duckdb
from app.utils.datakru_lineage_tracker import DataKruLineageTracker

logger = logging.getLogger(__name__)


def execute_atlas_refresh_for_user(
    user_id: int,
    *,
    pack_id: str = "auto_v0",
    use_synthetic: bool = True,
    source_dir: Optional[str] = None,
    job_id: Optional[str] = None,
    job_service=None,
    base: Optional[str] = None,
) -> Dict[str, Any]:
    file_name = f"atlas_{pack_id}"
    lineage = DataKruLineageTracker()
    run_id: Optional[str] = None

    def _log(message: str, level: str = "info") -> None:
        if job_service is None or not job_id:
            return
        try:
            job_service.append_log(job_id, level, message[:4000])
        except Exception:
            logger.debug("Could not append atlas job log", exc_info=True)

    try:
        run_id = lineage.track_data_transformation(
            file_name=file_name,
            transformation_type="atlas_refresh",
            user_id=str(user_id),
            run_id=job_id,
        )
    except Exception:
        logger.warning("Atlas lineage start failed", exc_info=True)
        run_id = None

    try:
        _log(f"Refreshing Atlas pack {pack_id}")
        store = refresh_duckdb(
            user_id,
            pack_id=pack_id,
            source_dir=source_dir,
            use_synthetic=use_synthetic,
            base=base,
        )
        _log(
            f"Loaded {store['node_count']} nodes / {store['edge_count']} edges "
            f"into {store['duckdb_path']}"
        )
        leads = materialize_leads(user_id, pack_id=pack_id, base=base)
        _log(f"Materialized {leads['lead_count']} leads across motifs")

        from app.atlas.paths import atlas_root

        reports_dir = atlas_root(user_id, base) / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        results_file = str(
            reports_dir / f"atlas_refresh_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        )
        payload = {
            "pack_id": pack_id,
            "duckdb_path": store["duckdb_path"],
            "csv_dir": store["csv_dir"],
            "table_counts": store["table_counts"],
            "node_count": store["node_count"],
            "edge_count": store["edge_count"],
            "lead_count": leads["lead_count"],
            "leads_preview": leads["leads"][:10],
            "lineage_run_id": run_id,
        }
        with open(results_file, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, default=str)

        try:
            lineage.complete_data_transformation(
                file_name=file_name,
                transformation_type="atlas_refresh",
                run_id=run_id or "",
                input_dataset=f"atlas_csv_{pack_id}",
                output_dataset=f"atlas_graph_{pack_id}",
            )
        except Exception:
            logger.warning("Atlas lineage complete failed", exc_info=True)

        return {
            **payload,
            "results_file": results_file,
        }
    except Exception as exc:
        try:
            lineage.fail_data_transformation(
                file_name=file_name,
                transformation_type="atlas_refresh",
                run_id=run_id or "",
                error_message=str(exc),
            )
        except Exception:
            logger.warning("Atlas lineage fail emit failed", exc_info=True)
        raise
