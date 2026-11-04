"""User dbt project storage under uploads/user_{id}/models/."""

from __future__ import annotations

import os
import re
import shutil
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SAMPLE_ORDERS_CSV = """order_id,city,units,amount
1,Mumbai,10,100.0
2,Delhi,5,55.0
3,Pune,8,80.0
4,Mumbai,3,30.0
5,Delhi,12,120.0
"""

SAMPLE_DBT_PROJECT_YML = """name: datakru_sample
version: 1.0.0
config-version: 2
profile: datakru
model-paths: ["models"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
target-path: "target"
clean-targets: ["target", "dbt_packages"]
models:
  datakru_sample:
    +materialized: table
seeds:
  +quote_columns: false
"""

SAMPLE_PROFILES_YML = """datakru:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: "target/datakru.duckdb"
      schema: main
      threads: 2
"""

SAMPLE_STG_ORDERS_SQL = """select
  order_id::integer as order_id,
  city::varchar as city,
  units::integer as units,
  amount::double as amount
from {{ ref('orders') }}
"""

SAMPLE_ORDERS_SUMMARY_SQL = """select
  city,
  count(*) as order_count,
  sum(units) as total_units,
  sum(amount) as total_amount
from {{ ref('stg_orders') }}
group by 1
order by 1
"""

SAMPLE_SCHEMA_YML = """version: 2
models:
  - name: stg_orders
    description: Cleaned orders seed
    columns:
      - name: order_id
        tests: [unique, not_null]
      - name: city
        tests: [not_null]
  - name: orders_summary
    description: Orders rolled up by city
    columns:
      - name: city
        tests: [unique, not_null]
"""


def models_root(user_id: int) -> str:
    return os.path.join("uploads", f"user_{user_id}", "models")


def ensure_models_root(user_id: int) -> str:
    root = models_root(user_id)
    os.makedirs(root, exist_ok=True)
    return root


def slugify(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", (name or "").strip().lower()).strip("-")
    return cleaned[:48] or "project"


def resolve_project_path(user_id: int, project_path: str) -> str:
    root = os.path.abspath(models_root(user_id))
    abs_path = os.path.abspath(project_path.strip())
    if not abs_path.startswith(root + os.sep) and abs_path != root:
        raise PermissionError("Project path is outside your models folder")
    if not os.path.isdir(abs_path):
        raise FileNotFoundError(f"Project not found: {project_path}")
    if not os.path.isfile(os.path.join(abs_path, "dbt_project.yml")):
        raise FileNotFoundError("dbt_project.yml missing in project")
    return abs_path


def list_projects(user_id: int) -> List[Dict[str, Any]]:
    root = ensure_models_root(user_id)
    items: List[Dict[str, Any]] = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        has_project = os.path.isfile(os.path.join(path, "dbt_project.yml"))
        mtime = os.path.getmtime(path)
        items.append(
            {
                "slug": name,
                "path": path,
                "has_dbt_project": has_project,
                "updated_at": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
            }
        )
    return items


def write_sample_project(user_id: int, slug: Optional[str] = None) -> Dict[str, Any]:
    root = ensure_models_root(user_id)
    project_slug = slugify(slug or "sample")
    project_path = os.path.join(root, project_slug)
    if os.path.exists(project_path):
        shutil.rmtree(project_path)

    os.makedirs(os.path.join(project_path, "models", "staging"), exist_ok=True)
    os.makedirs(os.path.join(project_path, "models", "marts"), exist_ok=True)
    os.makedirs(os.path.join(project_path, "seeds"), exist_ok=True)
    os.makedirs(os.path.join(project_path, "macros"), exist_ok=True)
    os.makedirs(os.path.join(project_path, "target"), exist_ok=True)

    with open(os.path.join(project_path, "dbt_project.yml"), "w", encoding="utf-8") as handle:
        handle.write(SAMPLE_DBT_PROJECT_YML)
    with open(os.path.join(project_path, "profiles.yml"), "w", encoding="utf-8") as handle:
        handle.write(SAMPLE_PROFILES_YML)
    with open(os.path.join(project_path, "seeds", "orders.csv"), "w", encoding="utf-8") as handle:
        handle.write(SAMPLE_ORDERS_CSV)
    with open(
        os.path.join(project_path, "models", "staging", "stg_orders.sql"),
        "w",
        encoding="utf-8",
    ) as handle:
        handle.write(SAMPLE_STG_ORDERS_SQL)
    with open(
        os.path.join(project_path, "models", "marts", "orders_summary.sql"),
        "w",
        encoding="utf-8",
    ) as handle:
        handle.write(SAMPLE_ORDERS_SUMMARY_SQL)
    with open(os.path.join(project_path, "models", "schema.yml"), "w", encoding="utf-8") as handle:
        handle.write(SAMPLE_SCHEMA_YML)

    return {"slug": project_slug, "path": project_path, "has_dbt_project": True}


def _find_project_root_in_extract(extract_dir: str) -> str:
    if os.path.isfile(os.path.join(extract_dir, "dbt_project.yml")):
        return extract_dir
    for root, _dirs, files in os.walk(extract_dir):
        if "dbt_project.yml" in files:
            return root
    raise ValueError("Zip does not contain a dbt_project.yml")


def ensure_profiles_yml(project_path: str) -> None:
    profiles_path = os.path.join(project_path, "profiles.yml")
    if os.path.isfile(profiles_path):
        return
    with open(profiles_path, "w", encoding="utf-8") as handle:
        handle.write(SAMPLE_PROFILES_YML)


def unpack_project_zip(user_id: int, zip_path: str, slug: Optional[str] = None) -> Dict[str, Any]:
    root = ensure_models_root(user_id)
    base = slugify(slug or os.path.splitext(os.path.basename(zip_path))[0] or "project")
    project_path = os.path.join(root, base)
    if os.path.exists(project_path):
        shutil.rmtree(project_path)

    staging = os.path.join(root, f".unpack_{base}")
    if os.path.exists(staging):
        shutil.rmtree(staging)
    os.makedirs(staging, exist_ok=True)

    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
            for info in archive.infolist():
                name = info.filename
                if name.startswith("/") or ".." in name.split("/"):
                    raise ValueError("Zip contains unsafe paths")
            archive.extractall(staging)
        found = _find_project_root_in_extract(staging)
        shutil.copytree(found, project_path)
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    ensure_profiles_yml(project_path)
    os.makedirs(os.path.join(project_path, "target"), exist_ok=True)
    return {"slug": base, "path": project_path, "has_dbt_project": True}
