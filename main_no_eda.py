import uvicorn
from app.main_no_eda import app
 
if __name__ == "__main__":
    uvicorn.run("app.main_no_eda:app", host="0.0.0.0", port=8000, reload=True) 