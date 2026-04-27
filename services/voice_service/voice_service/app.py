import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from voice_service.router import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="DataKru Voice Service",
    description="Dedicated voice microservice for ASR, intent parsing, and monolith action orchestration.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Voice service error: %s", str(exc))
    logger.error("Traceback: %s", traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc), "type": "voice_service_exception"},
    )


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "datakru-voice-service"}


app.include_router(router)
