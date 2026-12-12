from datetime import timedelta
import logging
import os
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status, Request, Form, Cookie, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlalchemy.orm import Session
from typing import Optional
from app.database import get_db
from app.schemas.user import User, UserCreate, Token, UserLogin
from app.services.auth import (
    authenticate_user, 
    create_access_token, 
    create_user, 
    get_user, 
    get_user_by_email,
    verify_token,
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from app.models.user import User as UserModel
from app.services.metabase_auth_service import metabase_auth
from app.utils.runtime_security import (
    attach_metabase_session_cookie,
    clear_metabase_session_cookie,
    session_cookie_params,
)
from app.utils.templates import templates  # Use shared templates with GA4 support
from app.services.welcome_email import send_welcome_email
from app.services.password_reset import (
    MIN_PASSWORD_LEN,
    consume_reset_token,
    lookup_valid_token,
    request_password_reset,
)

logger = logging.getLogger(__name__)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/token")

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """Get current authenticated user"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    token_data = verify_token(token)
    if token_data is None or token_data.username is None:
        raise credentials_exception
    
    user = get_user(db, username=token_data.username)
    if user is None:
        raise credentials_exception
    
    return user

async def get_current_active_user(current_user: UserModel = Depends(get_current_user)):
    """Get current active user"""
    if current_user.is_active is False:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

async def get_current_user_from_cookie(session_token: Optional[str] = Cookie(None), db: Session = Depends(get_db)):
    """Get current user from session cookie for web interface"""
    if not session_token:
        return None
    
    token_data = verify_token(session_token)
    if token_data is None or token_data.username is None:
        return None
    
    user = get_user(db, username=token_data.username)
    if user is None or user.is_active is False:
        return None
    
    return user

def _metabase_name_parts(user: UserModel) -> tuple[str, str]:
    name_parts = (user.full_name or user.username).split(None, 1)
    first_name = name_parts[0] if name_parts else user.username
    last_name = name_parts[1] if len(name_parts) > 1 else ""
    return first_name, last_name


def _sync_user_to_metabase(user: UserModel, plaintext_password: str = ""):
    """Create/sync the Metabase user and return a browser session token."""
    try:
        first_name, last_name = _metabase_name_parts(user)
        result = metabase_auth.ensure_user_session(
            datakru_user_id=user.id,
            email=user.email,
            first_name=first_name,
            last_name=last_name,
        )
        if result["success"]:
            logger.info("Metabase sync OK for user %s (mb_id=%s)", user.username, result["metabase_user_id"])
        else:
            logger.warning("Metabase sync failed for user %s: %s", user.username, result.get("error"))
        return result
    except Exception as e:
        logger.warning("Metabase sync error for user %s: %s", user.username, e)
        return None


def _safe_next_path(value: str | None) -> str | None:
    """Only allow same-site absolute paths after login (audit M2, no open redirects)."""
    if not value:
        return None
    candidate = value.strip()
    if (
        len(candidate) > 500
        or not candidate.startswith("/")
        or candidate.startswith("//")
        or "\\" in candidate
        or any(ord(ch) < 32 for ch in candidate)
    ):
        return None
    return candidate


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Display login page"""
    next_url = _safe_next_path(request.query_params.get("next"))
    return templates.TemplateResponse(
        "auth/login.html", {"request": request, "next_url": next_url or ""}
    )


@router.get("/forgot-password", response_class=HTMLResponse)
async def forgot_password_page(request: Request):
    return templates.TemplateResponse(
        "auth/forgot_password.html",
        {"request": request, "sent": False},
    )


@router.post("/forgot-password", response_class=HTMLResponse)
async def forgot_password_submit(
    request: Request,
    email: str = Form(...),
    db: Session = Depends(get_db),
):
    request_password_reset(db, email)
    # Same page either way — no email enumeration.
    return templates.TemplateResponse(
        "auth/forgot_password.html",
        {"request": request, "sent": True},
    )


@router.get("/reset-password", response_class=HTMLResponse)
async def reset_password_page(
    request: Request,
    token: str = "",
    db: Session = Depends(get_db),
):
    valid = bool(token and lookup_valid_token(db, token))
    return templates.TemplateResponse(
        "auth/reset_password.html",
        {
            "request": request,
            "token": token if valid else "",
            "invalid": not valid,
            "done": False,
        },
    )


@router.post("/reset-password", response_class=HTMLResponse)
async def reset_password_submit(
    request: Request,
    token: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
):
    if not lookup_valid_token(db, token):
        return templates.TemplateResponse(
            "auth/reset_password.html",
            {
                "request": request,
                "token": "",
                "invalid": True,
                "done": False,
            },
        )
    if password != confirm_password:
        return templates.TemplateResponse(
            "auth/reset_password.html",
            {
                "request": request,
                "token": token,
                "invalid": False,
                "done": False,
                "error": "Passwords do not match",
            },
        )
    if len(password) < MIN_PASSWORD_LEN:
        return templates.TemplateResponse(
            "auth/reset_password.html",
            {
                "request": request,
                "token": token,
                "invalid": False,
                "done": False,
                "error": f"Password must be at least {MIN_PASSWORD_LEN} characters",
            },
        )
    user = consume_reset_token(db, token, password)
    if not user:
        return templates.TemplateResponse(
            "auth/reset_password.html",
            {
                "request": request,
                "token": "",
                "invalid": True,
                "done": False,
            },
        )
    return templates.TemplateResponse(
        "auth/reset_password.html",
        {
            "request": request,
            "token": "",
            "invalid": False,
            "done": True,
        },
    )

@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Display registration page"""
    next_url = _safe_next_path(request.query_params.get("next"))
    return templates.TemplateResponse(
        "auth/register.html",
        {"request": request, "next_url": next_url or ""},
    )

@router.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """API endpoint for token-based authentication"""
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/login")
async def login(
    request: Request,
    background_tasks: BackgroundTasks,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form(""),
    db: Session = Depends(get_db)
):
    """Form-based login"""
    user = authenticate_user(db, username, password)
    if not user:
        return templates.TemplateResponse(
            "auth/login.html", 
            {"request": request, "error": "Invalid username or password", "next_url": _safe_next_path(next) or ""}
        )
    
    # Create access token for session
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    
    # Create redirect response with session cookie
    response = RedirectResponse(url=_safe_next_path(next) or "/auth/dashboard", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="session_token",
        value=access_token,
        **session_cookie_params(max_age_seconds=ACCESS_TOKEN_EXPIRE_MINUTES * 60),
    )
    
    # Sync user to Metabase and set session cookie (best-effort, non-blocking)
    mb_result = _sync_user_to_metabase(user)
    if mb_result and mb_result.get("session_token"):
        attach_metabase_session_cookie(response, mb_result["session_token"])
    
    return response

@router.post("/register")
async def register(
    request: Request,
    background_tasks: BackgroundTasks,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    full_name: str = Form(None),
    next: str = Form(""),
    db: Session = Depends(get_db)
):
    """Form-based registration"""
    next_url = _safe_next_path(next) or ""
    # Validation
    if password != confirm_password:
        return templates.TemplateResponse(
            "auth/register.html",
            {"request": request, "error": "Passwords do not match", "next_url": next_url},
        )
    
    # Check if user already exists
    if get_user(db, username):
        return templates.TemplateResponse(
            "auth/register.html",
            {"request": request, "error": "Username already exists", "next_url": next_url},
        )
    
    if get_user_by_email(db, email):
        return templates.TemplateResponse(
            "auth/register.html",
            {"request": request, "error": "Email already registered", "next_url": next_url},
        )
    
    try:
        # Create user
        user = create_user(db, username, email, password, full_name or "")
        # Pre-provision Metabase account in the background
        background_tasks.add_task(_sync_user_to_metabase, user)
        background_tasks.add_task(
            send_welcome_email,
            user.username,
            user.email,
            user.full_name or "",
        )
        from urllib.parse import quote

        login_url = "/auth/login?message=Registration successful"
        if next_url:
            login_url += f"&next={quote(next_url, safe='')}"
        return RedirectResponse(url=login_url, status_code=status.HTTP_302_FOUND)
    except Exception as e:
        return templates.TemplateResponse(
            "auth/register.html",
            {
                "request": request,
                "error": f"Registration failed: {str(e)}",
                "next_url": next_url,
            },
        )

@router.post("/api/register", response_model=User)
async def api_register(
    user: UserCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """API endpoint for user registration"""
    # Check if user already exists
    if get_user(db, user.username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    if get_user_by_email(db, user.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    try:
        db_user = create_user(db, user.username, user.email, user.password, user.full_name)
        background_tasks.add_task(
            send_welcome_email,
            db_user.username,
            db_user.email,
            db_user.full_name or "",
        )
        return db_user
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )

@router.get("/me", response_model=User)
async def read_users_me(current_user: UserModel = Depends(get_current_active_user)):
    """Get current user profile"""
    return current_user

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, current_user: UserModel = Depends(get_current_user_from_cookie)):
    """Protected dashboard page"""
    if not current_user:
        # Redirect to login if not authenticated
        return RedirectResponse(url="/auth/login?message=Please log in to access the dashboard", status_code=status.HTTP_302_FOUND)
    
    return templates.TemplateResponse(
        "auth/dashboard.html",
        {
            "request": request,
            "user": current_user,
            "voice_service_base_url": os.getenv("VOICE_SERVICE_BASE_URL", ""),
        },
    )

@router.post("/logout")
async def logout():
    """Logout (for API, client should discard token)"""
    return {"message": "Successfully logged out"}

@router.get("/logout")
async def logout_web():
    """Web logout - clear session and Metabase cookies, then redirect"""
    response = RedirectResponse(url="/auth/login?message=Successfully logged out", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(key="session_token")
    clear_metabase_session_cookie(response)
    return response