import os

import uvicorn
from app.main import app

if __name__ == "__main__":
    # Reload kills in-flight ML train jobs; enable only when iterating on API code.
    reload = os.getenv("DATAKRU_RELOAD", "").lower() in ("1", "true", "yes")
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=reload)
