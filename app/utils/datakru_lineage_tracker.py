"""
DataKru Lineage Tracker using OpenLineage
Replaces the problematic Marquez integration with direct OpenLineage tracking
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from .openlineage_client import OpenLineageClient

logger = logging.getLogger(__name__)

class DataKruLineageTracker:
    """High-level lineage tracker for DataKru operations using OpenLineage"""
    
    def __init__(self, storage_path: str = "lineage_data", marquez_url: str = "http://206.189.130.253:5000"):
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
                    "user_id": user_id
                }
            )
            
            return run_id
            
        except Exception as e:
            logger.error(f"Quality check lineage tracking failed: {e}")
            return f"failed_{uuid.uuid4()}"
    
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
                    "user_id": user_id
                }
            )
            
            return run_id
            
        except Exception as e:
            logger.error(f"Transformation lineage tracking failed: {e}")
            return f"failed_{uuid.uuid4()}"
    
    def get_lineage_summary(self) -> Dict:
        """Get lineage summary for the datakru namespace"""
        try:
            return self.client.get_lineage_data(self.namespace)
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
