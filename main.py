from datetime import datetime, timezone

from fastapi import FastAPI

from v1.routers.search import router as search_router

app = FastAPI()
app.include_router(search_router)


@app.get("/")
def home():
    return {"status": "test doang"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
