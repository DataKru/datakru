"""
Dashboard Router
Handles dashboard-related endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional, List
import logging

from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.services.metabase_service import MetabaseService
from app.services.data_warehouse import DataWarehouseService
from app.utils.observability_urls import metabase_public_url

router = APIRouter()
logger = logging.getLogger(__name__)

metabase_service = MetabaseService()
warehouse_service = DataWarehouseService()


@router.get("/list")
async def list_dashboards(
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List user's dashboards"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        dashboards = []
        databases = []
        error = None
        if metabase_service.is_authenticated():
            dashboards = metabase_service.list_dashboards()
            databases = metabase_service.list_databases()
        else:
            error = "Metabase is not available"

        user_tables = warehouse_service.get_user_tables(current_user.id)

        return JSONResponse(content={
            "status": "success" if not error else "degraded",
            "dashboards": dashboards,
            "databases": databases,
            "user_tables": user_tables,
            "metabase_url": metabase_public_url(),
            "error": error,
        })
    except Exception as e:
        logger.error(f"Error listing dashboards: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/create")
async def create_dashboard(
    name: str,
    description: str = "",
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Create a new dashboard"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        if not metabase_service.is_authenticated():
            raise HTTPException(
                status_code=503, 
                detail="Metabase is not available. Please complete initial setup."
            )
        
        dashboard = metabase_service.create_dashboard(name, description)
        return JSONResponse(content={
            "status": "success",
            "dashboard": dashboard
        })
    except Exception as e:
        logger.error(f"Error creating dashboard: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{dashboard_id}/embed")
async def get_dashboard_embed_url(
    dashboard_id: int,
    theme: str = Query("transparent", description="Theme for embedding"),
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get embedding URL for dashboard"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        if not metabase_service.is_authenticated():
            raise HTTPException(
                status_code=503, 
                detail="Metabase is not available"
            )
        
        embed_url = metabase_service.get_embedding_url(
            resource_type="dashboard",
            resource_id=dashboard_id,
            params={"theme": theme}
        )
        
        return JSONResponse(content={
            "status": "success",
            "embed_url": embed_url
        })
    except Exception as e:
        logger.error(f"Error getting embed URL: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tables")
async def list_user_tables(
    current_user: User = Depends(get_current_user_from_cookie)
):
    """List user's tables in warehouse"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        tables = warehouse_service.get_user_tables(current_user.id)
        return JSONResponse(content={
            "status": "success",
            "tables": tables
        })
    except Exception as e:
        logger.error(f"Error listing tables: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tables/{table_name}")
async def get_table_info(
    table_name: str,
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get information about a specific table"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        table_info = warehouse_service.get_table_info(current_user.id, table_name)
        return JSONResponse(content={
            "status": "success",
            "table": table_info
        })
    except Exception as e:
        logger.error(f"Error getting table info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/connect-database")
async def connect_user_database(
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Connect user's warehouse database to Metabase"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        if not metabase_service.is_authenticated():
            raise HTTPException(
                status_code=503, 
                detail="Metabase is not available"
            )
        
        # Create connection for user's schema
        connection_name = f"DataKru - User {current_user.id}"
        
        # Get warehouse connection details - use same MySQL as DataKru
        import os
        from urllib.parse import urlparse
        
        warehouse_url = os.getenv(
            "WAREHOUSE_DATABASE_URL",
            "mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru"
        )
        
        # Parse connection string
        parsed = urlparse(warehouse_url)
        
        # Use user's data database
        user_db_name = f"user_{current_user.id}_data"
        
        db_config = {
            "name": connection_name,
            "engine": "mysql",
            "host": parsed.hostname or "localhost",
            "port": parsed.port or 3306,
            "database": user_db_name,  # User's data database
            "username": parsed.username or "datakru_user",
            "password": parsed.password or "DataKru2024#"
        }
        
        database = metabase_service.create_database_connection(**db_config)
        
        # Sync schema
        metabase_service.sync_database_schema(database["id"])
        
        return JSONResponse(content={
            "status": "success",
            "database": database,
            "message": "Database connected and schema synced"
        })
    except Exception as e:
        logger.error(f"Error connecting database: {e}")
        raise HTTPException(status_code=500, detail=str(e))

