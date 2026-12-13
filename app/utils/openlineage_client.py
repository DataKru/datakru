"""
OpenLineage Client for DataKru
Implements lineage tracking directly without external dependencies
"""

import json
import uuid
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import os
import sqlite3
from pathlib import Path
import requests

logger = logging.getLogger(__name__)

class OpenLineageClient:
    """OpenLineage client for direct lineage tracking"""
    
    def __init__(self, storage_path: str = "lineage_data", marquez_url: str = "http://localhost:5000"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(exist_ok=True)
        self.db_path = self.storage_path / "lineage.db"
        self.marquez_url = marquez_url
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database for lineage storage"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create tables for lineage data
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS namespaces (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS datasets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace_id INTEGER,
                    name TEXT NOT NULL,
                    type TEXT DEFAULT 'DB_TABLE',
                    description TEXT,
                    fields TEXT,  -- JSON string
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (namespace_id) REFERENCES namespaces (id),
                    UNIQUE(namespace_id, name)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace_id INTEGER,
                    name TEXT NOT NULL,
                    type TEXT DEFAULT 'BATCH',
                    description TEXT,
                    inputs TEXT,  -- JSON string
                    outputs TEXT,  -- JSON string
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (namespace_id) REFERENCES namespaces (id),
                    UNIQUE(namespace_id, name)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    job_id INTEGER,
                    state TEXT DEFAULT 'RUNNING',
                    start_time TIMESTAMP,
                    end_time TIMESTAMP,
                    run_args TEXT,  -- JSON string
                    inputs TEXT,    -- JSON string
                    outputs TEXT,   -- JSON string
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (job_id) REFERENCES jobs (id)
                )
            ''')
            
            # Ensure datakru namespace exists
            cursor.execute('''
                INSERT OR IGNORE INTO namespaces (name) VALUES ('datakru')
            ''')
            
            conn.commit()
            conn.close()
            logger.info("Lineage database initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize lineage database: {e}")
    
    def create_namespace(self, namespace: str, owner: str = "datakru", description: str = "") -> Dict:
        """Create a namespace"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR IGNORE INTO namespaces (name) VALUES (?)
            ''', (namespace,))
            
            conn.commit()
            conn.close()
            
            return {"status": "success", "namespace": namespace}
        except Exception as e:
            logger.error(f"Failed to create namespace: {e}")
            return {"status": "error", "error": str(e)}
    
    def create_dataset(self, namespace: str, dataset_name: str, dataset_type: str = "DB_TABLE",
                      description: str = "", fields: List[Dict] = None) -> Dict:
        """Create a dataset"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get namespace ID
            cursor.execute('SELECT id FROM namespaces WHERE name = ?', (namespace,))
            namespace_row = cursor.fetchone()
            if not namespace_row:
                # Create namespace if it doesn't exist
                cursor.execute('INSERT INTO namespaces (name) VALUES (?)', (namespace,))
                namespace_id = cursor.lastrowid
            else:
                namespace_id = namespace_row[0]
            
            # Create dataset
            fields_json = json.dumps(fields or [])
            cursor.execute('''
                INSERT OR REPLACE INTO datasets (namespace_id, name, type, description, fields)
                VALUES (?, ?, ?, ?, ?)
            ''', (namespace_id, dataset_name, dataset_type, description, fields_json))
            
            conn.commit()
            conn.close()
            
            return {"status": "success", "dataset": dataset_name}
        except Exception as e:
            logger.error(f"Failed to create dataset: {e}")
            return {"status": "error", "error": str(e)}
    
    def create_job(self, namespace: str, job_name: str, job_type: str = "BATCH",
                   description: str = "", inputs: List[str] = None, outputs: List[str] = None) -> Dict:
        """Create a job"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get namespace ID
            cursor.execute('SELECT id FROM namespaces WHERE name = ?', (namespace,))
            namespace_row = cursor.fetchone()
            if not namespace_row:
                cursor.execute('INSERT INTO namespaces (name) VALUES (?)', (namespace,))
                namespace_id = cursor.lastrowid
            else:
                namespace_id = namespace_row[0]
            
            # Create job
            inputs_json = json.dumps(inputs or [])
            outputs_json = json.dumps(outputs or [])
            # Upsert in place. INSERT OR REPLACE deleted the old row and issued a new id, which
            # orphaned every earlier run of a job that reuses the same name (e.g. the same file names).
            cursor.execute('''
                INSERT INTO jobs (namespace_id, name, type, description, inputs, outputs)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(namespace_id, name) DO UPDATE SET
                    type = excluded.type,
                    description = excluded.description,
                    inputs = excluded.inputs,
                    outputs = excluded.outputs
            ''', (namespace_id, job_name, job_type, description, inputs_json, outputs_json))
            
            conn.commit()
            conn.close()
            
            return {"status": "success", "job": job_name}
        except Exception as e:
            logger.error(f"Failed to create job: {e}")
            return {"status": "error", "error": str(e)}
    
    def start_run(self, namespace: str, job_name: str, run_id: str = None,
                  run_args: Dict = None, nominal_start_time: str = None) -> Dict:
        """Start a job run"""
        try:
            if not run_id:
                run_id = str(uuid.uuid4())
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get job ID
            cursor.execute('''
                SELECT j.id FROM jobs j 
                JOIN namespaces n ON j.namespace_id = n.id 
                WHERE n.name = ? AND j.name = ?
            ''', (namespace, job_name))
            job_row = cursor.fetchone()
            
            if not job_row:
                return {"status": "error", "error": "Job not found"}
            
            job_id = job_row[0]
            start_time = nominal_start_time or datetime.now(timezone.utc).isoformat()
            run_args_json = json.dumps(run_args or {})
            
            # Create run
            cursor.execute('''
                INSERT OR REPLACE INTO runs (id, job_id, state, start_time, run_args)
                VALUES (?, ?, ?, ?, ?)
            ''', (run_id, job_id, "RUNNING", start_time, run_args_json))
            
            conn.commit()
            conn.close()
            
            # Also send to Marquez
            self._send_to_marquez(namespace, job_name, run_id, None, None, "START")
            
            return {"status": "success", "run_id": run_id}
        except Exception as e:
            logger.error(f"Failed to start run: {e}")
            return {"status": "error", "error": str(e)}
    
    def complete_run(self, namespace: str, job_name: str, run_id: str,
                     outputs: List[Dict] = None, inputs: List[Dict] = None) -> Dict:
        """Complete a job run"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get job ID
            cursor.execute('''
                SELECT j.id FROM jobs j 
                JOIN namespaces n ON j.namespace_id = n.id 
                WHERE n.name = ? AND j.name = ?
            ''', (namespace, job_name))
            job_row = cursor.fetchone()
            
            if not job_row:
                return {"status": "error", "error": "Job not found"}
            
            job_id = job_row[0]
            end_time = datetime.now(timezone.utc).isoformat()
            outputs_json = json.dumps(outputs or [])
            inputs_json = json.dumps(inputs or [])
            
            # Update run
            # Run ids are unique; also re-attach the run to the job's current id.
            cursor.execute('''
                UPDATE runs 
                SET state = ?, end_time = ?, outputs = ?, inputs = ?, job_id = ?
                WHERE id = ?
            ''', ("COMPLETED", end_time, outputs_json, inputs_json, job_id, run_id))
            
            conn.commit()
            conn.close()
            
            # Also send to Marquez
            self._send_to_marquez(namespace, job_name, run_id, outputs, inputs, "COMPLETE")
            
            return {"status": "success", "run_id": run_id}
        except Exception as e:
            logger.error(f"Failed to complete run: {e}")
            return {"status": "error", "error": str(e)}

    def fail_run(
        self,
        namespace: str,
        job_name: str,
        run_id: str,
        error_message: str = None,
    ) -> Dict:
        """Mark a job run as FAILED and emit OpenLineage FAIL to Marquez."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT j.id FROM jobs j
                JOIN namespaces n ON j.namespace_id = n.id
                WHERE n.name = ? AND j.name = ?
                """,
                (namespace, job_name),
            )
            job_row = cursor.fetchone()
            if not job_row:
                conn.close()
                return {"status": "error", "error": "Job not found"}

            job_id = job_row[0]
            end_time = datetime.now(timezone.utc).isoformat()
            cursor.execute(
                """
                UPDATE runs
                SET state = ?, end_time = ?
                WHERE id = ? AND job_id = ?
                """,
                ("FAILED", end_time, run_id, job_id),
            )
            conn.commit()
            conn.close()

            facets = {}
            if error_message:
                facets["errorMessage"] = {
                    "_producer": "https://github.com/DataKru/DataKru",
                    "_schemaURL": "https://openlineage.io/spec/facets/1-0-0/ErrorMessageRunFacet.json",
                    "message": str(error_message)[:2000],
                }
            self._send_to_marquez(
                namespace,
                job_name,
                run_id,
                None,
                None,
                "FAIL",
                run_facets=facets,
            )
            return {"status": "success", "run_id": run_id}
        except Exception as e:
            logger.error(f"Failed to fail run: {e}")
            return {"status": "error", "error": str(e)}
    
    def get_run(self, run_id: str) -> Optional[Dict]:
        """One run by id, with its job name when the job row still exists."""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                '''
                SELECT r.id, r.state, r.start_time, r.end_time, r.run_args, r.inputs, r.outputs,
                       j.name AS job_name, j.description AS job_description
                FROM runs r LEFT JOIN jobs j ON r.job_id = j.id
                WHERE r.id = ?
                ''',
                (run_id,),
            ).fetchone()
            conn.close()
            if not row:
                return None
            return {
                "id": row["id"],
                "state": row["state"],
                "start_time": row["start_time"],
                "end_time": row["end_time"],
                "run_args": json.loads(row["run_args"] or "{}"),
                "inputs": json.loads(row["inputs"] or "[]"),
                "outputs": json.loads(row["outputs"] or "[]"),
                "job_name": row["job_name"],
                "job_description": row["job_description"],
            }
        except Exception as e:
            logger.error(f"Failed to read run {run_id}: {e}")
            return None

    def get_lineage_data(self, namespace: str = "datakru") -> Dict:
        """Get all lineage data for a namespace"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get namespace info
            cursor.execute('SELECT * FROM namespaces WHERE name = ?', (namespace,))
            namespace_data = cursor.fetchone()
            
            if not namespace_data:
                return {"status": "error", "error": "Namespace not found"}
            
            # Get datasets
            cursor.execute('''
                SELECT d.* FROM datasets d 
                JOIN namespaces n ON d.namespace_id = n.id 
                WHERE n.name = ?
            ''', (namespace,))
            datasets = cursor.fetchall()
            
            # Get jobs
            cursor.execute('''
                SELECT j.* FROM jobs j 
                JOIN namespaces n ON j.namespace_id = n.id 
                WHERE n.name = ?
            ''', (namespace,))
            jobs = cursor.fetchall()
            
            # Get runs
            cursor.execute('''
                SELECT r.* FROM runs r 
                JOIN jobs j ON r.job_id = j.id 
                JOIN namespaces n ON j.namespace_id = n.id 
                WHERE n.name = ?
                ORDER BY r.created_at DESC
            ''', (namespace,))
            runs = cursor.fetchall()
            
            conn.close()
            
            # Format datasets
            formatted_datasets = []
            for dataset in datasets:
                formatted_datasets.append({
                    "id": dataset[0],
                    "namespace_id": dataset[1],
                    "name": dataset[2],
                    "type": dataset[3],
                    "description": dataset[4],
                    "fields": json.loads(dataset[5] or "[]"),
                    "created_at": dataset[6]
                })
            
            # Format jobs
            formatted_jobs = []
            for job in jobs:
                formatted_jobs.append({
                    "id": job[0],
                    "namespace_id": job[1],
                    "name": job[2],
                    "type": job[3],
                    "description": job[4],
                    "inputs": json.loads(job[5] or "[]"),
                    "outputs": json.loads(job[6] or "[]"),
                    "created_at": job[7]
                })
            
            # Format runs
            formatted_runs = []
            for run in runs:
                formatted_runs.append({
                    "id": run[0],
                    "job_id": run[1],
                    "state": run[2],
                    "start_time": run[3],
                    "end_time": run[4],
                    "run_args": json.loads(run[5] or "{}"),
                    # Table order is (..., run_args, inputs, outputs); these were previously swapped.
                    "inputs": json.loads(run[6] or "[]"),
                    "outputs": json.loads(run[7] or "[]"),
                    "created_at": run[8]
                })
            
            return {
                "status": "success",
                "namespace": namespace,
                "datasets_count": len(formatted_datasets),
                "jobs_count": len(formatted_jobs),
                "runs_count": len(formatted_runs),
                "datasets": formatted_datasets,
                "jobs": formatted_jobs,
                "runs": formatted_runs
            }
            
        except Exception as e:
            logger.error(f"Failed to get lineage data: {e}")
            return {"status": "error", "error": str(e)}
    
    def export_openlineage_events(self, namespace: str = "datakru") -> List[Dict]:
        """Export lineage data as OpenLineage events"""
        try:
            lineage_data = self.get_lineage_data(namespace)
            if lineage_data["status"] != "success":
                return []
            
            events = []
            
            # Convert to OpenLineage format
            for run_data in lineage_data["runs"]:
                event = {
                    "eventType": "COMPLETE",
                    "eventTime": run_data["created_at"],
                    "run": {
                        "facets": {},
                        "id": run_data["id"]
                    },
                    "job": {
                        "namespace": namespace,
                        "name": "data_processing_job"
                    },
                    "inputs": run_data.get("inputs") or [],
                    "outputs": run_data.get("outputs") or []
                }
                events.append(event)
            
            return events
            
        except Exception as e:
            logger.error(f"Failed to export OpenLineage events: {e}")
            return []
    
    def _send_to_marquez(
        self,
        namespace: str,
        job_name: str,
        run_id: str,
        outputs: List[Dict] = None,
        inputs: List[Dict] = None,
        event_type: str = "COMPLETE",
        run_facets: Dict = None,
    ) -> bool:
        """Send lineage event to Marquez"""
        try:
            event = {
                "eventType": event_type,
                "eventTime": datetime.now(timezone.utc).isoformat(),
                "run": {
                    "runId": run_id,
                    "facets": run_facets or {},
                },
                "job": {
                    "namespace": namespace,
                    "name": job_name
                },
                "inputs": inputs or [],
                "outputs": outputs or [],
                "producer": "https://github.com/DataKru/DataKru",
                "schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json#/definitions/RunEvent"
            }
            
            # Send to Marquez API
            response = requests.post(
                f"{self.marquez_url}/api/v1/lineage",
                json=event,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            
            if response.status_code in [200, 201]:
                logger.info(f"Successfully sent event to Marquez: {run_id}")
                return True
            else:
                logger.warning(f"Marquez API returned status {response.status_code}: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            logger.warning(f"Failed to send event to Marquez: {e}")
            return False
        except Exception as e:
            logger.error(f"Error sending to Marquez: {e}")
            return False

    def ping_marquez(self) -> bool:
        """Return True when the Marquez API answers /api/v1/namespaces."""
        try:
            response = requests.get(
                f"{self.marquez_url}/api/v1/namespaces",
                timeout=5,
            )
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False
    
    def sync_existing_data_to_marquez(self, namespace: str = "datakru") -> Dict:
        """Sync existing lineage data to Marquez"""
        try:
            lineage_data = self.get_lineage_data(namespace)
            if lineage_data["status"] != "success":
                return {"status": "error", "error": "Failed to get lineage data"}
            
            synced_count = 0
            
            # Sync datasets
            for dataset in lineage_data["datasets"]:
                dataset_name = dataset[2]  # name column
                fields = json.loads(dataset[5] or "[]")  # fields column
                
                # Create dataset in Marquez
                self._create_dataset_in_marquez(namespace, dataset_name, fields)
                synced_count += 1
            
            # Sync jobs and runs
            for job in lineage_data["jobs"]:
                job_name = job[2]  # name column
                inputs = json.loads(job[5] or "[]")  # inputs column
                outputs = json.loads(job[6] or "[]")  # outputs column
                
                # Create job in Marquez
                self._create_job_in_marquez(namespace, job_name, inputs, outputs)
                synced_count += 1
            
            # Sync runs
            for run in lineage_data["runs"]:
                run_id = run[0]  # id column
                job_id = run[1]  # job_id column
                state = run[2]  # state column
                start_time = run[3]  # start_time column
                end_time = run[4]  # end_time column
                inputs = json.loads(run[7] or "[]")  # inputs column
                outputs = json.loads(run[6] or "[]")  # outputs column
                
                # Get job name for this run
                job_name = self._get_job_name_by_id(job_id)
                if job_name:
                    # Send run event to Marquez
                    self._send_to_marquez(namespace, job_name, run_id, outputs, inputs, state)
                    synced_count += 1
            
            return {
                "status": "success", 
                "synced_items": synced_count,
                "message": f"Successfully synced {synced_count} items to Marquez"
            }
            
        except Exception as e:
            logger.error(f"Failed to sync data to Marquez: {e}")
            return {"status": "error", "error": str(e)}
    
    def _create_dataset_in_marquez(self, namespace: str, dataset_name: str, fields: List[Dict]) -> bool:
        """Create dataset in Marquez"""
        try:
            # Create dataset via Marquez API
            dataset_data = {
                "name": dataset_name,
                "type": "DB_TABLE",
                "fields": fields
            }
            
            response = requests.put(
                f"{self.marquez_url}/api/v1/namespaces/{namespace}/datasets/{dataset_name}",
                json=dataset_data,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            
            return response.status_code in [200, 201]
            
        except Exception as e:
            logger.warning(f"Failed to create dataset in Marquez: {e}")
            return False
    
    def _create_job_in_marquez(self, namespace: str, job_name: str, inputs: List[str], outputs: List[str]) -> bool:
        """Create job in Marquez"""
        try:
            # Create job via Marquez API
            job_data = {
                "name": job_name,
                "type": "BATCH",
                "inputs": [{"namespace": namespace, "name": inp} for inp in inputs],
                "outputs": [{"namespace": namespace, "name": out} for out in outputs]
            }
            
            response = requests.put(
                f"{self.marquez_url}/api/v1/namespaces/{namespace}/jobs/{job_name}",
                json=job_data,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            
            return response.status_code in [200, 201]
            
        except Exception as e:
            logger.warning(f"Failed to create job in Marquez: {e}")
            return False
    
    def _get_job_name_by_id(self, job_id: int) -> Optional[str]:
        """Get job name by job ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT name FROM jobs WHERE id = ?', (job_id,))
            result = cursor.fetchone()
            
            conn.close()
            
            return result[0] if result else None
            
        except Exception as e:
            logger.error(f"Failed to get job name: {e}")
            return None
