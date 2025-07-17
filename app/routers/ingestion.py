from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from typing import Optional
import pandas as pd
import os
import json
import requests
import chardet

router = APIRouter()

def detect_encoding(file_path: str) -> str:
    """
    Detect the encoding of a file
    """
    with open(file_path, 'rb') as f:
        raw_data = f.read()
        result = chardet.detect(raw_data)
        if result and result.get('encoding'):
            return result['encoding']
        return 'utf-8'

@router.post("/upload-file")
async def upload_file(file: UploadFile = File(...)):
    """
    Upload a file (CSV, Excel, etc.) for data ingestion
    """
    try:
        # Check if filename exists
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
            
        # Check file extension
        file_extension = file.filename.split(".")[-1].lower()
        if file_extension not in ["csv", "xlsx", "xls", "parquet", "json"]:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Read file content and check size (100MB limit)
        file_content = await file.read()
        if len(file_content) > 100 * 1024 * 1024:  # 100MB limit
            raise HTTPException(status_code=413, detail="File size exceeds 100MB limit")
        
        # Save the file
        file_path = os.path.join("uploads", file.filename)
        with open(file_path, "wb") as buffer:
            buffer.write(file_content)
        
        # Read the file based on its extension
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
        
        # Get basic stats
        stats = {
            "filename": file.filename,
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": df.columns.tolist(),
            "memory_usage": int(df.memory_usage(deep=True).sum()),
            "file_path": file_path
        }
        
        return JSONResponse(content=stats)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api-data")
async def ingest_from_api(api_url: str = Form(...), headers: Optional[str] = Form(None)):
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
        
        # Save to temporary file
        temp_file = os.path.join("uploads", f"api_data_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.csv")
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
    query: str = Form(...)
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
        
        # Save to temporary file
        temp_file = os.path.join("uploads", f"sql_data_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.csv")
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
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/preview-data/{file_path:path}")
async def preview_data(file_path: str):
    """
    Preview the first 5 records of a data file
    """
    try:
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
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/recent-files")
async def get_recent_files():
    """
    Get a list of recently ingested files
    """
    try:
        files = []
        for filename in os.listdir("uploads"):
            file_path = os.path.join("uploads", filename)
            if os.path.isfile(file_path):
                stats = os.stat(file_path)
                files.append({
                    "filename": filename,
                    "size": stats.st_size,
                    "created_at": stats.st_ctime,
                    "path": file_path
                })
        
        # Sort by creation time (newest first)
        files.sort(key=lambda x: x["created_at"], reverse=True)
        
        return JSONResponse(content={"files": files})
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))