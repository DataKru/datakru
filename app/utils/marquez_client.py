"""
Marquez OpenLineage Client for DataKru
Provides integration with Marquez for data lineage tracking
"""

import requests
import json
import uuid
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

class MarquezClient:
    """Client for interacting with Marquez OpenLineage API"""
    
    def __init__(self, base_url: str = "http://localhost:5000"):
        self.base_url = base_url.rstrip('/')
        self.api_url = f"{self.base_url}/api/v1"
        
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Dict:
        """Make HTTP request to Marquez API"""
        url = f"{self.api_url}/{endpoint}"
        headers = {"Content-Type": "application/json"}
        
        try:
            if method.upper() == "GET":
                response = requests.get(url, headers=headers)
            elif method.upper() == "POST":
                response = requests.post(url, headers=headers, json=data)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
                
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Marquez API request failed: {e}")
            return {"error": str(e)}
    
    def create_namespace(self, namespace: str, owner: str, description: str = "") -> Dict:
        """Create a namespace in Marquez"""
        data = {
            "name": namespace,
            "ownerName": owner,
            "description": description
        }
        return self._make_request("POST", f"namespaces/{namespace}", data)
    
    def create_dataset(self, namespace: str, dataset_name: str, dataset_type: str = "DB_TABLE", 
                      physical_name: str = "", source_name: str = "", 
                      description: str = "", fields: List[Dict] = None) -> Dict:
        """Create a dataset in Marquez"""
        data = {
            "name": dataset_name,
            "type": dataset_type,
            "physicalName": physical_name or dataset_name,
            "sourceName": source_name,
            "description": description,
            "fields": fields or []
        }
        return self._make_request("POST", f"namespaces/{namespace}/datasets/{dataset_name}", data)
    
    def create_job(self, namespace: str, job_name: str, job_type: str = "BATCH",
                   location: str = "", description: str = "", 
                   inputs: List[str] = None, outputs: List[str] = None) -> Dict:
        """Create a job in Marquez"""
        data = {
            "name": job_name,
            "type": job_type,
            "location": location,
            "description": description,
            "inputs": inputs or [],
            "outputs": outputs or []
        }
        return self._make_request("POST", f"namespaces/{namespace}/jobs/{job_name}", data)
    
    def start_run(self, namespace: str, job_name: str, run_id: str = None,
                  run_args: Dict = None, nominal_start_time: str = None,
                  nominal_end_time: str = None) -> Dict:
        """Start a job run in Marquez"""
        if not run_id:
            run_id = str(uuid.uuid4())
            
        data = {
            "id": run_id,
            "runArgs": run_args or {},
            "nominalStartTime": nominal_start_time or datetime.now(timezone.utc).isoformat(),
            "nominalEndTime": nominal_end_time
        }
        return self._make_request("POST", f"namespaces/{namespace}/jobs/{job_name}/runs/{run_id}/start", data)
    
    def complete_run(self, namespace: str, job_name: str, run_id: str,
                     outputs: List[Dict] = None, inputs: List[Dict] = None) -> Dict:
        """Complete a job run in Marquez"""
        data = {
            "outputs": outputs or [],
            "inputs": inputs or []
        }
        return self._make_request("POST", f"namespaces/{namespace}/jobs/{job_name}/runs/{run_id}/complete", data)
    
    def fail_run(self, namespace: str, job_name: str, run_id: str, 
                 error_message: str = "") -> Dict:
        """Mark a job run as failed in Marquez"""
        data = {
            "message": error_message
        }
        return self._make_request("POST", f"namespaces/{namespace}/jobs/{job_name}/runs/{run_id}/fail", data)
    
    def get_lineage(self, namespace: str, dataset_name: str, depth: int = 20) -> Dict:
        """Get lineage information for a dataset"""
        return self._make_request("GET", f"lineage?nodeId=dataset:{namespace}:{dataset_name}&depth={depth}")
    
    def get_job_runs(self, namespace: str, job_name: str, limit: int = 100) -> Dict:
        """Get job runs for a specific job"""
        return self._make_request("GET", f"namespaces/{namespace}/jobs/{job_name}/runs?limit={limit}")
    
    def get_dataset_versions(self, namespace: str, dataset_name: str, limit: int = 100) -> Dict:
        """Get dataset versions"""
        return self._make_request("GET", f"namespaces/{namespace}/datasets/{dataset_name}/versions?limit={limit}")

    def test_api_structure(self) -> Dict:
        """Test Marquez API structure and endpoints"""
        results = {}
        
        # Test namespaces endpoint
        try:
            namespaces = self._make_request("GET", "namespaces")
            results["namespaces"] = namespaces
        except Exception as e:
            results["namespaces_error"] = str(e)
        
        # Test if we can create a test namespace
        try:
            test_namespace = "test_namespace_" + str(uuid.uuid4())[:8]
            test_result = self._make_request("POST", f"namespaces/{test_namespace}", {
                "name": test_namespace,
                "ownerName": "test_user",
                "description": "Test namespace for API validation"
            })
            results["test_namespace_creation"] = test_result
            
            # Clean up test namespace
            if "error" not in test_result:
                self._make_request("DELETE", f"namespaces/{test_namespace}")
                results["test_namespace_cleanup"] = "success"
        except Exception as e:
            results["test_namespace_error"] = str(e)
        
        return results

class DataKruLineageTracker:
    """High-level lineage tracker for DataKru operations"""
    
    def __init__(self, marquez_url: Optional[str] = None):
        if not marquez_url:
            from app.utils.observability_urls import marquez_api_url
            marquez_url = marquez_api_url()
        self.client = MarquezClient(marquez_url)
        self.namespace = "datakru"
        self._test_connection()
    
    def _test_connection(self):
        """Test connection to Marquez API"""
        try:
            # Test basic connectivity
            response = self.client._make_request("GET", "namespaces")
            if "error" in response:
                logger.error(f"Marquez connection failed: {response['error']}")
                logger.error("Please ensure Marquez is running on the server")
            else:
                logger.info("Marquez connection successful")
        except Exception as e:
            logger.error(f"Marquez connection test failed: {e}")
            logger.error("Lineage tracking will be disabled")
    
    def _ensure_namespace(self):
        """Ensure the DataKru namespace exists - Marquez creates namespaces automatically"""
        # Marquez creates namespaces automatically when first used
        # No need to manually create them
        pass
    
    def track_data_ingestion(self, file_name: str, file_path: str, file_size: int,
                            columns: List[str], row_count: int, user_id: str) -> str:
        """Track data ingestion operation"""
        try:
            logger.info(f"Starting lineage tracking for ingestion: {file_name}")
            
            job_name = f"data_ingestion_{file_name.replace('.', '_')}"
            run_id = str(uuid.uuid4())
            
            # Create input dataset (source file)
            input_dataset = f"raw_files_{file_name.replace('.', '_')}"
            try:
                logger.info(f"Creating input dataset: {input_dataset}")
                result = self.client.create_dataset(
                    namespace=self.namespace,
                    dataset_name=input_dataset,
                    description=f"Raw uploaded file: {file_name}",
                    fields=[{"name": col, "type": "string"} for col in columns]
                )
                if "error" in result:
                    logger.warning(f"Input dataset creation warning: {result['error']}")
                else:
                    logger.info(f"Input dataset created: {input_dataset}")
            except Exception as e:
                logger.warning(f"Input dataset creation failed (may already exist): {e}")
            
            # Create output dataset (processed file)
            output_dataset = f"processed_{file_name.replace('.', '_')}"
            try:
                logger.info(f"Creating output dataset: {output_dataset}")
                result = self.client.create_dataset(
                    namespace=self.namespace,
                    dataset_name=output_dataset,
                    description=f"Processed file: {file_name}",
                    fields=[{"name": col, "type": "string"} for col in columns]
                )
                if "error" in result:
                    logger.warning(f"Output dataset creation warning: {result['error']}")
                else:
                    logger.info(f"Output dataset created: {output_dataset}")
            except Exception as e:
                logger.warning(f"Output dataset creation failed (may already exist): {e}")
            
            # Create and start job
            try:
                logger.info(f"Creating job: {job_name}")
                result = self.client.create_job(
                    namespace=self.namespace,
                    job_name=job_name,
                    description=f"Data ingestion job for {file_name}",
                    inputs=[f"dataset:{self.namespace}:{input_dataset}"],
                    outputs=[f"dataset:{self.namespace}:{output_dataset}"]
                )
                if "error" in result:
                    logger.warning(f"Job creation warning: {result['error']}")
                else:
                    logger.info(f"Job created: {job_name}")
            except Exception as e:
                logger.warning(f"Job creation failed (may already exist): {e}")
            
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
            
            if "error" in result:
                logger.error(f"Run start failed: {result['error']}")
            else:
                logger.info(f"Run started successfully: {run_id}")
            
            return run_id
            
        except Exception as e:
            logger.error(f"Lineage tracking failed for ingestion {file_name}: {e}")
            # Return a dummy run ID so the process can continue
            return f"failed_{uuid.uuid4()}"
    
    def complete_data_ingestion(self, file_name: str, user_id: str, run_id: str,
                               processed_columns: List[str], processed_row_count: int):
        """Complete data ingestion tracking"""
        job_name = f"data_ingestion_{file_name.replace('.', '_')}"
        output_dataset = f"processed_{file_name.replace('.', '_')}"
        
        outputs = [{
            "name": output_dataset,
            "namespace": self.namespace,
            "type": "DB_TABLE",
            "fields": [{"name": col, "type": "string"} for col in processed_columns]
        }]
        
        self.client.complete_run(
            namespace=self.namespace,
            job_name=job_name,
            run_id=run_id,
            outputs=outputs
        )
    
    def track_data_quality_check(self, file_name: str, quality_checks: List[str],
                                user_id: str, run_id: str = None) -> str:
        """Track data quality check operation"""
        job_name = f"quality_check_{file_name.replace('.', '_')}"
        if not run_id:
            run_id = str(uuid.uuid4())
        
        # Create quality results dataset
        quality_dataset = f"quality_results_{file_name.replace('.', '_')}"
        self.client.create_dataset(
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
        self.client.create_job(
            namespace=self.namespace,
            job_name=job_name,
            description=f"Data quality check for {file_name}",
            inputs=[f"dataset:{self.namespace}:processed_{file_name.replace('.', '_')}"],
            outputs=[f"dataset:{self.namespace}:{quality_dataset}"]
        )
        
        # Start run
        self.client.start_run(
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
    
    def track_data_transformation(self, file_name: str, transformation_type: str,
                                 user_id: str, run_id: str = None) -> str:
        """Track data transformation operation"""
        job_name = f"transformation_{transformation_type}_{file_name.replace('.', '_')}"
        if not run_id:
            run_id = str(uuid.uuid4())
        
        # Create transformation results dataset
        transformed_dataset = f"transformed_{transformation_type}_{file_name.replace('.', '_')}"
        self.client.create_dataset(
            namespace=self.namespace,
            dataset_name=transformed_dataset,
            description=f"Transformed data for {file_name} using {transformation_type}",
            fields=[{"name": "transformed_column", "type": "string"}]
        )
        
        # Create job
        self.client.create_job(
            namespace=self.namespace,
            job_name=job_name,
            description=f"Data transformation ({transformation_type}) for {file_name}",
            inputs=[f"dataset:{self.namespace}:processed_{file_name.replace('.', '_')}"],
            outputs=[f"dataset:{self.namespace}:{transformed_dataset}"]
        )
        
        # Start run
        self.client.start_run(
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
    
    def get_data_lineage(self, file_name: str) -> Dict:
        """Get complete lineage for a file"""
        processed_dataset = f"processed_{file_name.replace('.', '_')}"
        return self.client.get_lineage(self.namespace, processed_dataset)
    
    def get_user_activity(self, user_id: str) -> List[Dict]:
        """Get all lineage activities for a user"""
        try:
            # Get all jobs in the namespace
            response = self.client._make_request("GET", f"namespaces/{self.namespace}/jobs")
            if "error" in response:
                logger.error(f"Failed to get jobs: {response['error']}")
                return []
            
            activities = []
            jobs = response.get("jobs", [])
            
            for job in jobs:
                job_name = job.get("name", "")
                if job_name:
                    # Get recent runs for this job
                    runs_response = self.client.get_job_runs(self.namespace, job_name, limit=10)
                    if "error" not in runs_response:
                        runs = runs_response.get("runs", [])
                        for run in runs:
                            activities.append({
                                "job_name": job_name,
                                "run_id": run.get("id", ""),
                                "status": run.get("state", "UNKNOWN"),
                                "timestamp": run.get("createdAt", ""),
                                "start_time": run.get("startedAt", ""),
                                "end_time": run.get("endedAt", "")
                            })
            
            # Sort by timestamp (most recent first)
            activities.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
            return activities[:20]  # Return last 20 activities
            
        except Exception as e:
            logger.error(f"Error getting user activity: {e}")
            return [] 