from datetime import datetime, timezone

from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def home():
    return {"status": "test doang"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
