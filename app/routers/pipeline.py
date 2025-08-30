from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse, FileResponse
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
import os
import json
import time
import shutil

from app.utils.config_loader import ConfigLoader
from app.utils.data_quality import DataQualityChecker
from app.utils.data_standardization import DataStandardizationChecker
from app.utils.data_mapping import DataMapping
from app.utils.data_transformation import DataTransformation
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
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
        
        # Load pipeline configuration if not provided
        if not pipeline_config:
            config_loader = ConfigLoader()
            pipeline_config = config_loader.load_config('master')
        
        # Initialize results
        pipeline_results = {
            "pipeline_start_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "input_file": file_path,
            "steps": []
        }
        
        current_df = df
        current_file = file_path
        
        # Get pipeline steps
        pipeline_steps = pipeline_config.get('datapipeline', {}).get('pipelines', [])
        
        # Execute each pipeline step
        for step in pipeline_steps:
            step_type = step.get('pipelinetype')
            step_name = step.get('pipelinename', step_type)
            step_checks = step.get('checks', [])
            
            step_result = {
                "step_type": step_type,
                "step_name": step_name,
                "start_time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "success",
                "details": {}
            }
            
            try:
                # Load specific configuration for this step
                config_loader = ConfigLoader()
                step_config = None
                
                if step_type == 'data_quality':
                    # Run quality checks
                    quality_config = config_loader.load_config('dataquality')
                    quality_checker = DataQualityChecker(current_df)
                    
                    quality_results = {}
                    for check_name in step_checks:
                        check_config = next((c for c in quality_config.get('dataquality', {}).get('checks', []) 
                                          if c.get('check_name') == check_name), None)
                        if not check_config:
                            continue
                            
                        if check_name == 'completeness':
                            columns = check_config.get('columns', [])
                            expressions = check_config.get('expressions', [])
                            thresholds = check_config.get('values', [0.95])
                            check_result = quality_checker.completeness_check(check_name, columns, expressions, thresholds)
                            quality_results[check_name] = check_result
                        
                        elif check_name == 'row_count':
                            check_result = quality_checker.row_count_check(check_config)
                            quality_results[check_name] = check_result
                        
                        elif check_name == 'uniqueness':
                            columns = check_config.get('columns', [])
                            check_result = quality_checker.uniqueness_check(check_name, columns)
                            quality_results[check_name] = check_result
                    
                    # Get the cleaned dataframe after quality checks
                    current_df = quality_checker.get_cleaned_dataframe()
                    step_result["details"] = quality_results
                
                elif step_type == 'data_standardization':
                    # Run standardization
                    standardization_config = config_loader.load_config('standardization')
                    standardization_checker = DataStandardizationChecker(current_df)
                    
                    standardization_results = {}
                    for check_name in step_checks:
                        check_config = next((c for c in standardization_config.get('datastandardization', {}).get('checks', []) 
                                          if c.get('check_name') == check_name), None)
                        if not check_config:
                            continue
                            
                        if check_name == 'date_conversion':
                            columns = check_config.get('columns', [])
                            new_format = check_config.get('format', '%Y-%m-%d')
                            check_result = standardization_checker.convert_date_formats(columns, new_format)
                            standardization_results[check_name] = check_result
                        
                        elif check_name == 'case_conversion':
                            columns = check_config.get('columns', [])
                            case_type = check_config.get('case_type', 'upper')
                            check_result = standardization_checker.convert_case(columns, case_type)
                            standardization_results[check_name] = check_result
                        
                        elif check_name == 'remove_special_chars':
                            columns = check_config.get('columns', [])
                            check_result = standardization_checker.remove_special_characters(columns)
                            standardization_results[check_name] = check_result
                        
                        elif check_name == 'trim_whitespace':
                            columns = check_config.get('columns', [])
                            check_result = standardization_checker.trim_whitespace(columns)
                            standardization_results[check_name] = check_result
                    
                    current_df = standardization_checker.get_standardized_dataframe()
                    step_result["details"] = standardization_results
                
                elif step_type == 'data_mapping':
                    # Run mapping
                    mapping_config = config_loader.load_config('datamapping')
                    data_mapper = DataMapping(current_df)
                    
                    mapping_results = {}
                    for check_name in step_checks:
                        check_config = next((c for c in mapping_config.get('datamapping', {}).get('checks', []) 
                                          if c.get('check_name') == check_name), None)
                        if not check_config:
                            continue
                            
                        if check_name == 'convert_to_datatype':
                            source_columns = check_config.get('source_columns', [])
                            target_columns = check_config.get('target_columns', [])
                            target_data_types = check_config.get('target_data_types', [])
                            check_result = data_mapper.convert_to_type(source_columns, target_columns, target_data_types)
                            mapping_results[check_name] = check_result
                        
                        elif check_name == 'simple_field_mapping':
                            source_columns = check_config.get('source_columns', [])
                            target_columns = check_config.get('target_columns', [])
                            check_result = data_mapper.simple_field_mapping(source_columns, target_columns)
                            mapping_results[check_name] = check_result
                        
                        elif check_name == 'concatenate_columns':
                            source_columns_list = check_config.get('source_columns_list', [])
                            target_columns = check_config.get('target_columns', [])
                            separators = check_config.get('separators', [])
                            check_result = data_mapper.concatenate_columns(source_columns_list, target_columns, separators)
                            mapping_results[check_name] = check_result
                        
                        elif check_name == 'code_value_mapping':
                            source_columns = check_config.get('source_columns', [])
                            target_columns = check_config.get('target_columns', [])
                            mapping_dicts = check_config.get('mapping_dicts', [])
                            check_result = data_mapper.code_value_mapping(source_columns, target_columns, mapping_dicts)
                            mapping_results[check_name] = check_result
                    
                    current_df = data_mapper.get_mapped_dataframe()
                    step_result["details"] = mapping_results
                
                elif step_type == 'data_transformation':
                    # Run transformation
                    transform_config = config_loader.load_config('transform')
                    data_transformer = DataTransformation(current_df)
                    
                    transform_results = {}
                    for check_name in step_checks:
                        check_config = next((c for c in transform_config.get('datatransformation', {}).get('checks', []) 
                                          if c.get('check_name') == check_name), None)
                        if not check_config:
                            continue
                            
                        if check_name == 'sum_column':
                            columns = check_config.get('columns', [])
                            check_result = data_transformer.sum_column(columns)
                            transform_results[check_name] = check_result
                        
                        elif check_name == 'column_min':
                            columns = check_config.get('columns', [])
                            check_result = data_transformer.column_min(columns)
                            transform_results[check_name] = check_result
                        
                        elif check_name == 'column_max':
                            columns = check_config.get('columns', [])
                            check_result = data_transformer.column_max(columns)
                            transform_results[check_name] = check_result
                        
                        elif check_name == 'column_stddev':
                            columns = check_config.get('columns', [])
                            check_result = data_transformer.column_stddev(columns)
                            transform_results[check_name] = check_result
                        
                        elif check_name == 'column_average':
                            columns = check_config.get('columns', [])
                            check_result = data_transformer.column_average(columns)
                            transform_results[check_name] = check_result
                        
                        elif check_name == 'expression_column':
                            expression = check_config.get('expression', '')
                            new_column = check_config.get('new_column', f'expression_result_{pd.Timestamp.now().strftime("%Y%m%d%H%M%S")}')
                            if expression:
                                check_result = data_transformer.expression_column(expression, new_column)
                                transform_results[check_name] = check_result
                    
                    current_df = data_transformer.get_transformed_dataframe()
                    step_result["details"] = transform_results
            
            except Exception as e:
                step_result["status"] = "error"
                step_result["error"] = str(e)
            
            step_result["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
            pipeline_results["steps"].append(step_result)
        
        # Save final output to user-specific directory
        user_output_dir = os.path.join("output", f"user_{current_user.id}")
        os.makedirs(user_output_dir, exist_ok=True)
        output_file = os.path.join(user_output_dir, f"pipeline_output_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.{file_extension}")
        if file_extension == "csv":
            current_df.to_csv(output_file, index=False)
        elif file_extension in ["xlsx", "xls"]:
            current_df.to_excel(output_file, index=False)
        elif file_extension == "parquet":
            current_df.to_parquet(output_file, index=False)
        elif file_extension == "json":
            current_df.to_json(output_file, orient='records')
        
        pipeline_results["output_file"] = output_file
        pipeline_results["pipeline_end_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
        
        # Save pipeline results to user-specific directory
        user_reports_dir = os.path.join("static", "reports", f"user_{current_user.id}")
        os.makedirs(user_reports_dir, exist_ok=True)
        results_file = os.path.join(user_reports_dir, f"pipeline_results_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.json")
        
        # Track lineage for pipeline execution
        try:
            lineage_tracker = DataKruLineageTracker()
            file_name = os.path.basename(file_path)
            
            # Track pipeline operation
            run_id = lineage_tracker.track_data_transformation(
                file_name=file_name,
                transformation_type="pipeline_execution",
                user_id=str(current_user.id)
            )
            
            # Add lineage info to pipeline results
            pipeline_results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "transformation_type": "pipeline_execution"
            }
            
        except Exception as lineage_error:
            print(f"Lineage tracking failed for pipeline: {lineage_error}")
            pipeline_results["lineage"] = {
                "tracked": False,
                "error": str(lineage_error)
            }
        
        with open(results_file, 'w') as f:
            json.dump(pipeline_results, f, indent=2, cls=NumpyEncoder)
        
        return JSONResponse(content={
            "pipeline_results": pipeline_results,
            "results_file": results_file,
            "output_file": output_file
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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