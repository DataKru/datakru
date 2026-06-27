from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse, FileResponse
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
import os
import json
import time
import shutil

from app.services.pipeline_executor import execute_pipeline_for_user
from app.utils.config_loader import ConfigLoader
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User

# Custom JSON encoder to handle NumPy types
class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return super(NumpyEncoder, self).default(obj)

router = APIRouter()

# Create output directory
os.makedirs("output", exist_ok=True)

@router.get("/preview-processed-data/{file_path:path}")
async def preview_processed_data(file_path: str):
    """
    Preview the first 5 records of processed data after quality checks
    """
    try:
        # Check if file exists
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        
        # Read the file based on its extension
        file_extension = file_path.split(".")[-1].lower()
        
        if file_extension == "csv":
            df = pd.read_csv(file_path)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(file_path)
        elif file_extension == "json":
            df = pd.read_json(file_path)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file format: {file_extension}")
        
        # Get preview data (first 5 records)
        preview_df = df.head(5)
        
        # Convert to dict with proper data type handling
        preview_data = {}
        for col in preview_df.columns:
            # Convert numpy types to native Python types
            col_data = []
            for val in preview_df[col].values:
                if pd.isna(val):
                    col_data.append(None)
                elif isinstance(val, (pd.Timestamp, pd.DatetimeIndex)):
                    col_data.append(str(val))
                elif hasattr(val, 'item'):  # numpy scalar types
                    col_data.append(val.item())
                else:
                    col_data.append(val)
            preview_data[col] = col_data
        
        return JSONResponse(content={
            "preview_data": preview_data,
            "columns": df.columns.tolist(),
            "total_rows": int(len(df)),
            "preview_rows": int(len(preview_df)),
            "data_types": {col: str(dtype) for col, dtype in df.dtypes.items()}
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/export-data")
async def export_data(
    file_path: str = Body(...),
    export_format: str = Body(default="csv"),
    export_name: str = Body(default=None)
):
    """
    Export processed data to the output folder
    
    Args:
        file_path: Path to the file to export
        export_format: Format to export (csv, xlsx, json, parquet)
        export_name: Optional custom name for the exported file
        
    Returns:
        Dictionary with export result and file path
    """
    try:
        # Check if file exists
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        
        # Read the source file
        source_extension = file_path.split(".")[-1].lower()
        
        if source_extension == "csv":
            df = pd.read_csv(file_path)
        elif source_extension in ["xlsx", "xls"]:
            df = pd.read_excel(file_path)
        elif source_extension == "parquet":
            df = pd.read_parquet(file_path)
        elif source_extension == "json":
            df = pd.read_json(file_path)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported source file format: {source_extension}")
        
        # Generate export filename
        if not export_name:
            base_name = os.path.basename(file_path).split('.')[0]
            timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')
            export_name = f"{base_name}_exported_{timestamp}"
        
        # Ensure user-specific output directory exists
        user_output_dir = os.path.join("output", f"user_{current_user.id if 'current_user' in locals() else 'anonymous'}")
        os.makedirs(user_output_dir, exist_ok=True)
        
        # Export based on format
        export_path = os.path.join(user_output_dir, f"{export_name}.{export_format}")
        
        if export_format == "csv":
            df.to_csv(export_path, index=False)
        elif export_format == "xlsx":
            df.to_excel(export_path, index=False)
        elif export_format == "json":
            df.to_json(export_path, orient='records', indent=2)
        elif export_format == "parquet":
            df.to_parquet(export_path, index=False)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported export format: {export_format}")
        
        # Get file stats
        file_size = os.path.getsize(export_path)
        
        return JSONResponse(content={
            "status": "success",
            "message": f"Data exported successfully to {export_path}",
            "export_path": export_path,
            "export_format": export_format,
            "file_size": file_size,
            "rows_exported": int(len(df)),
            "columns_exported": int(len(df.columns))
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/download-export/{filename}")
async def download_export(filename: str, current_user: User = Depends(get_current_user_from_cookie)):
    """
    Download an exported file from the user's output folder
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Only allow access to user's own output files
        file_path = os.path.join("output", f"user_{current_user.id}", filename)
        
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found: {filename}")
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/octet-stream'
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/list-exports")
async def list_exports(current_user: User = Depends(get_current_user_from_cookie)):
    """
    List all exported files in the output folder
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        exports = []
        # Only list user's own output directory
        output_dir = os.path.join("output", f"user_{current_user.id}")
        
        if os.path.exists(output_dir):
            for filename in os.listdir(output_dir):
                file_path = os.path.join(output_dir, filename)
                if os.path.isfile(file_path):
                    stats = os.stat(file_path)
                    exports.append({
                        "filename": filename,
                        "size": stats.st_size,
                        "created_at": stats.st_ctime,
                        "modified_at": stats.st_mtime,
                        "path": file_path
                    })
        
        # Sort by creation time (newest first)
        exports.sort(key=lambda x: x["created_at"], reverse=True)
        
        return JSONResponse(content={"exports": exports})
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/run-pipeline")
async def run_pipeline(
    file_path: str = Body(...),
    pipeline_config: Optional[Dict[str, Any]] = Body(None),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Run the complete data pipeline on a file
    
    Args:
        file_path: Path to the file to process
        pipeline_config: Optional pipeline configuration
        
    Returns:
        Dictionary with pipeline results and paths to output files
    """
    try:
        payload = execute_pipeline_for_user(
            current_user.id,
            file_path,
            pipeline_config=pipeline_config,
        )
        return JSONResponse(content=payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

@router.post("/save-pipeline-config")
async def save_pipeline_config(
    config: Dict[str, Any] = Body(...)
):
    """
    Save a pipeline configuration
    
    Args:
        config: Pipeline configuration to save
        
    Returns:
        Dictionary with save result
    """
    try:
        config_loader = ConfigLoader()
        config_loader.save_config('master', config)
        
        return JSONResponse(content={
            "status": "success",
            "message": "Pipeline configuration saved successfully"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-pipeline-config")
async def get_pipeline_config():
    """
    Get the current pipeline configuration
    
    Returns:
        Dictionary with pipeline configuration
    """
    try:
        config_loader = ConfigLoader()
        config = config_loader.load_config('master')
        
        return JSONResponse(content=config)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/create-default-configs")
async def create_default_configs():
    """
    Create default configuration files
    
    Returns:
        Dictionary with creation result
    """
    try:
        config_loader = ConfigLoader()
        config_loader.create_default_configs()
        
        return JSONResponse(content={
            "status": "success",
            "message": "Default configuration files created successfully"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 