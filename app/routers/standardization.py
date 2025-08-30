from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse
from typing import List, Dict, Any
import pandas as pd
import os
import json

from app.utils.data_standardization import DataStandardizationChecker
from app.utils.config_loader import ConfigLoader
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User

router = APIRouter()

@router.post("/run-standardization")
async def run_standardization(
    file_path: str = Body(...),
    checks: List[Dict[str, Any]] = Body(None),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Run data standardization on a file
    
    Args:
        file_path: Path to the file to standardize
        checks: List of standardization configurations
        
    Returns:
        Dictionary with standardization results and path to the standardized file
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
        
        # Initialize standardization checker
        standardization_checker = DataStandardizationChecker(df)
        
        # If no checks provided, load from config
        if not checks:
            config_loader = ConfigLoader()
            config = config_loader.load_config('standardization')
            checks = config.get('datastandardization', {}).get('checks', [])
        
        # Run checks
        results = {}
        for check in checks:
            check_name = check.get('check_name')
            if not check_name:
                continue
                
            if check_name == 'date_conversion':
                columns = check.get('columns', [])
                new_format = check.get('format', '%Y-%m-%d')
                check_result = standardization_checker.convert_date_formats(columns, new_format)
                results[check_name] = check_result
            
            elif check_name == 'case_conversion':
                columns = check.get('columns', [])
                case_type = check.get('case_type', 'upper')
                check_result = standardization_checker.convert_case(columns, case_type)
                results[check_name] = check_result
            
            elif check_name == 'remove_special_chars':
                columns = check.get('columns', [])
                check_result = standardization_checker.remove_special_characters(columns)
                results[check_name] = check_result
            
            elif check_name == 'trim_whitespace':
                columns = check.get('columns', [])
                check_result = standardization_checker.trim_whitespace(columns)
                results[check_name] = check_result
        
        # Get standardized DataFrame
        standardized_df = standardization_checker.get_standardized_dataframe()
        
        # Save standardized data to user-specific directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        output_file = os.path.join(user_upload_dir, f"standardized_{os.path.basename(file_path)}")
        if file_extension == "csv":
            standardized_df.to_csv(output_file, index=False)
        elif file_extension in ["xlsx", "xls"]:
            standardized_df.to_excel(output_file, index=False)
        elif file_extension == "parquet":
            standardized_df.to_parquet(output_file, index=False)
        elif file_extension == "json":
            standardized_df.to_json(output_file, orient='records')
        
        # Save results to user-specific directory
        user_reports_dir = os.path.join("static", "reports", f"user_{current_user.id}")
        os.makedirs(user_reports_dir, exist_ok=True)
        results_file = os.path.join(user_reports_dir, f"standardization_results_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.json")
        
        # Track lineage for standardization
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(file_path)
            
            # Track standardization operation
            run_id = lineage_tracker.track_data_transformation(
                file_name=file_name,
                transformation_type="standardization",
                user_id=str(current_user.id)
            )
            
            # Add lineage info to results
            results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "transformation_type": "standardization"
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for standardization: {lineage_error}")
            results["lineage"] = {
                "tracked": False,
                "error": str(lineage_error)
            }
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        return JSONResponse(content={
            "results": results,
            "results_file": results_file,
            "standardized_file": output_file
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save-standardization-config")
async def save_standardization_config(
    config: Dict[str, Any] = Body(...)
):
    """
    Save a data standardization configuration
    
    Args:
        config: Standardization configuration to save
        
    Returns:
        Dictionary with save result
    """
    try:
        config_loader = ConfigLoader()
        config_loader.save_config('standardization', config)
        
        return JSONResponse(content={
            "status": "success",
            "message": "Standardization configuration saved successfully"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-standardization-config")
async def get_standardization_config():
    """
    Get the current data standardization configuration
    
    Returns:
        Dictionary with standardization configuration
    """
    try:
        config_loader = ConfigLoader()
        config = config_loader.load_config('standardization')
        
        return JSONResponse(content=config)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 