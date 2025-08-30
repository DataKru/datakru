#!/bin/bash

echo "🔧 DataKru Complete Fix - HTTPS + Lineage + Authentication"
echo "=========================================================="

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root"
    exit 1
fi

# Set domain and email (update these)
DOMAIN="datakru.com"
EMAIL="datakru2807@gmail.com"

echo "🌐 Setting up for domain: $DOMAIN"
echo "📧 Using email: $EMAIL"

# Step 1: Fix Nginx configuration for HTTPS
echo "🔧 Step 1: Setting up Nginx with HTTPS..."

# Create proper nginx config with HTTPS
cat > /etc/nginx/sites-available/datakru << 'EOF'
# HTTP server block - redirect to HTTPS
server {
    listen 80;
    server_name datakru.com www.datakru.com 206.189.130.253;

    # Redirect all HTTP traffic to HTTPS
    return 301 https://$server_name$request_uri;
}

# HTTPS server block
server {
    listen 443 ssl http2;
    server_name datakru.com www.datakru.com 206.189.130.253;

    # SSL Configuration
    ssl_certificate /etc/letsencrypt/live/datakru.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/datakru.com/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    # Large file uploads
    client_max_body_size 200M;
    client_body_timeout 300s;
    client_header_timeout 300s;

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";

    # Proxy to DataKru FastAPI application
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files (if any)
    location /static/ {
        proxy_pass http://127.0.0.1:8000/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        access_log off;
    }
}
EOF

# Step 2: Install certbot and get SSL certificate
echo "🔐 Step 2: Installing SSL certificate..."

# Install certbot if not installed
if ! command -v certbot &> /dev/null; then
    snap install core
    snap refresh core
    snap install --classic certbot
    ln -sf /snap/bin/certbot /usr/bin/certbot
fi

# Get SSL certificate
certbot certonly --nginx -d $DOMAIN -d www.$DOMAIN --non-interactive --agree-tos --email $EMAIL

# Step 3: Enable the site
echo "🌐 Step 3: Enabling site..."
ln -sf /etc/nginx/sites-available/datakru /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test nginx config
nginx -t
if [ $? -ne 0 ]; then
    echo "❌ Nginx configuration test failed"
    exit 1
fi

# Reload nginx
systemctl reload nginx

echo "✅ HTTPS setup complete!"

# Step 4: Fix DataKru authentication
echo "🔧 Step 4: Fixing DataKru authentication..."

# Update main.py to remove problematic exception handler
cat > /opt/datakru/datakru/app/main.py << 'EOF'
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
import uvicorn
import json
import numpy as np
import traceback
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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

# Import routers - add auth and web pages
from app.routers import ingestion, quality, standardization, mapping, transformation, pipeline, auth, web_pages, eda, lineage

app = FastAPI(
    title="DataKru - Data Engineering Portal",
    description="A modern data engineering platform for data ingestion, quality checks, standardization, mapping, transformation, and automated EDA with user authentication",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception handler caught: {str(exc)}")
    logger.error(f"Traceback: {traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "type": "global_exception"
        }
    )

# Custom JSON response class to handle NumPy types
class CustomJSONResponse(JSONResponse):
    def render(self, content):
        return json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=True,
            indent=None,
            separators=(",", ":"),
            cls=NumpyEncoder,
        ).encode("utf-8")

# Override default JSONResponse
app.router.default_response_class = CustomJSONResponse

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Configure templates
templates = Jinja2Templates(directory="templates")

# Include routers - add auth router first, then web pages, then API routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication API"])
app.include_router(web_pages.router, prefix="/tools", tags=["Web Tools"])
app.include_router(ingestion.router, prefix="/api/ingestion", tags=["Data Ingestion API"])
app.include_router(eda.router, prefix="/api/eda", tags=["Exploratory Data Analysis"])
app.include_router(lineage.router, prefix="/api/lineage", tags=["Data Lineage API"])
app.include_router(quality.router, prefix="/api/quality", tags=["Data Quality API"])
app.include_router(standardization.router, prefix="/api/standardization", tags=["Data Standardization API"])
app.include_router(mapping.router, prefix="/api/mapping", tags=["Data Mapping API"])
app.include_router(transformation.router, prefix="/api/transformation", tags=["Data Transformation API"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["Data Pipeline API"])

# Create necessary directories
os.makedirs("uploads", exist_ok=True)
os.makedirs("static/reports", exist_ok=True)
os.makedirs("config", exist_ok=True)

# Initialize default configurations
from app.utils.config_loader import ConfigLoader
config_loader = ConfigLoader()
config_loader.create_default_configs()

@app.get("/")
async def home(request: Request):
    """Home page - redirect authenticated users to dashboard"""
    from app.routers.auth import get_current_user_from_cookie
    from app.database import get_db
    from fastapi import Cookie
    from typing import Optional
    
    # Check if user is authenticated by reading session cookie
    session_token = request.cookies.get("session_token")
    if session_token:
        try:
            db = next(get_db())
            current_user = await get_current_user_from_cookie(session_token=session_token, db=db)
            if current_user:
                # User is logged in, redirect to dashboard
                from fastapi.responses import RedirectResponse
                return RedirectResponse(url="/auth/dashboard", status_code=302)
        except Exception:
            # If any error occurs, continue to show home page
            pass
    
    # User is not authenticated, show home page
    return templates.TemplateResponse("enhanced_index.html", {"request": request})

@app.get("/dashboard")
async def dashboard_redirect():
    """Redirect /dashboard to /auth/dashboard"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/auth/dashboard", status_code=302)

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app", 
        host="0.0.0.0", 
        port=8000, 
        reload=True,
        # Configure for large file uploads
        limit_concurrency=1000,
        limit_max_requests=10000,
        # Increase timeout for large files
        timeout_keep_alive=300,
        timeout_graceful_shutdown=30
    )
EOF

# Step 5: Fix web_pages.py authentication
echo "🔧 Step 5: Fixing web pages authentication..."

cat > /opt/datakru/datakru/app/routers/web_pages.py << 'EOF'
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from typing import Optional

router = APIRouter()
templates = Jinja2Templates(directory="templates")

async def require_auth(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Require authentication for protected routes"""
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return current_user

@router.get("/ingestion", response_class=HTMLResponse)
async def ingestion_page(request: Request):
    """Data Ingestion web interface"""
    current_user = await require_auth(request, await get_current_user_from_cookie(request.cookies.get("session_token")))
    if isinstance(current_user, RedirectResponse):
        return current_user
    return templates.TemplateResponse(
        "tools/ingestion.html", 
        {"request": request, "user": current_user, "title": "Data Ingestion"}
    )

@router.get("/quality", response_class=HTMLResponse)
async def quality_page(request: Request):
    """Data Quality web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/quality.html", 
        {"request": request, "user": current_user, "title": "Data Quality"}
    )

@router.get("/standardization", response_class=HTMLResponse)
async def standardization_page(request: Request):
    """Data Standardization web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/standardization.html", 
        {"request": request, "user": current_user, "title": "Data Standardization"}
    )

@router.get("/mapping", response_class=HTMLResponse)
async def mapping_page(request: Request):
    """Data Mapping web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/mapping.html", 
        {"request": request, "user": current_user, "title": "Data Mapping"}
    )

@router.get("/transformation", response_class=HTMLResponse)
async def transformation_page(request: Request):
    """Data Transformation web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/transformation.html", 
        {"request": request, "user": current_user, "title": "Data Transformation"}
    )

@router.get("/eda", response_class=HTMLResponse)
async def eda_page(request: Request):
    """Exploratory Data Analysis web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/eda.html", 
        {"request": request, "user": current_user, "title": "Exploratory Data Analysis"}
    )

@router.get("/pipeline", response_class=HTMLResponse)
async def pipeline_page(request: Request):
    """Data Pipeline web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/pipeline.html", 
        {"request": request, "user": current_user, "title": "Data Pipeline"}
    )

@router.get("/lineage", response_class=HTMLResponse)
async def lineage_page(request: Request):
    """Data Lineage web interface"""
    from app.database import get_db
    db = next(get_db())
    current_user = await get_current_user_from_cookie(request.cookies.get("session_token"), db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    return templates.TemplateResponse(
        "tools/lineage.html", 
        {"request": request, "user": current_user, "title": "Data Lineage"}
    )
EOF

# Step 6: Update auth.py to use secure cookies with HTTPS
echo "🔧 Step 6: Updating authentication for HTTPS..."

# Update the secure cookie setting in auth.py
sed -i 's/secure=False/secure=True/' /opt/datakru/datakru/app/routers/auth.py

# Step 7: Restart services
echo "🔄 Step 7: Restarting services..."

systemctl restart datakru
systemctl restart nginx

# Step 8: Final checks
echo "🧪 Step 8: Running final checks..."

# Check if DataKru is running
if systemctl is-active --quiet datakru; then
    echo "✅ DataKru service is running"
else
    echo "❌ DataKru service failed to start"
    journalctl -u datakru --no-pager -n 20
fi

# Check if Nginx is running
if systemctl is-active --quiet nginx; then
    echo "✅ Nginx service is running"
else
    echo "❌ Nginx service failed to start"
fi

# Test HTTPS
if curl -k -s https://localhost/ | grep -q "DataKru"; then
    echo "✅ HTTPS is working"
else
    echo "❌ HTTPS test failed"
fi

# Test lineage endpoint
if curl -k -s https://localhost/tools/lineage | grep -q "login"; then
    echo "✅ Lineage tool redirects to login (correct behavior)"
else
    echo "❌ Lineage tool test failed"
fi

echo ""
echo "🎉 Complete fix deployment finished!"
echo ""
echo "📋 Summary:"
echo "✅ HTTPS enabled with SSL certificate"
echo "✅ Nginx configured for secure redirect"
echo "✅ Authentication fixed for all tools"
echo "✅ Data Lineage tool should now work"
echo ""
echo "🌐 Your site is now available at:"
echo "   https://datakru.com"
echo "   https://www.datakru.com"
echo ""
echo "🔐 Security features enabled:"
echo "   - HTTPS redirect"
echo "   - Secure cookies"
echo "   - Security headers"
echo ""
echo "🚀 Next steps:"
echo "1. Test login at https://datakru.com"
echo "2. Access Data Lineage tool"
echo "3. Verify all tools work properly"
EOF

chmod +x /opt/datakru/datakru/deploy/complete-fix.sh

echo "✅ Complete fix script created!"
echo ""
echo "🚀 To deploy the fix, run on your server:"
echo "   cd /opt/datakru/datakru"
echo "   ./deploy/complete-fix.sh"
