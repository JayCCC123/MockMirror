import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from limits import RateLimitItemPerMinute
from limits.storage import MemoryStorage
from limits.strategies import FixedWindowRateLimiter
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import LoginSession, User
from app.schemas import Account, Credentials

router = APIRouter(prefix="/auth", tags=["auth"])
SESSION_TTL = timedelta(days=7)
hasher = PasswordHasher()
# Verify against a real hash even when no account matches.
_dummy_hash = hasher.hash(secrets.token_urlsafe(32))
_limiter = FixedWindowRateLimiter(MemoryStorage())


def limit_attempts(request: Request):
    # Per worker. Do not trust a client-supplied X-Forwarded-For header.
    address = request.client.host if request.client else "unknown"
    if not _limiter.hit(RateLimitItemPerMinute(15), address):
        raise HTTPException(429, "尝试次数过多，请稍后再试。")


def cookie_name(request: Request) -> str:
    if request.url.scheme == "http" and request.url.hostname in {"localhost", "127.0.0.1", "::1"}:
        return "mockmirror_session"
    return "__Host-mockmirror_session"


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(cookie_name(request))
    if token:
        user = db.scalar(
            select(User).join(LoginSession).where(
                LoginSession.token_hash == digest(token),
                LoginSession.expires_at > datetime.now(timezone.utc),
            )
        )
        if user:
            return user
    raise HTTPException(401, "请先登录。")


def start_session(db: Session, user: User, request: Request, response: Response) -> User:
    name = cookie_name(request)
    previous = request.cookies.get(name, "")
    now = datetime.now(timezone.utc)
    db.execute(delete(LoginSession).where(
        (LoginSession.token_hash == digest(previous)) | (LoginSession.expires_at <= now)
    ))
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_hash=digest(token), user_id=user.id, expires_at=now + SESSION_TTL))
    db.commit()
    response.set_cookie(
        name, token, max_age=int(SESSION_TTL.total_seconds()), httponly=True,
        secure=name.startswith("__Host-"), samesite="lax", path="/",
    )
    return user


@router.post("/register", status_code=201, response_model=Account, dependencies=[Depends(limit_attempts)])
def register(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    password = payload.password.get_secret_value()
    if not 12 <= len(password) <= 128 or not password.strip():
        raise HTTPException(422, "密码需为 12 到 128 个字符，不能全为空格。")
    user = User(email=payload.email.lower(), password_hash=hasher.hash(password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "该邮箱无法注册，请尝试登录。") from None
    return start_session(db, user, request, response)


@router.post("/login", response_model=Account, dependencies=[Depends(limit_attempts)])
def login(payload: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    password = payload.password.get_secret_value()
    try:
        if len(password) <= 128:
            hasher.verify(user.password_hash if user else _dummy_hash, password)
            if user:
                return start_session(db, user, request, response)
    except VerifyMismatchError:
        pass
    raise HTTPException(401, "邮箱或密码错误。")


@router.get("/me", response_model=Account)
def me(user: User = Depends(current_user)):
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    name = cookie_name(request)
    token = request.cookies.get(name)
    if token:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == digest(token)))
        db.commit()
    response.delete_cookie(name, path="/", secure=name.startswith("__Host-"), httponly=True, samesite="lax")
