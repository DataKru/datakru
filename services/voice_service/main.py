import uvicorn

from voice_service.app import app


if __name__ == "__main__":
    uvicorn.run(
        "voice_service.app:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        limit_concurrency=200,
        limit_max_requests=5000,
        timeout_keep_alive=120,
    )
