from fastapi import APIRouter, HTTPException, Body, UploadFile, File, Form
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from typing import List, Dict, Any, Optional
import pandas as pd
import os
import json
import tempfile
from io import BytesIO
import requests
import zipfile
from datetime import datetime
from pydantic import BaseModel

# Import EDA analysis classes
from app.utils.eda_analysis import (
    EDADataQuality, UnivariateAnalysis, BivariateAnalysis, 
    FitCurvesAnalysis, StatisticalTests, MultivariateAnalysis, TimeSeriesAnalysis
)

router = APIRouter()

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
async def run_eda_analysis(request: EDARequest):
    """
    Run specific EDA analysis types on a file
    """
    try:
        if not os.path.exists(request.file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
        # Read the file
        file_extension = request.file_path.split(".")[-1].lower()
        if file_extension == "csv":
            df = pd.read_csv(request.file_path)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(request.file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(request.file_path)
        elif file_extension == "json":
            df = pd.read_json(request.file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        results = {}
        
        # Run selected analysis types
        if "basic" in request.analysis_types:
            eda_quality = EDADataQuality(df)
            stats, plots = eda_quality.create_plots()
            quality_checks = eda_quality.data_quality_checks()
            results["basic_eda"] = {
                "statistics": stats.to_dict(),
                "plots": plots,
                "quality_checks": quality_checks.to_dict()
            }
        
        if "univariate" in request.analysis_types:
            univariate = UnivariateAnalysis(df)
            results["univariate"] = univariate.analyze()
        
        if "bivariate" in request.analysis_types:
            bivariate = BivariateAnalysis(df)
            bivariate.analyze()
            results["bivariate"] = bivariate.plots_html
        
        if "multivariate" in request.analysis_types:
            results["multivariate"] = MultivariateAnalysis(df)
        
        if "statistical" in request.analysis_types:
            results["statistical"] = StatisticalTests(df)
        
        if "fit_curves" in request.analysis_types:
            fit_curves = FitCurvesAnalysis(df)
            results["fit_curves"] = fit_curves.analyze()
        
        if "time_series" in request.analysis_types:
            results["time_series"] = TimeSeriesAnalysis(df)
        
        # Save results to a temporary file for download
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"eda_results_{timestamp}.json"
        results_path = os.path.join("output", results_file)
        
        # Ensure output directory exists
        os.makedirs("output", exist_ok=True)
        
        # Save results as JSON
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        return JSONResponse(content={
            "success": True,
            "message": "Analysis completed successfully!",
            "results": results,
            "download_file": results_file,
            "download_path": results_path
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/run-auto-eda")
async def run_auto_eda_analysis(request: AutoEDARequest):
    """
    Run comprehensive Auto EDA analysis
    """
    try:
        if not os.path.exists(request.file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
        # Read the file
        file_extension = request.file_path.split(".")[-1].lower()
        if file_extension == "csv":
            df = pd.read_csv(request.file_path)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(request.file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(request.file_path)
        elif file_extension == "json":
            df = pd.read_json(request.file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Run all analysis types
        results = {}
        
        # Basic EDA
        eda_quality = EDADataQuality(df)
        stats, plots = eda_quality.create_plots()
        quality_checks = eda_quality.data_quality_checks()
        results["basic_eda"] = {
            "statistics": stats.to_dict(),
            "plots": plots,
            "quality_checks": quality_checks.to_dict()
        }
        
        # Univariate Analysis
        univariate = UnivariateAnalysis(df)
        results["univariate"] = univariate.analyze()
        
        # Bivariate Analysis
        bivariate = BivariateAnalysis(df)
        bivariate.analyze()
        results["bivariate"] = bivariate.plots_html
        
        # Multivariate Analysis
        results["multivariate"] = MultivariateAnalysis(df)
        
        # Statistical Tests
        results["statistical"] = StatisticalTests(df)
        
        # Fit Curves
        fit_curves = FitCurvesAnalysis(df)
        results["fit_curves"] = fit_curves.analyze()
        
        # Time Series Analysis
        results["time_series"] = TimeSeriesAnalysis(df)
        
        # Save results to a temporary file for download
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"auto_eda_results_{timestamp}.json"
        results_path = os.path.join("output", results_file)
        
        # Ensure output directory exists
        os.makedirs("output", exist_ok=True)
        
        # Save results as JSON
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        return JSONResponse(content={
            "success": True,
            "message": "Auto EDA analysis completed successfully!",
            "results": results,
            "download_file": results_file,
            "download_path": results_path
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/upload-and-analyze")
async def upload_and_analyze(request: UploadAnalyzeRequest):
    """
    Upload a file and run EDA analysis
    """
    try:
        if not os.path.exists(request.file_path):
            raise HTTPException(status_code=404, detail="File not found")
        
        # Read the file
        file_extension = request.file_path.split(".")[-1].lower()
        if file_extension == "csv":
            df = pd.read_csv(request.file_path)
        elif file_extension in ["xlsx", "xls"]:
            df = pd.read_excel(request.file_path)
        elif file_extension == "parquet":
            df = pd.read_parquet(request.file_path)
        elif file_extension == "json":
            df = pd.read_json(request.file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Run analysis based on selected types
        results = {}
        
        if "basic" in request.analysis_types:
            eda_quality = EDADataQuality(df)
            stats, plots = eda_quality.create_plots()
            quality_checks = eda_quality.data_quality_checks()
            results["basic_eda"] = {
                "statistics": stats.to_dict(),
                "plots": plots,
                "quality_checks": quality_checks.to_dict()
            }
        
        if "univariate" in request.analysis_types:
            univariate = UnivariateAnalysis(df)
            results["univariate"] = univariate.analyze()
        
        if "bivariate" in request.analysis_types:
            bivariate = BivariateAnalysis(df)
            bivariate.analyze()
            results["bivariate"] = bivariate.plots_html
        
        if "multivariate" in request.analysis_types:
            results["multivariate"] = MultivariateAnalysis(df)
        
        if "statistical" in request.analysis_types:
            results["statistical"] = StatisticalTests(df)
        
        if "fit_curves" in request.analysis_types:
            fit_curves = FitCurvesAnalysis(df)
            results["fit_curves"] = fit_curves.analyze()
        
        if "time_series" in request.analysis_types:
            results["time_series"] = TimeSeriesAnalysis(df)
        
        # Save results to a temporary file for download
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = f"upload_eda_results_{timestamp}.json"
        results_path = os.path.join("output", results_file)
        
        # Ensure output directory exists
        os.makedirs("output", exist_ok=True)
        
        # Save results as JSON
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        return JSONResponse(content={
            "success": True,
            "message": "Upload and analysis completed successfully!",
            "results": results,
            "download_file": results_file,
            "download_path": results_path
        })
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get-eda-config")
async def get_eda_config():
    """
    Get EDA configuration options
    """
    return JSONResponse(content={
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
async def download_eda_results(filename: str):
    """
    Download EDA results as a file
    """
    try:
        file_path = os.path.join("output", filename)
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="Results file not found")
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/json'
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/download-all-results")
async def download_all_eda_results():
    """
    Download all EDA results as a ZIP file
    """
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
                if filename.endswith('.json'):
                    file_path = os.path.join(output_dir, filename)
                    zipf.write(file_path, filename)
        
        return FileResponse(
            path=zip_path,
            filename=zip_filename,
            media_type='application/zip'
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))