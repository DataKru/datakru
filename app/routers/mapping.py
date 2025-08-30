from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse
from typing import List, Dict, Any, Optional
import pandas as pd
import os
import json

from app.utils.data_mapping import DataMapping
from app.utils.config_loader import ConfigLoader
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User

router = APIRouter()

@router.post("/run-mapping")
async def run_mapping(
    file_path: str = Body(...),
    checks: List[Dict[str, Any]] = Body(None),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Run data mapping on a file
    
    Args:
        file_path: Path to the file to map
        checks: List of mapping configurations
        
    Returns:
        Dictionary with mapping results and path to the mapped file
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
        
        # Initialize data mapper
        data_mapper = DataMapping(df)
        
        # If no checks provided, load from config
        if not checks:
            config_loader = ConfigLoader()
            config = config_loader.load_config('datamapping')
            checks = config.get('datamapping', {}).get('checks', [])
        
        # Run checks
        results = {}
        for check in checks:
            check_name = check.get('check_name')
            if not check_name:
                continue
                
            if check_name == 'convert_to_datatype':
                source_columns = check.get('source_columns', [])
                target_columns = check.get('target_columns', [])
                target_data_types = check.get('target_data_types', [])
                check_result = data_mapper.convert_to_type(source_columns, target_columns, target_data_types)
                results[check_name] = check_result
            
            elif check_name == 'simple_field_mapping':
                source_columns = check.get('source_columns', [])
                target_columns = check.get('target_columns', [])
                check_result = data_mapper.simple_field_mapping(source_columns, target_columns)
                results[check_name] = check_result
            
            elif check_name == 'concatenate_columns':
                source_columns_list = check.get('source_columns_list', [])
                target_columns = check.get('target_columns', [])
                separators = check.get('separators', [])  # Default to empty list instead of None
                check_result = data_mapper.concatenate_columns(source_columns_list, target_columns, separators)
                results[check_name] = check_result
            
            elif check_name == 'code_value_mapping':
                source_columns = check.get('source_columns', [])
                target_columns = check.get('target_columns', [])
                mapping_dicts = check.get('mapping_dicts', [])
                check_result = data_mapper.code_value_mapping(source_columns, target_columns, mapping_dicts)
                results[check_name] = check_result
        
        # Get mapped DataFrame
        mapped_df = data_mapper.get_mapped_dataframe()
        
        # Save mapped data to user-specific directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        output_file = os.path.join(user_upload_dir, f"mapped_{os.path.basename(file_path)}")
        if file_extension == "csv":
            mapped_df.to_csv(output_file, index=False)
        elif file_extension in ["xlsx", "xls"]:
            mapped_df.to_excel(output_file, index=False)
        elif file_extension == "parquet":
            mapped_df.to_parquet(output_file, index=False)
        elif file_extension == "json":
            mapped_df.to_json(output_file, orient='records')
        
        # Save results to user-specific directory
        user_reports_dir = os.path.join("static", "reports", f"user_{current_user.id}")
        os.makedirs(user_reports_dir, exist_ok=True)
        results_file = os.path.join(user_reports_dir, f"mapping_results_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.json")
        
        # Track lineage for mapping
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(file_path)
            
            # Track mapping operation
            run_id = lineage_tracker.track_data_transformation(
                file_name=file_name,
                transformation_type="mapping",
                user_id=str(current_user.id)
            )
            
            # Add lineage info to results
            results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "transformation_type": "mapping"
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for mapping: {lineage_error}")
            results["lineage"] = {
                "tracked": False,
                "error": str(lineage_error)
            }
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        return JSONResponse(content={
            "results": results,
            "results_file": results_file,
            "mapped_file": output_file
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save-mapping-config")
async def save_mapping_config(
    config: Dict[str, Any] = Body(...)
):
    """
    Save a data mapping configuration
    
    Args:
        config: Mapping configuration to save
        
    Returns:
        Dictionary with save result
    """
    try:
        config_loader = ConfigLoader()
        config_loader.save_config('datamapping', config)
        
        return JSONResponse(content={
            "status": "success",
            "message": "Mapping configuration saved successfully"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-mapping-config")
async def get_mapping_config():
    """
    Get the current data mapping configuration
    
    Returns:
        Dictionary with mapping configuration
    """
    try:
        config_loader = ConfigLoader()
        config = config_loader.load_config('datamapping')
        
        return JSONResponse(content=config)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 