from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
import pandas as pd
import os
import json
from ydata_profiling import ProfileReport
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import numpy as np
from typing import List, Dict, Any, Optional

router = APIRouter()

def generate_profile_report(file_path: str, output_path: str):
    """
    Generate a profile report for the given file
    """
    try:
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
            df = pd.read_csv(file_path)  # Default to CSV
        
        # Generate profile report
        profile = ProfileReport(df, title="Data Profiling Report", explorative=True)
        profile.to_file(output_path)
    except Exception as e:
        print(f"Error generating profile report: {str(e)}")

@router.post("/generate-report")
async def create_eda_report(background_tasks: BackgroundTasks, file_path: str):
    """
    Generate an EDA report for the given file
    """
    try:
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
        # Create output path
        filename = os.path.basename(file_path)
        output_path = os.path.join("static", "reports", f"{os.path.splitext(filename)[0]}_report.html")
        
        # Generate report in the background
        background_tasks.add_task(generate_profile_report, file_path, output_path)
        
        return JSONResponse(content={
            "message": "Report generation started",
            "report_path": f"/static/reports/{os.path.splitext(filename)[0]}_report.html"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/data-quality")
async def check_data_quality(file_path: str):
    """
    Perform data quality checks on the given file
    """
    try:
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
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
            df = pd.read_csv(file_path)  # Default to CSV
        
        # Perform data quality checks
        quality_checks = {
            "missing_values": {
                "total": df.isna().sum().sum(),
                "percentage": (df.isna().sum().sum() / (df.shape[0] * df.shape[1])) * 100,
                "by_column": df.isna().sum().to_dict()
            },
            "duplicates": {
                "total": df.duplicated().sum(),
                "percentage": (df.duplicated().sum() / df.shape[0]) * 100
            },
            "column_types": df.dtypes.apply(lambda x: str(x)).to_dict(),
            "numeric_stats": {
                col: {
                    "min": float(df[col].min()) if not pd.isna(df[col].min()) else None,
                    "max": float(df[col].max()) if not pd.isna(df[col].max()) else None,
                    "mean": float(df[col].mean()) if not pd.isna(df[col].mean()) else None,
                    "median": float(df[col].median()) if not pd.isna(df[col].median()) else None,
                    "std": float(df[col].std()) if not pd.isna(df[col].std()) else None
                }
                for col in df.select_dtypes(include=[np.number]).columns
            },
            "categorical_stats": {
                col: {
                    "unique_values": df[col].nunique(),
                    "top_values": df[col].value_counts().head(5).to_dict()
                }
                for col in df.select_dtypes(include=["object", "category"]).columns
            }
        }
        
        return JSONResponse(content=quality_checks)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/visualize")
async def visualize_data(file_path: str, chart_type: str, x_column: str, y_column: Optional[str] = None, color_column: Optional[str] = None):
    """
    Generate visualizations for the given file
    """
    try:
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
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
            df = pd.read_csv(file_path)  # Default to CSV
        
        # Generate visualization based on chart type
        filename = os.path.basename(file_path)
        output_path = os.path.join("static", "reports", f"{os.path.splitext(filename)[0]}_{chart_type}.html")
        
        if chart_type == "histogram":
            fig = px.histogram(df, x=x_column, color=color_column)
        elif chart_type == "scatter":
            if not y_column:
                raise HTTPException(status_code=400, detail="Y column is required for scatter plot")
            fig = px.scatter(df, x=x_column, y=y_column, color=color_column)
        elif chart_type == "bar":
            fig = px.bar(df, x=x_column, y=y_column, color=color_column)
        elif chart_type == "line":
            fig = px.line(df, x=x_column, y=y_column, color=color_column)
        elif chart_type == "box":
            fig = px.box(df, x=x_column, y=y_column, color=color_column)
        elif chart_type == "violin":
            fig = px.violin(df, x=x_column, y=y_column, color=color_column)
        elif chart_type == "pie":
            fig = px.pie(df, names=x_column, values=y_column)
        elif chart_type == "heatmap":
            if not y_column:
                raise HTTPException(status_code=400, detail="Y column is required for heatmap")
            pivot_table = df.pivot_table(index=x_column, columns=y_column, aggfunc="count")
            fig = px.imshow(pivot_table)
        else:
            raise HTTPException(status_code=400, detail="Unsupported chart type")
        
        # Save visualization
        pio.write_html(fig, file=output_path)
        
        return JSONResponse(content={
            "message": "Visualization generated",
            "visualization_path": f"/static/reports/{os.path.splitext(filename)[0]}_{chart_type}.html"
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))