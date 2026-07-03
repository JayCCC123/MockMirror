from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import Base, engine
from app.routers import answers, dashboard, sessions

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MVP: create tables directly. Swap for Alembic migrations once schema stabilizes.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="MockMirror API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sessions.router)
app.include_router(answers.router)
app.include_router(answers.audio_router)
app.include_router(dashboard.router)


@app.get("/health")
def health():
    return {"status": "ok"}
