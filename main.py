from fastapi import FastAPI
from v1.routers.search import router as search_router

app = FastAPI()
app.include_router(search_router)

@app.get("/")
def home():
    return {"status": "test aja"}