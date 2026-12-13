"""
DataKru Lineage Tracker using OpenLineage
Replaces the problematic Marquez integration with direct OpenLineage tracking
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from .openlineage_client import OpenLineageClient
from .observability_urls import lineage_storage_path, marquez_api_url, marquez_ui_url

logger = logging.getLogger(__name__)

class DataKruLineageTracker:
    """High-level lineage tracker for DataKru operations using OpenLineage"""
    
    def __init__(self, storage_path: Optional[str] = None, marquez_url: Optional[str] = None):
        if not storage_path:
            storage_path = lineage_storage_path()
        if not marquez_url:
            marquez_url = marquez_api_url()
        self.client = OpenLineageClient(storage_path, marquez_url)
        self.namespace = "datakru"
        logger.info("DataKru Lineage Tracker initialized with OpenLineage and Marquez integration")
    
    def track_data_ingestion(self, file_name: str, file_path: str, file_size: int,
                            columns: List[str], row_count: int, user_id: str) -> str:
        """Track data ingestion operation"""
        try:
            logger.info(f"Starting lineage tracking for ingestion: {file_name}")
            
            job_name = f"data_ingestion_{file_name.replace('.', '_')}"
            run_id = str(uuid.uuid4())
            
            # Create input dataset (source file)
            input_dataset = f"raw_files_{file_name.replace('.', '_')}"
            logger.info(f"Creating input dataset: {input_dataset}")
            result = self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=input_dataset,
                description=f"Raw uploaded file: {file_name}",
                fields=[{"name": col, "type": "string"} for col in columns]
            )
            if result["status"] == "success":
                logger.info(f"Input dataset created: {input_dataset}")
            else:
                logger.warning(f"Input dataset creation warning: {result.get('error', 'Unknown error')}")
            
            # Create output dataset (processed file)
            output_dataset = f"processed_{file_name.replace('.', '_')}"
            logger.info(f"Creating output dataset: {output_dataset}")
            result = self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=output_dataset,
                description=f"Processed file: {file_name}",
                fields=[{"name": col, "type": "string"} for col in columns]
            )
            if result["status"] == "success":
                logger.info(f"Output dataset created: {output_dataset}")
            else:
                logger.warning(f"Output dataset creation warning: {result.get('error', 'Unknown error')}")
            
            # Create and start job
            logger.info(f"Creating job: {job_name}")
            result = self.client.create_job(
                namespace=self.namespace,
                job_name=job_name,
                description=f"Data ingestion job for {file_name}",
                inputs=[f"dataset:{self.namespace}:{input_dataset}"],
                outputs=[f"dataset:{self.namespace}:{output_dataset}"]
            )
            if result["status"] == "success":
                logger.info(f"Job created: {job_name}")
            else:
                logger.warning(f"Job creation warning: {result.get('error', 'Unknown error')}")
            
            # Start run
            logger.info(f"Starting run: {run_id}")
            result = self.client.start_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                run_args={
                    "file_name": file_name,
                    "file_path": file_path,
                    "file_size": file_size,
                    "user_id": user_id,
                    "row_count": row_count
                }
            )
            
            if result["status"] == "success":
                logger.info(f"Run started successfully: {run_id}")
            else:
                logger.error(f"Run start failed: {result.get('error', 'Unknown error')}")
            
            return run_id
            
        except Exception as e:
            logger.error(f"Lineage tracking failed for ingestion {file_name}: {e}")
            # Return a dummy run ID so the process can continue
            return f"failed_{uuid.uuid4()}"
    
    def complete_data_ingestion(self, file_name: str, user_id: str, run_id: str,
                               processed_columns: List[str], processed_row_count: int):
        """Complete data ingestion tracking"""
        try:
            job_name = f"data_ingestion_{file_name.replace('.', '_')}"
            output_dataset = f"processed_{file_name.replace('.', '_')}"
            
            outputs = [{
                "name": output_dataset,
                "namespace": self.namespace,
                "type": "DB_TABLE",
                "fields": [{"name": col, "type": "string"} for col in processed_columns]
            }]
            
            result = self.client.complete_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                outputs=outputs
            )
            
            if result["status"] == "success":
                logger.info(f"Data ingestion tracking completed: {run_id}")
            else:
                logger.warning(f"Data ingestion completion warning: {result.get('error', 'Unknown error')}")
                
        except Exception as e:
            logger.error(f"Failed to complete data ingestion tracking: {e}")
    
    def track_data_quality_check(self, file_name: str, quality_checks: List[str],
                                user_id: str, run_id: str = None) -> str:
        """Track data quality check operation"""
        try:
            job_name = f"quality_check_{file_name.replace('.', '_')}"
            if not run_id:
                run_id = str(uuid.uuid4())
            
            # Create quality results dataset
            quality_dataset = f"quality_results_{file_name.replace('.', '_')}"
            result = self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=quality_dataset,
                description=f"Quality check results for {file_name}",
                fields=[
                    {"name": "check_type", "type": "string"},
                    {"name": "status", "type": "string"},
                    {"name": "score", "type": "float"}
                ]
            )
            
            # Create job if not exists
            result = self.client.create_job(
                namespace=self.namespace,
                job_name=job_name,
                description=f"Data quality check for {file_name}",
                inputs=[f"dataset:{self.namespace}:processed_{file_name.replace('.', '_')}"],
                outputs=[f"dataset:{self.namespace}:{quality_dataset}"]
            )
            
            # Start run
            result = self.client.start_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                run_args={
                    "file_name": file_name,
                    "quality_checks": quality_checks,
                    "user_id": user_id,
                    "datakru_job_id": run_id,
                }
            )
            
            return run_id
            
        except Exception as e:
            logger.error(f"Quality check lineage tracking failed: {e}")
            return f"failed_{uuid.uuid4()}"

    def complete_data_quality_check(
        self,
        file_name: str,
        run_id: str,
        input_dataset: str = None,
        output_dataset: str = None,
    ) -> None:
        """Complete quality-check lineage (OpenLineage COMPLETE)."""
        if not run_id or str(run_id).startswith("failed_"):
            return
        try:
            job_name = f"quality_check_{file_name.replace('.', '_')}"
            safe = file_name.replace(".", "_")
            inputs = [{
                "name": input_dataset or f"processed_{safe}",
                "namespace": self.namespace,
                "type": "DB_TABLE",
            }]
            outputs = [{
                "name": output_dataset or f"quality_results_{safe}",
                "namespace": self.namespace,
                "type": "DB_TABLE",
            }]
            result = self.client.complete_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                inputs=inputs,
                outputs=outputs,
            )
            if result.get("status") == "success":
                logger.info(f"Quality check lineage completed: {run_id}")
            else:
                logger.warning(
                    f"Quality check lineage completion warning: {result.get('error', 'Unknown error')}"
                )
        except Exception as e:
            logger.error(f"Failed to complete quality check lineage: {e}")

    def fail_data_quality_check(
        self, file_name: str, run_id: str, error_message: str = None
    ) -> None:
        if not run_id or str(run_id).startswith("failed_"):
            return
        try:
            job_name = f"quality_check_{file_name.replace('.', '_')}"
            self.client.fail_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                error_message=error_message,
            )
        except Exception as e:
            logger.error(f"Failed to emit quality FAIL lineage: {e}")
    
    def track_data_transformation(self, file_name: str, transformation_type: str,
                                 user_id: str, run_id: str = None) -> str:
        """Track data transformation operation"""
        try:
            job_name = f"transformation_{transformation_type}_{file_name.replace('.', '_')}"
            if not run_id:
                run_id = str(uuid.uuid4())
            
            # Create transformation results dataset
            transformed_dataset = f"transformed_{transformation_type}_{file_name.replace('.', '_')}"
            result = self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=transformed_dataset,
                description=f"Transformed data for {file_name} using {transformation_type}",
                fields=[{"name": "transformed_column", "type": "string"}]
            )
            
            # Create job
            result = self.client.create_job(
                namespace=self.namespace,
                job_name=job_name,
                description=f"Data transformation ({transformation_type}) for {file_name}",
                inputs=[f"dataset:{self.namespace}:processed_{file_name.replace('.', '_')}"],
                outputs=[f"dataset:{self.namespace}:{transformed_dataset}"]
            )
            
            # Start run
            result = self.client.start_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                run_args={
                    "file_name": file_name,
                    "transformation_type": transformation_type,
                    "user_id": user_id,
                    "datakru_job_id": run_id,
                }
            )
            
            return run_id
            
        except Exception as e:
            logger.error(f"Transformation lineage tracking failed: {e}")
            return f"failed_{uuid.uuid4()}"

    def complete_data_transformation(
        self,
        file_name: str,
        transformation_type: str,
        run_id: str,
        input_dataset: str = None,
        output_dataset: str = None,
        input_datasets: Optional[List[str]] = None,
    ) -> None:
        """Complete transformation/pipeline lineage (OpenLineage COMPLETE).

        ``input_datasets`` records each input separately; ``input_dataset`` is the legacy single name.
        """
        if not run_id or str(run_id).startswith("failed_"):
            return
        try:
            job_name = f"transformation_{transformation_type}_{file_name.replace('.', '_')}"
            safe = file_name.replace(".", "_")
            input_names = [n for n in (input_datasets or []) if n] or [input_dataset or f"processed_{safe}"]
            inputs = [
                {"name": name, "namespace": self.namespace, "type": "DB_TABLE"}
                for name in input_names
            ]
            outputs = [{
                "name": output_dataset
                or f"transformed_{transformation_type}_{safe}",
                "namespace": self.namespace,
                "type": "DB_TABLE",
            }]
            result = self.client.complete_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                inputs=inputs,
                outputs=outputs,
            )
            if result.get("status") == "success":
                logger.info(f"Transformation lineage completed: {run_id}")
            else:
                logger.warning(
                    f"Transformation lineage completion warning: {result.get('error', 'Unknown error')}"
                )
        except Exception as e:
            logger.error(f"Failed to complete transformation lineage: {e}")

    def fail_data_transformation(
        self,
        file_name: str,
        transformation_type: str,
        run_id: str,
        error_message: str = None,
    ) -> None:
        if not run_id or str(run_id).startswith("failed_"):
            return
        try:
            job_name = f"transformation_{transformation_type}_{file_name.replace('.', '_')}"
            self.client.fail_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                error_message=error_message,
            )
        except Exception as e:
            logger.error(f"Failed to emit transformation FAIL lineage: {e}")
    
    def get_lineage_summary(self) -> Dict:
        """Get lineage summary for the datakru namespace"""
        try:
            lineage_data = self.client.get_lineage_data(self.namespace)
            if lineage_data["status"] != "success":
                return lineage_data
            
            # Enhance runs with job names
            enhanced_runs = []
            for run in lineage_data.get("runs", []):
                job_name = self._get_job_name_by_run_id(run["id"])
                enhanced_run = run.copy()
                enhanced_run["job_name"] = job_name or "Data Processing Job"
                enhanced_runs.append(enhanced_run)
            
            lineage_data["runs"] = enhanced_runs
            return lineage_data
            
        except Exception as e:
            logger.error(f"Failed to get lineage summary: {e}")
            return {"status": "error", "error": str(e)}
    
    def export_lineage_events(self) -> List[Dict]:
        """Export lineage data as OpenLineage events"""
        try:
            return self.client.export_openlineage_events(self.namespace)
        except Exception as e:
            logger.error(f"Failed to export lineage events: {e}")
            return []
    
    def get_run_lineage(self, run_id: str, user_id: str) -> Dict:
        """The recorded inputs, job and outputs of exactly one run, if it belongs to ``user_id``.

        Only relationships stored on the run are returned; nothing is inferred from file names.
        Legacy runs that stored "a.csv+b.csv" as one input are split back into separate inputs.
        """
        run = self.client.get_run(run_id)
        if run is None or str((run.get("run_args") or {}).get("user_id")) != str(user_id):
            return {"status": "not_found", "marquez_connected": self.client.ping_marquez()}
        args = run.get("run_args") or {}
        job_name = run.get("job_name")
        if not job_name and args.get("transformation_type") and args.get("file_name"):
            # The job row can be gone for older runs; its name is derived from the run arguments.
            job_name = f"transformation_{args['transformation_type']}_{str(args['file_name']).replace('.', '_')}"
        job = {"name": job_name, "description": run.get("job_description")}

        def names(items):
            out = []
            for item in items or []:
                name = item.get("name") if isinstance(item, dict) else str(item)
                for part in str(name or "").split("+"):
                    part = part.strip()
                    if part and part not in out:
                        out.append(part)
            return out

        inputs = names(run.get("inputs"))
        outputs = names(run.get("outputs"))
        job_name = job.get("name") or "Job"
        return {
            "status": "success",
            "run": {
                "id": run.get("id"),
                "state": run.get("state"),
                "start_time": run.get("start_time"),
                "end_time": run.get("end_time"),
            },
            "job": {"name": job_name, "description": job.get("description")},
            "inputs": inputs,
            "outputs": outputs,
            "recorded": bool(inputs or outputs),
            "marquez_connected": self.client.ping_marquez(),
        }

    def get_data_lineage(self, file_name: str) -> Dict:
        """Search local OpenLineage records (and Marquez, when reachable) for a file."""
        needle = (file_name or "").strip()
        if not needle:
            return {"status": "error", "error": "file_name is required", "matches": []}

        summary = self.get_lineage_summary()
        if summary.get("status") != "success":
            return {
                "status": summary.get("status", "error"),
                "error": summary.get("error", "Failed to load lineage"),
                "file_name": needle,
                "matches": [],
                "datasets": [],
                "jobs": [],
                "runs": [],
                "marquez_connected": self.client.ping_marquez(),
                "marquez_ui_url": marquez_ui_url(),
            }

        lowered = needle.lower()
        safe = needle.replace(".", "_").lower()

        datasets = [
            item for item in summary.get("datasets", [])
            if lowered in (item.get("name") or "").lower()
            or safe in (item.get("name") or "").lower()
            or lowered in (item.get("description") or "").lower()
        ]
        jobs = [
            item for item in summary.get("jobs", [])
            if lowered in (item.get("name") or "").lower()
            or safe in (item.get("name") or "").lower()
            or lowered in (item.get("description") or "").lower()
        ]
        job_ids = {item.get("id") for item in jobs}
        runs = []
        for run in summary.get("runs", []):
            args = run.get("run_args") or {}
            run_file = str(args.get("file_name") or "").lower()
            if run.get("job_id") in job_ids or lowered in run_file or safe in run_file:
                runs.append(run)

        matches = []
        for item in datasets + jobs:
            name = item.get("name")
            if name and name not in matches:
                matches.append(name)
        if needle not in matches:
            matches.insert(0, needle)

        return {
            "status": "success",
            "file_name": needle,
            "matches": matches,
            "datasets": datasets,
            "jobs": jobs,
            "runs": runs,
            "marquez_connected": self.client.ping_marquez(),
            "marquez_ui_url": marquez_ui_url(),
        }

    def get_user_activity(self, user_id: str) -> List[Dict]:
        """Get recent activity for a specific user"""
        try:
            lineage_data = self.client.get_lineage_data(self.namespace)
            if lineage_data["status"] != "success":
                return []
            
            activities = []
            
            # Get recent runs and format them as activities
            for run in lineage_data.get("runs", [])[:10]:  # Last 10 runs
                # Get job name for this run
                job_name = self._get_job_name_by_run_id(run["id"])
                
                activity = {
                    "run_id": run["id"],
                    "job_name": job_name or "Data Processing Job",
                    "status": run["state"].lower() if run["state"] else "unknown",
                    "timestamp": run["start_time"] or run["created_at"],
                    "description": f"Processed data job: {job_name}" if job_name else "Data processing job"
                }
                activities.append(activity)
            
            return activities
            
        except Exception as e:
            logger.error(f"Failed to get user activity: {e}")
            return []
    
    def _get_job_name_by_run_id(self, run_id: str) -> Optional[str]:
        """Get job name by run ID"""
        try:
            lineage_data = self.client.get_lineage_data(self.namespace)
            if lineage_data["status"] != "success":
                return None
            
            # Find the job for this run
            for run in lineage_data.get("runs", []):
                if run["id"] == run_id:
                    job_id = run["job_id"]
                    # Find the job name
                    for job in lineage_data.get("jobs", []):
                        if job["id"] == job_id:
                            return job["name"]
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get job name by run ID: {e}")
            return None
    
    def track_quality_check(self, file_name: str, quality_results: Dict, user_id: str) -> str:
        """Track data quality check operation"""
        try:
            logger.info(f"Starting lineage tracking for quality check: {file_name}")
            
            job_name = f"quality_check_{file_name.replace('.', '_')}"
            run_id = str(uuid.uuid4())
            
            # Create input dataset
            input_dataset = f"processed_{file_name.replace('.', '_')}"
            self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=input_dataset,
                description=f"Processed file for quality check: {file_name}",
                fields=[{"name": "quality_score", "type": "float"}]
            )
            
            # Create output dataset
            output_dataset = f"quality_checked_{file_name.replace('.', '_')}"
            self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=output_dataset,
                description=f"Quality checked file: {file_name}",
                fields=[{"name": "quality_score", "type": "float"}]
            )
            
            # Create job
            self.client.create_job(
                namespace=self.namespace,
                job_name=job_name,
                description=f"Quality check job for {file_name}",
                inputs=[f"dataset:{self.namespace}:{input_dataset}"],
                outputs=[f"dataset:{self.namespace}:{output_dataset}"]
            )
            
            # Start and complete run
            self.client.start_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                run_args={
                    "file_name": file_name,
                    "quality_results": quality_results,
                    "user_id": user_id
                }
            )
            
            self.client.complete_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                inputs=[{"namespace": self.namespace, "name": input_dataset}],
                outputs=[{"namespace": self.namespace, "name": output_dataset}]
            )
            
            logger.info(f"Quality check lineage tracking completed: {run_id}")
            return run_id
            
        except Exception as e:
            logger.error(f"Quality check lineage tracking failed: {e}")
            return f"failed_{uuid.uuid4()}"
    
    def track_eda_analysis(self, file_name: str, analysis_type: str, user_id: str) -> str:
        """Track EDA analysis operation"""
        try:
            logger.info(f"Starting lineage tracking for EDA analysis: {file_name}")
            
            job_name = f"eda_analysis_{file_name.replace('.', '_')}"
            run_id = str(uuid.uuid4())
            
            # Create input dataset
            input_dataset = f"quality_checked_{file_name.replace('.', '_')}"
            self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=input_dataset,
                description=f"Quality checked file for EDA: {file_name}",
                fields=[{"name": "analysis_type", "type": "string"}]
            )
            
            # Create output dataset
            output_dataset = f"eda_analyzed_{file_name.replace('.', '_')}"
            self.client.create_dataset(
                namespace=self.namespace,
                dataset_name=output_dataset,
                description=f"EDA analyzed file: {file_name}",
                fields=[{"name": "analysis_type", "type": "string"}]
            )
            
            # Create job
            self.client.create_job(
                namespace=self.namespace,
                job_name=job_name,
                description=f"EDA analysis job for {file_name}",
                inputs=[f"dataset:{self.namespace}:{input_dataset}"],
                outputs=[f"dataset:{self.namespace}:{output_dataset}"]
            )
            
            # Start and complete run
            self.client.start_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                run_args={
                    "file_name": file_name,
                    "analysis_type": analysis_type,
                    "user_id": user_id
                }
            )
            
            self.client.complete_run(
                namespace=self.namespace,
                job_name=job_name,
                run_id=run_id,
                inputs=[{"namespace": self.namespace, "name": input_dataset}],
                outputs=[{"namespace": self.namespace, "name": output_dataset}]
            )
            
            logger.info(f"EDA analysis lineage tracking completed: {run_id}")
            return run_id
            
        except Exception as e:
            logger.error(f"EDA analysis lineage tracking failed: {e}")
            return f"failed_{uuid.uuid4()}"
