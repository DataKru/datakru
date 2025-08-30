from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse
from typing import List, Dict, Any
import pandas as pd
import numpy as np
import os
import json

from app.utils.data_quality import DataQualityChecker
from app.utils.config_loader import ConfigLoader
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.utils.datakru_lineage_tracker import DataKruLineageTracker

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

@router.post("/run-quality-checks")
async def run_quality_checks(
    file_path: str = Body(...),
    checks: List[Dict[str, Any]] = Body(None),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Run data quality checks on a file
    
    Args:
        file_path: Path to the file to check
        checks: List of quality check configurations
        
    Returns:
        Dictionary with quality check results
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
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
        
        # Initialize quality checker
        quality_checker = DataQualityChecker(df)
        
        # If no checks provided, load from config
        if not checks:
            config_loader = ConfigLoader()
            config = config_loader.load_config('dataquality')
            checks = config.get('dataquality', {}).get('checks', [])
        
        # Run checks
        results = {}
        for check in checks:
            check_name = check.get('check_name')
            if not check_name:
                continue
                
            if check_name == 'completeness':
                columns = check.get('columns', [])
                expressions = check.get('expressions', [])
                thresholds = check.get('values', [0.95])
                check_result = quality_checker.completeness_check(check_name, columns, expressions, thresholds)
                results[check_name] = check_result
            
            elif check_name == 'row_count':
                check_result = quality_checker.row_count_check(check)
                results[check_name] = check_result
            
            elif check_name == 'uniqueness':
                columns = check.get('columns', [])
                check_result = quality_checker.uniqueness_check(check_name, columns)
                results[check_name] = check_result
        
        # Save results to user-specific directory
        user_reports_dir = os.path.join("static", "reports", f"user_{current_user.id}")
        os.makedirs(user_reports_dir, exist_ok=True)
        results_file = os.path.join(user_reports_dir, f"quality_results_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, cls=NumpyEncoder)
        
        # Track lineage for quality checks
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(file_path)
            
            # Track quality check operation
            run_id = lineage_tracker.track_data_quality_check(
                file_name=file_name,
                quality_checks=[check.get('check_name', 'unknown') for check in checks] if checks else ["default_quality_checks"],
                user_id=str(current_user.id)
            )
            
            # Add lineage info to results
            results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "quality_checks": [check.get('check_name', 'unknown') for check in checks] if checks else ["default_quality_checks"]
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for quality checks: {lineage_error}")
            results["lineage"] = {
                "tracked": False,
                "error": str(lineage_error)
            }
        
        # Save cleaned data to user-specific output directory
        cleaned_df = quality_checker.get_cleaned_dataframe()
        user_output_dir = os.path.join("output", f"user_{current_user.id}")
        os.makedirs(user_output_dir, exist_ok=True)
        cleaned_file_path = os.path.join(user_output_dir, f"quality_cleaned_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.{file_extension}")
        
        if file_extension == "csv":
            cleaned_df.to_csv(cleaned_file_path, index=False)
        elif file_extension in ["xlsx", "xls"]:
            cleaned_df.to_excel(cleaned_file_path, index=False)
        elif file_extension == "parquet":
            cleaned_df.to_parquet(cleaned_file_path, index=False)
        elif file_extension == "json":
            cleaned_df.to_json(cleaned_file_path, orient='records')
        
        return JSONResponse(content={
            "results": results,
            "results_file": results_file,
            "cleaned_data_path": cleaned_file_path,
            "original_rows": int(len(df)),
            "cleaned_rows": int(len(cleaned_df))
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save-quality-config")
async def save_quality_config(
    config: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Save a data quality configuration
    
    Args:
        config: Quality configuration to save
        
    Returns:
        Dictionary with save result
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        config_loader = ConfigLoader()
        config_loader.save_config('dataquality', config)
        
        return JSONResponse(content={
            "status": "success",
            "message": "Quality configuration saved successfully"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-quality-config")
async def get_quality_config(current_user: User = Depends(get_current_user_from_cookie)):
    """
    Get the current data quality configuration
    
    Returns:
        Dictionary with quality configuration
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        config_loader = ConfigLoader()
        config = config_loader.load_config('dataquality')
        
        return JSONResponse(content=config)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-quality-results/{results_file}")
async def get_quality_results(results_file: str, current_user: User = Depends(get_current_user_from_cookie)):
    """
    Get quality check results from a file
    
    Args:
        results_file: Name of the results file
        
    Returns:
        Dictionary with quality check results
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Only allow access to user's own results files
        file_path = os.path.join("static", "reports", f"user_{current_user.id}", results_file)
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"Results file not found: {results_file}")
        
        with open(file_path, 'r') as f:
            results = json.load(f)
        
        return JSONResponse(content=results)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 