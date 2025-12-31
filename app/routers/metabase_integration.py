"""
Metabase Integration Router
Provides API endpoints for seamless DataKru-Metabase integration
"""
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel, EmailStr
from typing import Optional
import logging

from app.services.metabase_auth_service import metabase_auth

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/metabase", tags=["metabase"])


# =============================================================================
# Pydantic Models
# =============================================================================

class MetabaseSyncRequest(BaseModel):
    """Request to sync a DataKru user to Metabase"""
    datakru_user_id: int
    email: EmailStr
    first_name: str
    last_name: str
    password: str  # Should be the user's DataKru password or a generated one


class MetabaseLoginRequest(BaseModel):
    """Request to login to Metabase"""
    email: EmailStr
    password: str


class MetabaseHealthResponse(BaseModel):
    """Metabase health check response"""
    healthy: bool
    status: str
    url: str
    error: Optional[str] = None


# =============================================================================
# API Endpoints
# =============================================================================

@router.get("/health", response_model=MetabaseHealthResponse)
async def check_metabase_health():
    """Check if Metabase is healthy and accessible"""
    result = metabase_auth.health_check()
    return MetabaseHealthResponse(**result)


@router.post("/sync-user")
async def sync_user_to_metabase(request: MetabaseSyncRequest):
    """
    Sync a DataKru user to Metabase
    - Creates the user in Metabase if they don't exist
    - Returns session token and redirect URL
    """
    result = metabase_auth.sync_datakru_user(
        datakru_user_id=request.datakru_user_id,
        email=request.email,
        first_name=request.first_name,
        last_name=request.last_name,
        password=request.password
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return {
        "success": True,
        "metabase_user_id": result["metabase_user_id"],
        "session_token": result["session_token"],
        "metabase_url": metabase_auth.base_url,
        "message": "User synced successfully. Use the session token to authenticate."
    }


@router.post("/login")
async def login_to_metabase(request: MetabaseLoginRequest, response: Response):
    """
    Login to Metabase and get a session token
    Also sets the metabase.SESSION cookie for browser-based access
    """
    session_token = metabase_auth.get_user_session(request.email, request.password)
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Invalid credentials or Metabase unavailable")
    
    # Set the Metabase session cookie
    response.set_cookie(
        key="metabase.SESSION",
        value=session_token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=86400 * 14  # 14 days
    )
    
    return {
        "success": True,
        "session_token": session_token,
        "metabase_url": metabase_auth.base_url,
        "message": "Login successful. Session cookie has been set."
    }


@router.get("/redirect")
async def redirect_to_metabase(email: str, password: str):
    """
    Login and redirect to Metabase in one step
    Use this for seamless navigation from DataKru to Metabase
    """
    session_token = metabase_auth.get_user_session(email, password)
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Invalid credentials or Metabase unavailable")
    
    # Create response with redirect
    response = RedirectResponse(url=metabase_auth.base_url, status_code=302)
    
    # Set the session cookie
    response.set_cookie(
        key="metabase.SESSION",
        value=session_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=86400 * 14
    )
    
    return response


@router.get("/embed-url")
async def get_embed_url(dashboard_id: Optional[int] = None, question_id: Optional[int] = None):
    """
    Get the URL to embed a Metabase dashboard or question
    Note: Requires Metabase embedding to be enabled in Admin settings
    """
    base_url = metabase_auth.base_url
    
    if dashboard_id:
        return {
            "embed_url": f"{base_url}/public/dashboard/{dashboard_id}",
            "iframe_url": f"{base_url}/embed/dashboard/{dashboard_id}",
            "type": "dashboard"
        }
    elif question_id:
        return {
            "embed_url": f"{base_url}/public/question/{question_id}",
            "iframe_url": f"{base_url}/embed/question/{question_id}",
            "type": "question"
        }
    else:
        return {
            "metabase_url": base_url,
            "message": "Provide dashboard_id or question_id for embed URLs"
        }


@router.get("/databases")
async def list_metabase_databases():
    """List all databases connected to Metabase (requires admin session)"""
    admin_token = metabase_auth._get_admin_session()
    
    if not admin_token:
        raise HTTPException(status_code=500, detail="Could not get admin session")
    
    import requests
    try:
        response = requests.get(
            f"{metabase_auth.base_url}/api/database",
            headers={"X-Metabase-Session": admin_token},
            timeout=10
        )
        
        if response.status_code == 200:
            databases = response.json().get("data", [])
            return {
                "databases": [
                    {
                        "id": db.get("id"),
                        "name": db.get("name"),
                        "engine": db.get("engine"),
                        "is_sample": db.get("is_sample", False)
                    }
                    for db in databases
                ]
            }
        else:
            raise HTTPException(status_code=response.status_code, detail="Failed to fetch databases")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class AddDatabaseRequest(BaseModel):
    """Request to add a database to Metabase"""
    name: str
    engine: str = "mysql"  # mysql, postgres, etc.
    connection_string: Optional[str] = None  # Optional JDBC connection string
    host: Optional[str] = None
    port: Optional[int] = None
    dbname: Optional[str] = None
    user: Optional[str] = None
    password: Optional[str] = None
    use_ssl: bool = True


@router.post("/add-database")
async def add_database_to_metabase(request: AddDatabaseRequest):
    """
    Add a new database to Metabase
    Supports both connection string and individual parameters
    """
    admin_token = metabase_auth._get_admin_session()
    
    if not admin_token:
        raise HTTPException(status_code=500, detail="Could not get admin session")
    
    import requests
    
    # If connection string is provided, use it directly
    if request.connection_string:
        try:
            response = requests.post(
                f"{metabase_auth.base_url}/api/database",
                headers={"X-Metabase-Session": admin_token},
                json={
                    "name": request.name,
                    "engine": request.engine,
                    "details": {
                        "db": request.connection_string
                    }
                },
                timeout=30
            )
            
            if response.status_code == 200:
                return {
                    "success": True,
                    "database": response.json(),
                    "message": f"Database '{request.name}' added successfully using connection string"
                }
            else:
                raise HTTPException(
                    status_code=response.status_code, 
                    detail=f"Failed to add database: {response.text}"
                )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    # Otherwise, use individual parameters
    if not all([request.host, request.port, request.dbname, request.user, request.password]):
        raise HTTPException(
            status_code=400, 
            detail="Either provide connection_string or all of: host, port, dbname, user, password"
        )
    
    # Build details based on engine
    if request.engine == "mysql":
        details = {
            "host": request.host,
            "port": request.port,
            "dbname": request.dbname,
            "user": request.user,
            "password": request.password,
            "ssl": request.use_ssl
        }
    elif request.engine in ["postgres", "postgresql"]:
        details = {
            "host": request.host,
            "port": request.port,
            "dbname": request.dbname,
            "user": request.user,
            "password": request.password,
            "ssl": request.use_ssl
        }
    else:
        details = {
            "host": request.host,
            "port": request.port,
            "dbname": request.dbname,
            "user": request.user,
            "password": request.password
        }
    
    try:
        response = requests.post(
            f"{metabase_auth.base_url}/api/database",
            headers={"X-Metabase-Session": admin_token},
            json={
                "name": request.name,
                "engine": request.engine,
                "details": details
            },
            timeout=30
        )
        
        if response.status_code == 200:
            return {
                "success": True,
                "database": response.json(),
                "message": f"Database '{request.name}' added successfully"
            }
        else:
            raise HTTPException(
                status_code=response.status_code, 
                detail=f"Failed to add database: {response.text}"
            )
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
