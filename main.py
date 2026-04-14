from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from core.services.search_service import get_search_service
from v1.routers.auth import router as auth_router
from v1.routers.chat import router as chat_router
from v1.routers.chat_admin import router as chat_admin_router
from v1.routers.chatbot_context_playground import (
    router as chatbot_context_playground_router,
)
from v1.routers.layout import router as layout_router
from v1.routers.search import router as search_router
from v1.routers.search_context_playground import router as context_playground_router
from v1.routers.upload import router as upload_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Eager Load: Inisialisasi model embedding saat startup
    get_search_service().warmup()
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(search_router)
app.include_router(auth_router)
app.include_router(layout_router)
app.include_router(chat_router)
app.include_router(chat_admin_router)
app.include_router(context_playground_router)
app.include_router(chatbot_context_playground_router)
app.include_router(upload_router)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def home():
    return {"status": "test doang"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
