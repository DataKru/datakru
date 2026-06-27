from fastapi import APIRouter, HTTPException, Body, Depends
from fastapi.responses import JSONResponse
from typing import List, Dict, Any
import os
import json

from app.services.quality_executor import execute_quality_for_user
from app.utils.config_loader import ConfigLoader
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User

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
        payload = execute_quality_for_user(
            current_user.id,
            file_path,
            checks=checks,
        )
        return JSONResponse(content=payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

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