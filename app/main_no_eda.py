from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
import uvicorn
import json
import numpy as np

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

# Import routers - skip EDA to avoid dependency issues
from app.routers import ingestion, quality, standardization, mapping, transformation, pipeline, health

app = FastAPI(
    title="DataKru - Data Engineering Portal",
    description="A modern data engineering platform for data ingestion, quality checks, standardization, mapping, transformation, and automated EDA",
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

# Include routers - skip EDA router
app.include_router(health.router, tags=["Health"])
app.include_router(ingestion.router, prefix="/api/ingestion", tags=["Data Ingestion"])
# app.include_router(eda.router, prefix="/api/eda", tags=["Exploratory Data Analysis"])
app.include_router(quality.router, prefix="/api/quality", tags=["Data Quality"])
app.include_router(standardization.router, prefix="/api/standardization", tags=["Data Standardization"])
app.include_router(mapping.router, prefix="/api/mapping", tags=["Data Mapping"])
app.include_router(transformation.router, prefix="/api/transformation", tags=["Data Transformation"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["Data Pipeline"])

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
    return templates.TemplateResponse("enhanced_index.html", {"request": request})

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run("app.main_no_eda:app", host="0.0.0.0", port=8000, reload=True) 