from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db, storage
from app.routers import cameras, incidents, verify, videos
from app.schemas import HealthOut


@asynccontextmanager
async def lifespan(_app: FastAPI):
    storage.ensure_dirs()
    db.init_db()
    yield


app = FastAPI(title="FAI System", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cameras.router)
app.include_router(videos.router)
app.include_router(incidents.router)
app.include_router(verify.router)


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    try:
        db.ping()
        database = "ok"
        status = "ok"
    except Exception:
        database = "unavailable"
        status = "degraded"
    return HealthOut(status=status, database=database)
