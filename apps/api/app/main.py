from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import engine, get_db, initialize_schema
from app.models import PracticeSession
from app.routers import answers, auth, dashboard, sessions

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_schema(engine)
    yield


app = FastAPI(title="MockMirror API", version="0.1.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default validation detail can echo the submitted password.
    if request.url.path.startswith("/auth/"):
        return JSONResponse({"detail": "请填写有效的邮箱和密码。"}, status_code=422)
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def protect_requests(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        # A custom header forces a CORS preflight, including for multipart uploads.
        origin = request.headers.get("origin")
        if request.headers.get("x-mockmirror") != "1" or (origin and origin not in settings.cors_origins):
            return JSONResponse({"detail": "请求来源未通过验证。"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Content-Type", "X-MockMirror", "Range"],
)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(answers.router)
app.include_router(answers.audio_router)
app.include_router(dashboard.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready", responses={503: {"description": "Database unavailable or schema not ready"}})
def ready(db: Session = Depends(get_db)):
    try:
        # Verify the ownership migration without reading any practice data.
        db.execute(select(PracticeSession.owner_id).limit(0))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database not ready") from None
    return {"status": "ready"}
