from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from typing import List, Optional
import pandas as pd
import os
import json
import zipfile
from datetime import datetime
import numpy as np
from app.utils.eda_analysis import (
    EDADataQuality, UnivariateAnalysis, BivariateAnalysis, 
    MultivariateAnalysis, StatisticalTests, FitCurvesAnalysis, 
    TimeSeriesAnalysis, generate_eda_report
)
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.shift.artifacts import resolve_user_data_file_or_recover
from app.utils.user_paths import UserPathError

# Custom JSON encoder to handle pandas and numpy types
class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif pd.isna(obj):
            return None
        elif hasattr(obj, 'dtype'):  # Handle pandas dtypes
            return str(obj)
        elif isinstance(obj, pd.Series):
            return obj.tolist()
        elif isinstance(obj, pd.DataFrame):
            return obj.to_dict('records')
        elif isinstance(obj, pd.Index):
            return obj.tolist()
        elif hasattr(obj, '__dict__'):
            # Handle objects with __dict__ attribute
            return str(obj)
        return super(CustomJSONEncoder, self).default(obj)

def clean_for_json(obj):
    """Recursively clean object for JSON serialization"""
    if isinstance(obj, dict):
        return {key: clean_for_json(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [clean_for_json(item) for item in obj]
    elif isinstance(obj, (np.integer, np.floating)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif pd.isna(obj):
        return None
    elif hasattr(obj, 'dtype'):
        return str(obj)
    elif isinstance(obj, pd.Series):
        return obj.tolist()
    elif isinstance(obj, pd.DataFrame):
        return obj.to_dict('records')
    elif isinstance(obj, pd.Index):
        return obj.tolist()
    elif hasattr(obj, '__dict__'):
        return str(obj)
    else:
        return obj

# Custom JSONResponse that handles pandas types
class CustomJSONResponse(JSONResponse):
    def render(self, content):
        return json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=True,
            indent=None,
            separators=(",", ":"),
            cls=CustomJSONEncoder,
        ).encode("utf-8")

router = APIRouter(tags=["EDA"])

class EDARequest(BaseModel):
    file_path: str
    analysis_types: List[str]
    target_column: Optional[str] = None

class AutoEDARequest(BaseModel):
    file_path: str
    target_column: Optional[str] = None

class UploadAnalyzeRequest(BaseModel):
    file_path: str
    analysis_types: List[str]
    target_column: Optional[str] = None

@router.post("/run-eda")
async def run_eda_analysis(
    request: EDARequest,
    current_user: User = Depends(get_current_user_from_cookie),
    db: Session = Depends(get_db),
):
    """
    Run specific EDA analysis types on a file
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        try:
            resolve_user_data_file_or_recover(db, current_user.id, request.file_path)
        except UserPathError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        
        # Read the file
        file_extension = request.file_path.split(".")[-1].lower()
        if file_extension == "csv":
            df = pd.read_csv(request.file_path, low_memory=False)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(request.file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(request.file_path)
        elif file_extension == "json":
            df = pd.read_json(request.file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Generate HTML report first (this works)
        report_file, report_path = generate_eda_report(df, request.analysis_types)
        
        # Save results to user-specific output directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"eda_results_{timestamp}.json"
        user_output_dir = os.path.join("output", f"user_{current_user.id}")
        os.makedirs(user_output_dir, exist_ok=True)
        results_path = os.path.join(user_output_dir, results_file)
        
        # Ensure output directory exists
        os.makedirs("output", exist_ok=True)
        
        # Create a simple results structure that won't cause serialization issues
        simple_results = {
            "analysis_types": request.analysis_types,
            "file_path": request.file_path,
            "data_shape": list(df.shape),
            "columns": df.columns.tolist(),
            "timestamp": timestamp
        }
        
        # Save simple results as JSON
        with open(results_path, 'w') as f:
            json.dump(simple_results, f, indent=2)
        
        # Track lineage for EDA analysis
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(request.file_path)
            
            # Track EDA operation
            run_id = lineage_tracker.track_data_transformation(
                file_name=file_name,
                transformation_type="eda_analysis",
                user_id=str(current_user.id)
            )
            
            # Add lineage info to response
            response_data = {
                "success": True,
                "message": "Analysis completed successfully!",
                "results": simple_results,
                "download_file": results_file,
                "download_path": results_path,
                "lineage": {
                    "run_id": run_id,
                    "tracked": True,
                    "transformation_type": "eda_analysis"
                }
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for EDA: {lineage_error}")
            response_data = {
                "success": True,
                "message": "Analysis completed successfully!",
                "results": simple_results,
                "download_file": results_file,
                "download_path": results_path,
                "lineage": {
                    "tracked": False,
                    "error": str(lineage_error)
                }
            }
        
        # Add HTML report info if generated
        if report_file and report_path:
            response_data["html_report"] = report_file
            response_data["html_report_path"] = report_path
        
        return CustomJSONResponse(content=response_data)
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in run_eda_analysis: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/run-auto-eda")
async def run_auto_eda_analysis(
    request: AutoEDARequest,
    current_user: User = Depends(get_current_user_from_cookie),
    db: Session = Depends(get_db),
):
    """
    Run comprehensive Auto EDA analysis
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        try:
            resolve_user_data_file_or_recover(db, current_user.id, request.file_path)
        except UserPathError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        
        # Read the file
        file_extension = request.file_path.split(".")[-1].lower()
        if file_extension == "csv":
            df = pd.read_csv(request.file_path, low_memory=False)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(request.file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(request.file_path)
        elif file_extension == "json":
            df = pd.read_json(request.file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Generate HTML report first (this works)
        all_analysis_types = ["basic", "univariate", "bivariate", "multivariate", "statistical", "fit_curves", "time_series"]
        report_file, report_path = generate_eda_report(df, all_analysis_types)
        
        # Save results to user-specific output directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"auto_eda_results_{timestamp}.json"
        user_output_dir = os.path.join("output", f"user_{current_user.id}")
        os.makedirs(user_output_dir, exist_ok=True)
        results_path = os.path.join(user_output_dir, results_file)
        
        # Ensure output directory exists
        os.makedirs("output", exist_ok=True)
        
        # Create a simple results structure that won't cause serialization issues
        simple_results = {
            "analysis_types": all_analysis_types,
            "file_path": request.file_path,
            "data_shape": list(df.shape),
            "columns": df.columns.tolist(),
            "timestamp": timestamp
        }
        
        # Save simple results as JSON
        with open(results_path, 'w') as f:
            json.dump(simple_results, f, indent=2)
        
        # Track lineage for Auto EDA analysis
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(request.file_path)
            
            # Track Auto EDA operation
            run_id = lineage_tracker.track_data_transformation(
                file_name=file_name,
                transformation_type="auto_eda_analysis",
                user_id=str(current_user.id)
            )
            
            # Add lineage info to response
            response_data = {
                "success": True,
                "message": "Auto EDA analysis completed successfully!",
                "results": simple_results,
                "download_file": results_file,
                "download_path": results_path,
                "lineage": {
                    "run_id": run_id,
                    "tracked": True,
                    "transformation_type": "auto_eda_analysis"
                }
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for Auto EDA: {lineage_error}")
            response_data = {
                "success": True,
                "message": "Auto EDA analysis completed successfully!",
                "results": simple_results,
                "download_file": results_file,
                "download_path": results_path,
                "lineage": {
                    "tracked": False,
                    "error": str(lineage_error)
                }
            }
        
        # Add HTML report info if generated
        if report_file and report_path:
            response_data["html_report"] = report_file
            response_data["html_report_path"] = report_path
        
        return CustomJSONResponse(content=response_data)
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in run_auto_eda_analysis: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/upload-and-analyze")
async def upload_and_analyze(
    file: UploadFile = File(...),
    analysis_types: str = Form(...),
    target_column: str = Form(""),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Upload a file and run EDA analysis
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Parse analysis types from JSON string
        import json
        analysis_types_list = json.loads(analysis_types)
        
        # Save uploaded file to user-specific directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
            
        file_path = os.path.join(user_upload_dir, file.filename)
        
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # Read the file
        file_extension = file.filename.split(".")[-1].lower()
        if file_extension == "csv":
            df = pd.read_csv(file_path, low_memory=False)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(file_path)
        elif file_extension == "json":
            df = pd.read_json(file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Generate HTML report
        report_file, report_path = generate_eda_report(df, analysis_types_list)
        
        # Save results to user-specific output directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"eda_results_{timestamp}.json"
        user_output_dir = os.path.join("output", f"user_{current_user.id}")
        os.makedirs(user_output_dir, exist_ok=True)
        results_path = os.path.join(user_output_dir, results_file)
        
        # Create a simple results structure that won't cause serialization issues
        simple_results = {
            "analysis_types": analysis_types_list,
            "file_path": file_path,
            "data_shape": list(df.shape),
            "columns": df.columns.tolist(),
            "timestamp": timestamp
        }
        
        # Save simple results as JSON
        with open(results_path, 'w') as f:
            json.dump(simple_results, f, indent=2)
        
        # Always return success response with HTML report info
        response_data = {
            "success": True,
            "message": "Analysis completed successfully!",
            "results": simple_results,
            "download_file": results_file,
            "download_path": results_path
        }
        
        # Add HTML report info if generated
        if report_file and report_path:
            response_data["html_report"] = report_file
            response_data["html_report_path"] = report_path
        
        return CustomJSONResponse(content=response_data)
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in upload_and_analyze: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-eda-config")
async def get_eda_config(current_user: User = Depends(get_current_user_from_cookie)):
    """
    Get EDA configuration options
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    return CustomJSONResponse(content={
        "analysis_types": [
            {"id": "basic", "name": "Basic EDA (Statistics, Quality Checks)", "description": "Basic exploratory data analysis"},
            {"id": "univariate", "name": "Univariate Analysis", "description": "Analysis of individual variables"},
            {"id": "bivariate", "name": "Bivariate Analysis", "description": "Analysis of relationships between two variables"},
            {"id": "multivariate", "name": "Multivariate Analysis (PCA)", "description": "Principal Component Analysis and multivariate techniques"},
            {"id": "statistical", "name": "Statistical Tests", "description": "Various statistical tests and significance testing"},
            {"id": "fit_curves", "name": "Fit Curves & Distributions", "description": "Curve fitting and distribution analysis"},
            {"id": "time_series", "name": "Time Series Analysis", "description": "Time series specific analysis"}
        ]
    })

@router.get("/download-results/{filename}")
async def download_eda_results(filename: str, current_user: User = Depends(get_current_user_from_cookie)):
    """
    Download EDA results JSON file
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Only allow access to user's own output files
        file_path = os.path.join("output", f"user_{current_user.id}", filename)
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="Results file not found")
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/json'
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/download-html-report/{filename}")
async def download_eda_html_report(filename: str, current_user: User = Depends(get_current_user_from_cookie)):
    """
    Download EDA HTML report
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Only allow access to user's own output files
        file_path = os.path.join("output", f"user_{current_user.id}", filename)
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="HTML report not found")
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='text/html'
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/download-all-results")
async def download_all_eda_results(current_user: User = Depends(get_current_user_from_cookie)):
    """
    Download all EDA results as a ZIP file
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        output_dir = "output"
        if not os.path.exists(output_dir):
            raise HTTPException(status_code=404, detail="No results found")
        
        # Create a temporary ZIP file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"eda_results_{timestamp}.zip"
        zip_path = os.path.join(output_dir, zip_filename)
        
        with zipfile.ZipFile(zip_path, 'w') as zipf:
            for filename in os.listdir(output_dir):
                if filename.endswith(('.json', '.html')):
                    file_path = os.path.join(output_dir, filename)
                    zipf.write(file_path, filename)
        
        return FileResponse(
            path=zip_path,
            filename=zip_filename,
            media_type='application/zip'
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/list-html-reports")
async def list_html_reports(current_user: User = Depends(get_current_user_from_cookie)):
    """
    List all available HTML reports
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        output_dir = "output"
        if not os.path.exists(output_dir):
            return CustomJSONResponse(content={
                "html_reports": [],
                "message": "No output directory found"
            })
        
        html_files = []
        for filename in os.listdir(output_dir):
            if filename.endswith('.html'):
                file_path = os.path.join(output_dir, filename)
                file_size = os.path.getsize(file_path)
                html_files.append({
                    "filename": filename,
                    "size": file_size,
                    "path": file_path,
                    "exists": os.path.exists(file_path)
                })
        
        return CustomJSONResponse(content={
            "html_reports": html_files,
            "total_count": len(html_files),
            "output_dir": output_dir
        })
    
    except Exception as e:
        return CustomJSONResponse(content={
            "error": str(e),
            "html_reports": []
        })

@router.get("/debug-paths")
async def debug_paths(current_user: User = Depends(get_current_user_from_cookie)):
    """
    Debug endpoint to check current working directory and file paths
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    import os
    import glob
    
    try:
        current_dir = os.getcwd()
        output_dir = "output"
        output_path = os.path.join(current_dir, output_dir)
        
        # Check if output directory exists
        output_exists = os.path.exists(output_path)
        
        # List all files in output directory
        output_files = []
        if output_exists:
            for filename in os.listdir(output_dir):
                file_path = os.path.join(output_dir, filename)
                if os.path.isfile(file_path):
                    file_size = os.path.getsize(file_path)
                    output_files.append({
                        "filename": filename,
                        "size": file_size,
                        "path": file_path
                    })
        
        # Find all HTML files in current directory and subdirectories
        html_files = []
        for html_file in glob.glob("**/*.html", recursive=True):
            if os.path.isfile(html_file):
                file_size = os.path.getsize(html_file)
                html_files.append({
                    "filename": html_file,
                    "size": file_size,
                    "path": os.path.abspath(html_file)
                })
        
        return CustomJSONResponse(content={
            "current_directory": current_dir,
            "output_directory": output_path,
            "output_exists": output_exists,
            "output_files": output_files,
            "html_files": html_files,
            "total_html_files": len(html_files)
        })
    
    except Exception as e:
        return CustomJSONResponse(content={
            "error": str(e),
            "current_directory": os.getcwd() if 'os' in locals() else "unknown"
        })