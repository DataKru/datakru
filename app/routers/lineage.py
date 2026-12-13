"""
Data Lineage Router for DataKru
Provides endpoints for tracking and visualizing data lineage using Marquez
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse
from typing import List, Dict, Optional
import pandas as pd
import json
import logging
import os
from datetime import datetime
import uuid
import traceback

from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.utils.observability_urls import marquez_api_url, marquez_ui_url

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Data Lineage"])
MARQUEZ_UI_URL = marquez_ui_url()
MARQUEZ_API_URL = os.getenv("MARQUEZ_API_URL", "https://api.marquez.datakru.com")

# Initialize lineage tracker
lineage_tracker = DataKruLineageTracker()

@router.get("/search")
async def search_lineage(file_name: str, current_user: User = Depends(get_current_user_from_cookie)):
    """Search for lineage data for a specific file"""
    try:
        lineage_data = lineage_tracker.get_data_lineage(file_name)
        return JSONResponse(content=lineage_data)
    except Exception as e:
        logger.error(f"Error searching lineage for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/run/{run_id}")
async def get_run_lineage(run_id: str, current_user: User = Depends(get_current_user_from_cookie)):
    """Recorded lineage for one run: its inputs, job and outputs (owner only)."""
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        data = lineage_tracker.get_run_lineage(run_id, str(current_user.id))
    except Exception as e:
        logger.error(f"Error loading run lineage {run_id}: {e}")
        return JSONResponse(content={"status": "unavailable", "reason": "Lineage records could not be read."})
    if data.get("status") == "not_found":
        return JSONResponse(content=data, status_code=404)
    return JSONResponse(content=data)

@router.get("/recent-activity")
async def get_recent_activity(current_user: User = Depends(get_current_user_from_cookie)):
    """Get recent lineage activity for the current user"""
    try:
        activities = lineage_tracker.get_user_activity(str(current_user.id))
        return JSONResponse(content={"activities": activities})
    except Exception as e:
        logger.error(f"Error getting recent activity: {e}")
        return JSONResponse(content={"activities": []})

@router.post("/track-ingestion")
async def track_data_ingestion(
    file_name: str = Form(...),
    file_size: int = Form(...),
    columns: str = Form(...),  # JSON string
    row_count: int = Form(...),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Track data ingestion operation"""
    try:
        columns_list = json.loads(columns)
        run_id = lineage_tracker.track_data_ingestion(
            file_name=file_name,
            file_path=f"/uploads/{file_name}",
            file_size=file_size,
            columns=columns_list,
            row_count=row_count,
            user_id=str(current_user.id)
        )
        return JSONResponse(content={"run_id": run_id, "status": "tracking_started"})
    except Exception as e:
        logger.error(f"Error tracking ingestion for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.post("/complete-ingestion")
async def complete_data_ingestion(
    file_name: str = Form(...),
    run_id: str = Form(...),
    processed_columns: str = Form(...),  # JSON string
    processed_row_count: int = Form(...),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Complete data ingestion tracking"""
    try:
        processed_columns_list = json.loads(processed_columns)
        lineage_tracker.complete_data_ingestion(
            file_name=file_name,
            user_id=str(current_user.id),
            run_id=run_id,
            processed_columns=processed_columns_list,
            processed_row_count=processed_row_count
        )
        return JSONResponse(content={"status": "tracking_completed"})
    except Exception as e:
        logger.error(f"Error completing ingestion tracking for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.post("/track-quality")
async def track_quality_check(
    file_name: str = Form(...),
    quality_checks: str = Form(...),  # JSON string
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Track data quality check operation"""
    try:
        quality_checks_list = json.loads(quality_checks)
        run_id = lineage_tracker.track_data_quality_check(
            file_name=file_name,
            quality_checks=quality_checks_list,
            user_id=str(current_user.id)
        )
        return JSONResponse(content={"run_id": run_id, "status": "quality_tracking_started"})
    except Exception as e:
        logger.error(f"Error tracking quality check for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.post("/track-transformation")
async def track_transformation(
    file_name: str = Form(...),
    transformation_type: str = Form(...),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Track data transformation operation"""
    try:
        run_id = lineage_tracker.track_data_transformation(
            file_name=file_name,
            transformation_type=transformation_type,
            user_id=str(current_user.id)
        )
        return JSONResponse(content={"run_id": run_id, "status": "transformation_tracking_started"})
    except Exception as e:
        logger.error(f"Error tracking transformation for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/marquez-ui")
async def get_marquez_ui_url():
    """Get Marquez UI URL"""
    return JSONResponse(content={
        "marquez_ui_url": MARQUEZ_UI_URL,
        "marquez_api_url": MARQUEZ_API_URL
    })

@router.get("/health")
async def lineage_health_check():
    """Health check for lineage service"""
    try:
        connected = lineage_tracker.client.ping_marquez()
        return JSONResponse(content={
            "status": "healthy" if connected else "degraded",
            "marquez_connected": connected,
            "marquez_api_url": marquez_api_url(),
            "marquez_ui_url": MARQUEZ_UI_URL,
        })
    except Exception as e:
        return JSONResponse(content={"status": "unhealthy", "marquez_connected": False, "error": str(e)})

@router.get("/test-connection")
async def test_marquez_connection(current_user: User = Depends(get_current_user_from_cookie)):
    """
    Test connection to Marquez API
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        from app.utils.marquez_client import DataKruLineageTracker
        
        # Test lineage tracker initialization
        tracker = DataKruLineageTracker()
        
        # Test basic API call
        response = tracker.client._make_request("GET", "namespaces")
        
        if "error" in response:
            return JSONResponse(content={
                "status": "error",
                "message": "Marquez connection failed",
                "error": response["error"],
                "details": "Please check if Marquez is running on the server"
            })
        else:
            return JSONResponse(content={
                "status": "success",
                "message": "Marquez connection successful",
                "namespaces": response.get("namespaces", []),
                "marquez_url": tracker.client.base_url
            })
            
    except Exception as e:
        return JSONResponse(content={
            "status": "error",
            "message": "Marquez connection test failed",
            "error": str(e),
            "details": "Please check Marquez configuration and network connectivity"
        })

@router.get("/comprehensive-test")
async def comprehensive_lineage_test(current_user: User = Depends(get_current_user_from_cookie)):
    """
    Comprehensive test of lineage tracking functionality
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        from app.utils.marquez_client import DataKruLineageTracker, MarquezClient
        import logging
        
        # Enable debug logging
        logging.basicConfig(level=logging.INFO)
        
        results = {
            "user_id": str(current_user.id),
            "timestamp": datetime.now().isoformat(),
            "tests": {}
        }
        
        # Test 1: Basic Marquez Client
        try:
            print("Testing basic Marquez client...")
            client = MarquezClient(MARQUEZ_API_URL)
            api_test = client.test_api_structure()
            results["tests"]["marquez_client"] = {
                "status": "success",
                "api_structure": api_test
            }
        except Exception as e:
            results["tests"]["marquez_client"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Test 2: Lineage Tracker Initialization
        try:
            print("Testing lineage tracker initialization...")
            tracker = DataKruLineageTracker()
            results["tests"]["lineage_tracker_init"] = {
                "status": "success",
                "namespace": tracker.namespace,
                "marquez_url": tracker.client.base_url
            }
        except Exception as e:
            results["tests"]["lineage_tracker_init"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Test 3: Dataset Creation
        try:
            print("Testing dataset creation...")
            tracker = DataKruLineageTracker()
            test_dataset = f"test_dataset_{uuid.uuid4().hex[:8]}"
            
            result = tracker.client.create_dataset(
                namespace=tracker.namespace,
                dataset_name=test_dataset,
                description="Test dataset for comprehensive testing"
            )
            
            results["tests"]["dataset_creation"] = {
                "status": "success" if "error" not in result else "error",
                "dataset_name": test_dataset,
                "result": result
            }
        except Exception as e:
            results["tests"]["dataset_creation"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Test 4: Job Creation
        try:
            print("Testing job creation...")
            tracker = DataKruLineageTracker()
            test_job = f"test_job_{uuid.uuid4().hex[:8]}"
            
            result = tracker.client.create_job(
                namespace=tracker.namespace,
                job_name=test_job,
                description="Test job for comprehensive testing"
            )
            
            results["tests"]["job_creation"] = {
                "status": "success" if "error" not in result else "error",
                "job_name": test_job,
                "result": result
            }
        except Exception as e:
            results["tests"]["job_creation"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Test 5: Full Lineage Tracking
        try:
            print("Testing full lineage tracking...")
            tracker = DataKruLineageTracker()
            
            run_id = tracker.track_data_ingestion(
                file_name="test_file.csv",
                file_path="/tmp/test_file.csv",
                file_size=1024,
                columns=["col1", "col2"],
                row_count=100,
                user_id=str(current_user.id)
            )
            
            results["tests"]["full_lineage_tracking"] = {
                "status": "success",
                "run_id": run_id,
                "message": "Lineage tracking completed successfully"
            }
        except Exception as e:
            results["tests"]["full_lineage_tracking"] = {
                "status": "error",
                "error": str(e)
            }
        
        return JSONResponse(content=results)
        
    except Exception as e:
        return JSONResponse(content={
            "status": "error",
            "message": "Comprehensive test failed",
            "error": str(e),
            "traceback": traceback.format_exc()
        })

@router.get("/summary")
async def get_lineage_summary(current_user: User = Depends(get_current_user_from_cookie)):
    """Get lineage summary for the datakru namespace"""
    try:
        summary = lineage_tracker.get_lineage_summary()
        return JSONResponse(content=summary)
    except Exception as e:
        logger.error(f"Error getting lineage summary: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/visualize")
async def visualize_lineage(current_user: User = Depends(get_current_user_from_cookie)):
    """Get lineage visualization data"""
    try:
        summary = lineage_tracker.get_lineage_summary()
        if summary["status"] != "success":
            return JSONResponse(content={"error": "Failed to get lineage data"}, status_code=500)
        
        # Create graph structure for D3.js visualization
        nodes = []
        links = []
        node_id_map = {}
        
        # Add dataset nodes
        for dataset in summary.get("datasets", []):
            node_id = f"dataset_{dataset['name']}"
            node_id_map[dataset['name']] = node_id
            nodes.append({
                "id": node_id,
                "name": dataset['name'],
                "type": "dataset",
                "namespace": summary["namespace"],
                "description": dataset.get('description', ''),
                "fields": dataset.get('fields', [])
            })
        
        # Add job nodes
        for job in summary.get("jobs", []):
            node_id = f"job_{job['name']}"
            node_id_map[job['name']] = node_id
            nodes.append({
                "id": node_id,
                "name": job['name'],
                "type": "job",
                "namespace": summary["namespace"],
                "description": job.get('description', ''),
                "inputs": job.get('inputs', []),
                "outputs": job.get('outputs', [])
            })
        
        # Add run nodes
        for run in summary.get("runs", []):
            node_id = f"run_{run['id']}"
            nodes.append({
                "id": node_id,
                "name": f"Run {run['id'][:8]}",
                "type": "run",
                "namespace": summary["namespace"],
                "state": run.get('state', 'unknown'),
                "start_time": run.get('start_time', ''),
                "end_time": run.get('end_time', ''),
                "job_name": run.get('job_name', 'Unknown')
            })
        
        # Create links between nodes
        for job in summary.get("jobs", []):
            job_node_id = f"job_{job['name']}"
            
            # Link job to input datasets
            for input_ref in job.get('inputs', []):
                if ':' in input_ref:
                    dataset_name = input_ref.split(':')[-1]
                    if dataset_name in node_id_map:
                        dataset_node_id = node_id_map[dataset_name]
                        links.append({
                            "source": dataset_node_id,
                            "target": job_node_id,
                            "type": "input"
                        })
            
            # Link job to output datasets
            for output_ref in job.get('outputs', []):
                if ':' in output_ref:
                    dataset_name = output_ref.split(':')[-1]
                    if dataset_name in node_id_map:
                        dataset_node_id = node_id_map[dataset_name]
                        links.append({
                            "source": job_node_id,
                            "target": dataset_node_id,
                            "type": "output"
                        })
        
        # Create graph structure
        graph_data = {
            "nodes": nodes,
            "links": links
        }
        
        return JSONResponse(content={
            "status": "success",
            "graph": graph_data,
            "namespace": summary["namespace"],
            "datasets_count": summary["datasets_count"],
            "jobs_count": summary["jobs_count"],
            "runs_count": summary["runs_count"]
        })
        
    except Exception as e:
        logger.error(f"Error visualizing lineage: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/export")
async def export_lineage_events(current_user: User = Depends(get_current_user_from_cookie)):
    """Export lineage data as OpenLineage events"""
    try:
        events = lineage_tracker.export_lineage_events()
        return JSONResponse(content={"events": events, "count": len(events)})
    except Exception as e:
        logger.error(f"Error exporting lineage events: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.post("/sync-to-marquez")
async def sync_to_marquez(current_user: User = Depends(get_current_user_from_cookie)):
    """Sync existing lineage data to Marquez"""
    try:
        result = lineage_tracker.client.sync_existing_data_to_marquez()
        return JSONResponse(content=result)
    except Exception as e:
        logger.error(f"Error syncing to Marquez: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/debug-data")
async def debug_lineage_data(current_user: User = Depends(get_current_user_from_cookie)):
    """Debug endpoint to see what data is actually being returned"""
    try:
        summary = lineage_tracker.get_lineage_summary()
        
        # Add debug information
        debug_info = {
            "summary_status": summary.get("status"),
            "datasets_count": summary.get("datasets_count", 0),
            "jobs_count": summary.get("jobs_count", 0),
            "runs_count": summary.get("runs_count", 0),
            "sample_dataset": summary.get("datasets", [])[:1] if summary.get("datasets") else [],
            "sample_job": summary.get("jobs", [])[:1] if summary.get("jobs") else [],
            "sample_run": summary.get("runs", [])[:1] if summary.get("runs") else [],
            "full_data": summary
        }
        
        return JSONResponse(content=debug_info)
    except Exception as e:
        logger.error(f"Error debugging lineage data: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)
