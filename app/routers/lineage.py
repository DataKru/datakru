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
from datetime import datetime

from app.routers.auth import get_current_user_from_cookie
from app.utils.marquez_client import DataKruLineageTracker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/lineage", tags=["Data Lineage"])

# Initialize lineage tracker
lineage_tracker = DataKruLineageTracker()

@router.get("/", response_class=HTMLResponse)
async def lineage_homepage(current_user: dict = Depends(get_current_user_from_cookie)):
    """Data Lineage homepage"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Data Lineage - DataKru</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
        <style>
            .lineage-card {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 20px;
                margin-bottom: 20px;
                background: white;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .lineage-node {
                display: inline-block;
                padding: 8px 16px;
                margin: 5px;
                border-radius: 20px;
                font-size: 12px;
                font-weight: 500;
            }
            .node-input { background-color: #e3f2fd; color: #1976d2; }
            .node-process { background-color: #f3e5f5; color: #7b1fa2; }
            .node-output { background-color: #e8f5e8; color: #388e3c; }
            .lineage-flow {
                border-left: 2px solid #e0e0e0;
                margin-left: 20px;
                padding-left: 20px;
            }
        </style>
    </head>
    <body>
        <div class="container mt-5">
            <div class="row">
                <div class="col-12">
                    <h1><i class="fas fa-project-diagram"></i> Data Lineage</h1>
                    <p class="text-muted">Track and visualize data flow across your DataKru workflows</p>
                </div>
            </div>
            
            <div class="row">
                <div class="col-md-6">
                    <div class="lineage-card">
                        <h4><i class="fas fa-search"></i> Search Lineage</h4>
                        <div class="mb-3">
                            <label for="fileName" class="form-label">File Name</label>
                            <input type="text" class="form-control" id="fileName" placeholder="Enter file name to search">
                        </div>
                        <button class="btn btn-primary" onclick="searchLineage()">
                            <i class="fas fa-search"></i> Search
                        </button>
                    </div>
                </div>
                
                <div class="col-md-6">
                    <div class="lineage-card">
                        <h4><i class="fas fa-chart-line"></i> Recent Activity</h4>
                        <div id="recentActivity">
                            <p class="text-muted">No recent activity</p>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="row">
                <div class="col-12">
                    <div class="lineage-card">
                        <h4><i class="fas fa-sitemap"></i> Lineage Graph</h4>
                        <div id="lineageGraph">
                            <p class="text-muted">Search for a file to view its lineage</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
        <script>
            async function searchLineage() {
                const fileName = document.getElementById('fileName').value;
                if (!fileName) {
                    alert('Please enter a file name');
                    return;
                }
                
                try {
                    const response = await fetch(`/api/lineage/search?file_name=${encodeURIComponent(fileName)}`);
                    const data = await response.json();
                    
                    if (data.error) {
                        alert('Error: ' + data.error);
                        return;
                    }
                    
                    displayLineage(data);
                } catch (error) {
                    console.error('Error:', error);
                    alert('Error searching lineage');
                }
            }
            
            function displayLineage(lineageData) {
                const graphDiv = document.getElementById('lineageGraph');
                
                if (!lineageData.graph || lineageData.graph.nodes.length === 0) {
                    graphDiv.innerHTML = '<p class="text-muted">No lineage data found for this file</p>';
                    return;
                }
                
                let html = '<div class="lineage-flow">';
                
                // Display nodes in order
                lineageData.graph.nodes.forEach(node => {
                    const nodeClass = node.type === 'input' ? 'node-input' : 
                                    node.type === 'process' ? 'node-process' : 'node-output';
                    
                    html += `<div class="lineage-node ${nodeClass}">${node.name}</div>`;
                    html += '<div class="text-muted mb-2"><i class="fas fa-arrow-down"></i></div>';
                });
                
                html += '</div>';
                graphDiv.innerHTML = html;
            }
            
            // Load recent activity on page load
            window.onload = async function() {
                try {
                    const response = await fetch('/api/lineage/recent-activity');
                    const data = await response.json();
                    
                    const activityDiv = document.getElementById('recentActivity');
                    if (data.activities && data.activities.length > 0) {
                        let html = '';
                        data.activities.forEach(activity => {
                            html += `<div class="mb-2">
                                <strong>${activity.job_name}</strong><br>
                                <small class="text-muted">${activity.timestamp}</small>
                            </div>`;
                        });
                        activityDiv.innerHTML = html;
                    }
                } catch (error) {
                    console.error('Error loading recent activity:', error);
                }
            };
        </script>
    </body>
    </html>
    """

@router.get("/search")
async def search_lineage(file_name: str, current_user: dict = Depends(get_current_user_from_cookie)):
    """Search for lineage data for a specific file"""
    try:
        lineage_data = lineage_tracker.get_data_lineage(file_name)
        return JSONResponse(content=lineage_data)
    except Exception as e:
        logger.error(f"Error searching lineage for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/recent-activity")
async def get_recent_activity(current_user: dict = Depends(get_current_user_from_cookie)):
    """Get recent lineage activity for the current user"""
    try:
        activities = lineage_tracker.get_user_activity(current_user.get("id", "unknown"))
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
    current_user: dict = Depends(get_current_user_from_cookie)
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
            user_id=current_user.get("id", "unknown")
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
    current_user: dict = Depends(get_current_user_from_cookie)
):
    """Complete data ingestion tracking"""
    try:
        processed_columns_list = json.loads(processed_columns)
        lineage_tracker.complete_data_ingestion(
            file_name=file_name,
            user_id=current_user.get("id", "unknown"),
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
    current_user: dict = Depends(get_current_user_from_cookie)
):
    """Track data quality check operation"""
    try:
        quality_checks_list = json.loads(quality_checks)
        run_id = lineage_tracker.track_data_quality_check(
            file_name=file_name,
            quality_checks=quality_checks_list,
            user_id=current_user.get("id", "unknown")
        )
        return JSONResponse(content={"run_id": run_id, "status": "quality_tracking_started"})
    except Exception as e:
        logger.error(f"Error tracking quality check for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.post("/track-transformation")
async def track_transformation(
    file_name: str = Form(...),
    transformation_type: str = Form(...),
    current_user: dict = Depends(get_current_user_from_cookie)
):
    """Track data transformation operation"""
    try:
        run_id = lineage_tracker.track_data_transformation(
            file_name=file_name,
            transformation_type=transformation_type,
            user_id=current_user.get("id", "unknown")
        )
        return JSONResponse(content={"run_id": run_id, "status": "transformation_tracking_started"})
    except Exception as e:
        logger.error(f"Error tracking transformation for {file_name}: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)

@router.get("/marquez-ui")
async def get_marquez_ui_url():
    """Get Marquez UI URL"""
    return JSONResponse(content={
        "marquez_ui_url": "http://206.189.130.253:3000",
        "marquez_api_url": "http://206.189.130.253:5000"
    })

@router.get("/health")
async def lineage_health_check():
    """Health check for lineage service"""
    try:
        # Try to connect to Marquez
        test_response = lineage_tracker.client._make_request("GET", "namespaces/datakru")
        return JSONResponse(content={"status": "healthy", "marquez_connected": True})
    except Exception as e:
        return JSONResponse(content={"status": "unhealthy", "marquez_connected": False, "error": str(e)}) 