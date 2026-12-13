from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Body, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import pandas as pd
import os
import json
import requests
import chardet
from pydantic import BaseModel
import traceback

from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.services.shift.artifacts import resolve_user_data_file_or_recover
from app.utils.user_paths import UserPathError, user_output_dir
import uuid

router = APIRouter()

class FilePathRequest(BaseModel):
    file_path: str

def detect_encoding(file_path: str) -> str:
    """
    Detect the encoding of a file
    """
    try:
        with open(file_path, 'rb') as f:
            raw_data = f.read()
            result = chardet.detect(raw_data)
            if result and result.get('encoding'):
                return result['encoding']
        return 'utf-8'
    except Exception as e:
        print(f"Error detecting encoding: {e}")
        return 'utf-8'

@router.post("/upload-file")
async def upload_file(file: UploadFile = File(...), current_user: User = Depends(get_current_user_from_cookie)):
    """
    Upload a file (CSV, Excel, etc.) for data ingestion
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        print(f"=== Starting file upload ===")
        print(f"Filename: {file.filename}")
        print(f"Content type: {file.content_type}")
        
        # Check if filename exists
        if not file.filename:
            print("Error: No filename provided")
            return JSONResponse(
                status_code=400,
                content={"error": "No filename provided", "detail": "Please select a file to upload"}
            )
            
        # Check file extension
        file_extension = file.filename.split(".")[-1].lower()
        print(f"File extension: {file_extension}")
        
        if file_extension not in ["csv", "xlsx", "xls", "parquet", "json"]:
            print(f"Error: Unsupported file format: {file_extension}")
            return JSONResponse(
                status_code=400,
                content={"error": "Unsupported file format", "detail": f"File format .{file_extension} is not supported"}
            )
        
        # Read file content and check size (fair-use limit)
        print("Reading file content...")
        file_content = await file.read()
        print(f"File size: {len(file_content)} bytes")

        from app.utils.fair_use import FairUseViolation, check_upload_allowed

        try:
            check_upload_allowed(user_id=current_user.id, new_file_bytes=len(file_content))
        except FairUseViolation as exc:
            print(f"Fair use: {exc.message}")
            return JSONResponse(
                status_code=exc.status_code,
                content={"error": "Limit exceeded", "detail": exc.message},
            )
        
        # Ensure user-specific uploads directory exists
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        print(f"User upload directory: {user_upload_dir}")
        
        # Save the file in user's directory
        file_path = os.path.join(user_upload_dir, file.filename)
        print(f"Saving file to: {file_path}")
        
        with open(file_path, "wb") as buffer:
            buffer.write(file_content)
        
        print(f"File saved successfully")
        
        # Read the file based on its extension
        df = None
        try:
            print(f"Reading file with extension: {file_extension}")
            
            if file_extension == "csv":
                # Detect encoding for CSV files
                encoding = detect_encoding(file_path)
                print(f"Detected encoding: {encoding}")
                try:
                    df = pd.read_csv(file_path, encoding=encoding)
                except UnicodeDecodeError:
                    print("Falling back to latin-1 encoding")
                    df = pd.read_csv(file_path, encoding='latin-1')
            elif file_extension in ["xlsx", "xls"]:
                df = pd.read_excel(file_path)
            elif file_extension == "parquet":
                df = pd.read_parquet(file_path)
            elif file_extension == "json":
                df = pd.read_json(file_path)
            
            if df is not None:
                print(f"Successfully read file. Shape: {df.shape}")
            else:
                print("Error: Failed to read file - df is None")
                return JSONResponse(
                    status_code=500,
                    content={"error": "Failed to read file", "detail": "Could not parse the uploaded file"}
                )
            
        except Exception as read_error:
            print(f"Error reading file: {str(read_error)}")
            print(f"Traceback: {traceback.format_exc()}")
            return JSONResponse(
                status_code=500,
                content={"error": "Error reading file", "detail": str(read_error)}
            )
        
        # Get basic stats
        if df is not None:
            # Initialize lineage tracker
            lineage_tracker = DataKruLineageTracker()
            
            # Track data ingestion
            try:
                run_id = lineage_tracker.track_data_ingestion(
                    file_name=file.filename,
                    file_path=file_path,
                    file_size=len(file_content),
                    columns=df.columns.tolist(),
                    row_count=len(df),
                    user_id=str(current_user.id)
                )
                
                # Complete the ingestion tracking
                lineage_tracker.complete_data_ingestion(
                    file_name=file.filename,
                    user_id=str(current_user.id),
                    run_id=run_id,
                    processed_columns=df.columns.tolist(),
                    processed_row_count=len(df)
                )
                
                stats = {
                    "filename": file.filename,
                    "rows": int(len(df)),
                    "columns": int(len(df.columns)),
                    "column_names": df.columns.tolist(),
                    "memory_usage": int(df.memory_usage(deep=True).sum()),
                    "file_path": file_path,
                    "status": "success",
                    "lineage_run_id": run_id,
                    "lineage_tracked": True
                }
            except Exception as lineage_error:
                print(f"Lineage tracking failed: {lineage_error}")
                stats = {
                    "filename": file.filename,
                    "rows": int(len(df)),
                    "columns": int(len(df.columns)),
                    "column_names": df.columns.tolist(),
                    "memory_usage": int(df.memory_usage(deep=True).sum()),
                    "file_path": file_path,
                    "status": "success",
                    "lineage_tracked": False,
                    "lineage_error": str(lineage_error)
                }
        else:
            stats = {
                "filename": file.filename,
                "error": "Failed to read file",
                "status": "error"
            }
        
        print(f"Returning stats: {stats}")
        return JSONResponse(content=stats)
    
    except Exception as e:
        print(f"Unexpected error in upload_file: {str(e)}")
        print(f"Traceback: {traceback.format_exc()}")
        return JSONResponse(
            status_code=500,
            content={"error": "Upload failed", "detail": str(e)}
        )

@router.post("/process-data")
async def process_data(filename: str = Form(...), current_user: User = Depends(get_current_user_from_cookie)):
    """
    Process uploaded data and prepare it for quality checks and standardization
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Construct user-specific file path
        file_path = os.path.join("uploads", f"user_{current_user.id}", filename)
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"File not found: {filename}")
        
        # Read the file based on its extension
        file_extension = filename.split(".")[-1].lower()
        
        if file_extension == "csv":
            # Detect encoding for CSV files
            encoding = detect_encoding(file_path)
            try:
                df = pd.read_csv(file_path, encoding=encoding)
            except UnicodeDecodeError:
                # Fallback to latin-1 if detected encoding fails
                df = pd.read_csv(file_path, encoding='latin-1')
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(file_path)
        elif file_extension == "json":
            df = pd.read_json(file_path)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file format: {file_extension}")
        
        # Basic data processing
        # Remove completely empty rows and columns
        df = df.dropna(how='all')
        df = df.dropna(axis=1, how='all')
        
        # Convert column names to string and clean them
        df.columns = df.columns.astype(str)
        df.columns = [col.strip().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Handle data types
        for col in df.columns:
            # Try to convert to numeric where possible
            try:
                pd.to_numeric(df[col], errors='raise')
            except (ValueError, TypeError):
                # Keep as string if conversion fails
                df[col] = df[col].astype(str)
        
        # Save processed data
        processed_filename = f"processed_{filename}"
        processed_file_path = os.path.join("uploads", processed_filename)
        df.to_csv(processed_file_path, index=False)
        
        # Get processing stats
        processing_stats = {
            "original_filename": filename,
            "processed_filename": processed_filename,
            "original_rows": int(len(pd.read_csv(file_path) if file_extension == "csv" else pd.read_excel(file_path))),
            "processed_rows": int(len(df)),
            "original_columns": len(pd.read_csv(file_path, nrows=0).columns if file_extension == "csv" else pd.read_excel(file_path, nrows=0).columns),
            "processed_columns": int(len(df.columns)),
            "column_names": df.columns.tolist(),
            "data_types": {col: str(dtype) for col, dtype in df.dtypes.items()},
            "memory_usage": int(df.memory_usage(deep=True).sum()),
            "file_path": processed_file_path,
            "status": "processed"
        }
        
        return JSONResponse(content=processing_stats)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

@router.post("/api-data")
async def ingest_from_api(
    api_url: str = Form(...), 
    headers: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Ingest data from an external API
    """
    try:
        # Parse headers if provided
        headers_dict = {}
        if headers:
            headers_dict = json.loads(headers)
        
        # Make API request
        response = requests.get(api_url, headers=headers_dict)
        response.raise_for_status()
        
        # Parse response
        data = response.json()
        
        # Convert to DataFrame
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            if "data" in data and isinstance(data["data"], list):
                df = pd.DataFrame(data["data"])
            else:
                df = pd.DataFrame([data])
        else:
            raise HTTPException(status_code=400, detail="Unsupported API response format")
        
        # Save to user-specific directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        temp_file = os.path.join(user_upload_dir, f"api_data_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.csv")
        df.to_csv(temp_file, index=False)
        
        # Get basic stats
        stats = {
            "source": api_url,
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": df.columns.tolist(),
            "memory_usage": int(df.memory_usage(deep=True).sum()),
            "file_path": temp_file
        }
        
        return JSONResponse(content=stats)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sql-data")
async def ingest_from_sql(
    db_type: str = Form(...),
    host: str = Form(...),
    port: int = Form(...),
    database: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    query: str = Form(...),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """
    Ingest data from a SQL database
    """
    try:
        from sqlalchemy import create_engine
        
        # Create connection string
        if db_type == "postgresql":
            conn_str = f"postgresql://{username}:{password}@{host}:{port}/{database}"
        elif db_type == "mysql":
            conn_str = f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
        elif db_type == "mssql":
            conn_str = f"mssql+pymssql://{username}:{password}@{host}:{port}/{database}"
        else:
            raise HTTPException(status_code=400, detail="Unsupported database type")
        
        # Create engine and execute query
        engine = create_engine(conn_str)
        with engine.connect() as connection:
            df = pd.read_sql(query, connection)
        
        # Save to user-specific directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        os.makedirs(user_upload_dir, exist_ok=True)
        temp_file = os.path.join(user_upload_dir, f"sql_data_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.csv")
        df.to_csv(temp_file, index=False)
        
        # Get basic stats
        stats = {
            "source": f"{db_type}://{host}:{port}/{database}",
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": df.columns.tolist(),
            "memory_usage": int(df.memory_usage(deep=True).sum()),
            "file_path": temp_file
        }
        
        return JSONResponse(content=stats)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/preview-data/{file_path:path}")
async def preview_data(file_path: str, current_user: User = Depends(get_current_user_from_cookie)):
    """
    Preview the first 5 records of a data file
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Validate that the file belongs to the current user
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        if not file_path.startswith(user_upload_dir):
            raise HTTPException(status_code=403, detail="Access denied: File does not belong to user")
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        
        # Read the file based on its extension
        file_extension = file_path.split(".")[-1].lower()
        
        if file_extension == "csv":
            # Detect encoding for CSV files
            encoding = detect_encoding(file_path)
            try:
                df = pd.read_csv(file_path, encoding=encoding)
            except UnicodeDecodeError:
                # Fallback to latin-1 if detected encoding fails
                df = pd.read_csv(file_path, encoding='latin-1')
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
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def _shift_output_entries(db: Session, user_id: int):
    """The user's Shift brief CSVs, listed from the database so they stay listed even if the
    file has to be rebuilt (Explore rebuilds it from the stored verified brief when opened)."""
    from app.models.shift import ShiftRun

    entries = []
    seen = set()
    runs = (
        db.query(ShiftRun)
        .filter(ShiftRun.user_id == user_id, ShiftRun.status == "succeeded")
        .order_by(ShiftRun.created_at.desc())
        .limit(100)
        .all()
    )
    for run in runs:
        evidence = run.evidence if isinstance(run.evidence, dict) else {}
        rel = evidence.get("brief_csv")
        if not rel or rel in seen:
            continue
        seen.add(rel)
        abs_csv = os.path.abspath(rel)
        exists = os.path.isfile(abs_csv)
        stamp = run.completed_at or run.verified_at or run.created_at
        entries.append(
            {
                "name": f"Shift brief · workflow {run.workflow_id[:8]} · run {run.run_id[:8]} (brief.csv)",
                "path": rel,
                "size": os.stat(abs_csv).st_size if exists else 0,
                "modified": os.stat(abs_csv).st_mtime if exists else (stamp.timestamp() if stamp else 0),
                "source": "shift_output",
            }
        )
    return entries


@router.get("/recent-files")
async def get_recent_files(
    include_outputs: bool = False,
    current_user: User = Depends(get_current_user_from_cookie),
    db: Session = Depends(get_db),
):
    """
    Get list of recently uploaded files.

    include_outputs=true also lists the user's own generated Shift brief CSVs so
    tools like Explore can open them.
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # User-specific upload directory
        user_upload_dir = os.path.join("uploads", f"user_{current_user.id}")
        files = []
        if include_outputs:
            files.extend(_shift_output_entries(db, current_user.id))
        if not os.path.exists(user_upload_dir):
            return JSONResponse(content={"files": sorted(files, key=lambda x: x["modified"], reverse=True)})
        
        for filename in os.listdir(user_upload_dir):
            file_path = os.path.join(user_upload_dir, filename)
            if os.path.isfile(file_path):
                file_stat = os.stat(file_path)
                file_info = {
                    "name": filename,
                    "path": file_path,
                    "size": file_stat.st_size,
                    "modified": file_stat.st_mtime
                }
                files.append(file_info)
                print(f"Found file: {filename}, size: {file_stat.st_size}, modified: {file_stat.st_mtime}")
        
        # Sort by modification time (newest first)
        files.sort(key=lambda x: x["modified"], reverse=True)
        
        print(f"Returning {len(files)} files")
        return JSONResponse(content={"files": files})
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_recent_files: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/files/preview")
async def preview_file_data(
    request: FilePathRequest,
    current_user: User = Depends(get_current_user_from_cookie),
    db: Session = Depends(get_db),
):
    """
    Preview data from a file
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        file_path = request.file_path
        
        # Validate that the file belongs to the current user (uploads or generated outputs)
        try:
            resolve_user_data_file_or_recover(db, current_user.id, file_path)
        except UserPathError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        
        file_extension = file_path.split(".")[-1].lower()
        
        if file_extension == "csv":
            encoding = detect_encoding(file_path)
            try:
                df = pd.read_csv(file_path, encoding=encoding, nrows=5)
            except UnicodeDecodeError:
                df = pd.read_csv(file_path, encoding='latin-1', nrows=5)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(file_path, nrows=5)
        elif file_extension == "parquet":
            df = pd.read_parquet(file_path)
            df = df.head(5)
        elif file_extension == "json":
            df = pd.read_json(file_path)
            df = df.head(5)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Empty cells (NaN) are not valid JSON; send them as null.
        preview_rows = df.astype(object).where(df.notna(), None).to_dict('records')
        return JSONResponse(content={
            "success": True,
            "preview": preview_rows
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/files/columns")
async def get_file_columns(
    request: FilePathRequest,
    current_user: User = Depends(get_current_user_from_cookie),
    db: Session = Depends(get_db),
):
    """
    Get column names from a file
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        file_path = request.file_path
        
        # Validate that the file belongs to the current user (uploads or generated outputs)
        try:
            resolve_user_data_file_or_recover(db, current_user.id, file_path)
        except UserPathError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        
        file_extension = file_path.split(".")[-1].lower()
        
        if file_extension == "csv":
            encoding = detect_encoding(file_path)
            try:
                df = pd.read_csv(file_path, encoding=encoding, nrows=0)
            except UnicodeDecodeError:
                df = pd.read_csv(file_path, encoding='latin-1', nrows=0)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(file_path, nrows=0)
        elif file_extension == "parquet":
            df = pd.read_parquet(file_path)
        elif file_extension == "json":
            df = pd.read_json(file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        return JSONResponse(content={
            "success": True,
            "columns": df.columns.tolist()
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))