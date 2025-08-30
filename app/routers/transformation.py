from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse
from typing import List, Dict, Any
import pandas as pd
import os
import json

from app.utils.data_transformation import DataTransformation
from app.utils.config_loader import ConfigLoader
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User

router = APIRouter()

@router.post("/run-transformation")
async def run_transformation(
    file_path: str = Body(...),
    checks: List[Dict[str, Any]] = Body(None),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Run data transformation on a file
    
    Args:
        file_path: Path to the file to transform
        checks: List of transformation configurations
        
    Returns:
        Dictionary with transformation results and path to the transformed file
    """
    try:
        # Check if file exists
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        
        # Load data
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
        
        # Initialize data transformer
        data_transformer = DataTransformation(df)
        
        # If no checks provided, load from config
        if not checks:
            config_loader = ConfigLoader()
            config = config_loader.load_config('transform')
            checks = config.get('datatransformation', {}).get('checks', [])
        
        # Run checks
        results = {}
        for check in checks:
            check_name = check.get('check_name')
            if not check_name:
                continue
                
            if check_name == 'sum_column':
                columns = check.get('columns', [])
                check_result = data_transformer.sum_column(columns)
                results[check_name] = check_result
            
            elif check_name == 'column_min':
                columns = check.get('columns', [])
                check_result = data_transformer.column_min(columns)
                results[check_name] = check_result
            
            elif check_name == 'column_max':
                columns = check.get('columns', [])
                check_result = data_transformer.column_max(columns)
                results[check_name] = check_result
            
            elif check_name == 'column_stddev':
                columns = check.get('columns', [])
                check_result = data_transformer.column_stddev(columns)
                results[check_name] = check_result
            
            elif check_name == 'column_average':
                columns = check.get('columns', [])
                check_result = data_transformer.column_average(columns)
                results[check_name] = check_result
            
            elif check_name == 'expression_column':
                expression = check.get('expression', '')
                new_column = check.get('new_column', f'expression_result_{pd.Timestamp.now().strftime("%Y%m%d%H%M%S")}')
                if expression:
                    check_result = data_transformer.expression_column(expression, new_column)
                    results[check_name] = check_result
        
        # Get transformed DataFrame
        transformed_df = data_transformer.get_transformed_dataframe()
        
        # Save transformed data to user-specific directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        output_file = os.path.join(user_upload_dir, f"transformed_{os.path.basename(file_path)}")
        if file_extension == "csv":
            transformed_df.to_csv(output_file, index=False)
        elif file_extension in ["xlsx", "xls"]:
            transformed_df.to_excel(output_file, index=False)
        elif file_extension == "parquet":
            transformed_df.to_parquet(output_file, index=False)
        elif file_extension == "json":
            transformed_df.to_json(output_file, orient='records')
        
        # Save results to user-specific directory
        user_reports_dir = os.path.join("static", "reports", f"user_{current_user.id}")
        os.makedirs(user_reports_dir, exist_ok=True)
        results_file = os.path.join(user_reports_dir, f"transformation_results_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.json")
        
        # Track lineage for transformation
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(file_path)
            
            # Track transformation operation
            run_id = lineage_tracker.track_data_transformation(
                file_name=file_name,
                transformation_type="transformation",
                user_id=str(current_user.id)
            )
            
            # Add lineage info to results
            results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "transformation_type": "transformation"
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for transformation: {lineage_error}")
            results["lineage"] = {
                "tracked": False,
                "error": str(lineage_error)
            }
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        return JSONResponse(content={
            "results": results,
            "results_file": results_file,
            "transformed_file": output_file
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save-transformation-config")
async def save_transformation_config(
    config: Dict[str, Any] = Body(...)
):
    """
    Save a data transformation configuration
    
    Args:
        config: Transformation configuration to save
        
    Returns:
        Dictionary with save result
    """
    try:
        config_loader = ConfigLoader()
        config_loader.save_config('transform', config)
        
        return JSONResponse(content={
            "status": "success",
            "message": "Transformation configuration saved successfully"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-transformation-config")
async def get_transformation_config():
    """
    Get the current data transformation configuration
    
    Returns:
        Dictionary with transformation configuration
    """
    try:
        config_loader = ConfigLoader()
        config = config_loader.load_config('transform')
        
        return JSONResponse(content=config)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 