"""Browser account lifecycle backed by PostgreSQL."""

import logging
import secrets
import smtplib
import ssl
import time
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from hashlib import sha256
from typing import Annotated
from urllib.parse import urlsplit
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, StringConstraints
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal

router = APIRouter(prefix="/api/v1/accounts", tags=["Accounts"])
logger = logging.getLogger(__name__)
hasher = PasswordHasher()
dummy_password_hash = hasher.hash(secrets.token_urlsafe(32))
session_seconds = 8 * 60 * 60
token_pattern = r"^[A-Za-z0-9_-]{43}$"

Password = Annotated[str, StringConstraints(min_length=15, max_length=128)]
ChallengeToken = Annotated[str, StringConstraints(pattern=token_pattern)]


class EmailRequest(BaseModel):
    email: EmailStr


class SignIn(EmailRequest):
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class CompleteChallenge(BaseModel):
    token: ChallengeToken
    password: Password


def account_db():
    with SessionLocal() as db:
        yield db


Database = Annotated[Session, Depends(account_db)]


def require_account_origin(request: Request):
    origin = settings.account_origin
    parsed = urlsplit(origin)
    if not parsed.hostname or (
        parsed.scheme != "https"
        and (settings.app_env == "production" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"})
    ):
        raise HTTPException(503, "Account access is unavailable.")
    if request.headers.get("origin") != origin:
        raise HTTPException(403, "The request origin is not allowed.")


origin_check = [Depends(require_account_origin)]


def digest(value: str) -> bytes:
    return sha256(value.encode("utf-8")).digest()


def cookie_name() -> str:
    if settings.account_origin.startswith("https://"):
        return "__Host-razorrecon_session"
    return "razorrecon_session"


def session_token(request: Request) -> bytes:
    value = request.cookies.get(cookie_name(), "")
    if len(value) != 43 or not value.isascii():
        raise HTTPException(401, "Sign in to continue.")
    return digest(value)


def rate_limit(db: Session, request: Request, action: str, email: str | None = None):
    # The HTTP edge must supply a trustworthy client IP. Forwarded headers
    # are handled by the server, never parsed directly from the request here.
    host = request.client.host if request.client else "unknown"
    window = int(time.time()) // 600
    limits = [(f"{action}:address:{host}", 20)]
    if email:
        limits.append((f"{action}:account:{email}", 5))
    db.execute(text("DELETE FROM account_attempt_windows WHERE window_start < :old"), {"old": window - 1})
    blocked = False
    for subject, maximum in limits:
        attempts = db.execute(text("""
            INSERT INTO account_attempt_windows (subject_hash, window_start, attempts)
            VALUES (:subject, :window, 1)
            ON CONFLICT (subject_hash, window_start) DO UPDATE
            SET attempts = LEAST(account_attempt_windows.attempts + 1, 100)
            RETURNING attempts
        """), {"subject": digest(subject), "window": window}).scalar_one()
        blocked |= attempts > maximum
    db.commit()
    if blocked:
        raise HTTPException(429, "Try again later.", headers={"Retry-After": "600"})


def deliver_challenge(email: str, path: str, token: str):
    accepted = False
    try:
        message = EmailMessage()
        message["From"] = settings.account_smtp_from
        message["To"] = email
        message["Subject"] = "RazorRecon account request"
        message.set_content(
            f"Continue your request at {settings.account_origin}/{path}#token={token}\n"
            "If you did not request this email, you can ignore it."
        )
        context = ssl.create_default_context(cafile=settings.account_smtp_ca_file or None)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        host, port = settings.account_smtp_host, settings.account_smtp_port
        starttls = settings.account_smtp_security == "starttls"
        transport = (smtplib.SMTP(host, port, timeout=5) if starttls
                     else smtplib.SMTP_SSL(host, port, timeout=5, context=context))
        with transport as mail:
            if starttls:
                mail.starttls(context=context)
            if settings.account_smtp_user:
                mail.login(settings.account_smtp_user, settings.account_smtp_password.get_secret_value())
            accepted = not mail.send_message(message)
    except (OSError, ValueError):
        # A failed QUIT after DATA acceptance does not undo relay acceptance.
        pass
    if accepted:
        logger.info("account_email_smtp_accepted")
    else:
        logger.warning("account_email_delivery_failed")


def send_challenge(db, request, background, email, purpose):
    if not settings.account_smtp_host or not settings.account_smtp_from:
        raise HTTPException(503, "Account email delivery is unavailable.")
    email = email.casefold()
    rate_limit(db, request, purpose, email)
    if purpose == "verify":
        db.execute(text("""
            INSERT INTO account_users (id, email) VALUES (:id, :email)
            ON CONFLICT (email) DO NOTHING
        """), {"id": uuid4(), "email": email})
    user = db.execute(text("""
        SELECT id, verified_at FROM account_users WHERE email = :email FOR UPDATE
    """), {"email": email}).mappings().first()
    if user and (user["verified_at"] is None) == (purpose == "verify"):
        db.execute(text("DELETE FROM account_challenges WHERE expires_at <= CURRENT_TIMESTAMP"))
        token = secrets.token_urlsafe(32)
        db.execute(text("""
            INSERT INTO account_challenges (token_hash, user_id, purpose, expires_at)
            VALUES (:token, :user_id, :purpose, :expires_at)
        """), {
            "token": digest(token), "user_id": user["id"], "purpose": purpose,
            "expires_at": datetime.now(UTC) + timedelta(minutes=30),
        })
        path = "verify-email" if purpose == "verify" else "reset-password"
        background.add_task(deliver_challenge, email, path, token)
    db.commit()
    return {"message": "If the address is eligible, you will receive an email with next steps."}


@router.post("/register", status_code=202, dependencies=origin_check)
def register(data: EmailRequest, request: Request, background: BackgroundTasks, db: Database):
    return send_challenge(db, request, background, data.email, "verify")


@router.post("/forgot-password", status_code=202, dependencies=origin_check)
def forgot_password(data: EmailRequest, request: Request, background: BackgroundTasks, db: Database):
    return send_challenge(db, request, background, data.email, "reset")


def complete_challenge(db, request, data, purpose):
    rate_limit(db, request, f"complete-{purpose}")
    params = {"token": digest(data.token), "purpose": purpose}
    user_id = db.execute(text("""
        SELECT u.id FROM account_users u JOIN account_challenges c ON c.user_id = u.id
        WHERE c.token_hash = :token AND c.purpose = :purpose AND c.expires_at > clock_timestamp()
        FOR UPDATE OF u
    """), params).scalar_one_or_none()
    if user_id is None or not db.execute(text("""
        DELETE FROM account_challenges
        WHERE token_hash = :token AND purpose = :purpose AND expires_at > clock_timestamp()
        RETURNING user_id
    """), params).scalar_one_or_none():
        raise HTTPException(400, "This link is invalid or expired.")

    db.execute(text("""
        UPDATE account_users
        SET password_hash = :password_hash, verified_at = COALESCE(verified_at, CURRENT_TIMESTAMP)
        WHERE id = :user_id
    """), {"password_hash": hasher.hash(data.password), "user_id": user_id})
    if purpose == "verify":
        db.execute(text("SELECT public.create_personal_workspace(:user,:workspace)"),
                   {"workspace": uuid4(), "user": user_id})
    db.execute(text("DELETE FROM account_sessions WHERE user_id = :user_id"), {"user_id": user_id})
    db.execute(text("DELETE FROM account_challenges WHERE user_id = :user_id"), {"user_id": user_id})
    db.commit()


@router.post("/verify-email", status_code=204, dependencies=origin_check)
def verify_email(data: CompleteChallenge, request: Request, db: Database):
    complete_challenge(db, request, data, "verify")


@router.post("/reset-password", status_code=204, dependencies=origin_check)
def reset_password(data: CompleteChallenge, request: Request, db: Database):
    complete_challenge(db, request, data, "reset")


@router.post("/login", status_code=204, dependencies=origin_check)
def login(data: SignIn, request: Request, response: Response, db: Database):
    email = data.email.casefold()
    rate_limit(db, request, "login", email)
    user = db.execute(text("""
        SELECT id, password_hash FROM account_users WHERE email = :email FOR UPDATE
    """), {"email": email}).mappings().first()
    password_hash = user["password_hash"] if user else None
    try:
        hasher.verify(password_hash or dummy_password_hash, data.password)
    except VerificationError:
        raise HTTPException(401, "Email or password is invalid.") from None
    if not password_hash:
        raise HTTPException(401, "Email or password is invalid.")
    organization_id = db.execute(text("SELECT public.default_account_workspace(:user_id)"),
                                 {"user_id": user["id"]}).scalar_one()
    if hasher.check_needs_rehash(password_hash):
        db.execute(text("UPDATE account_users SET password_hash = :hash WHERE id = :id"),
                   {"hash": hasher.hash(data.password), "id": user["id"]})
    existing_cookie = request.cookies.get(cookie_name(), "")
    if len(existing_cookie) == 43 and existing_cookie.isascii():
        db.execute(text("DELETE FROM account_sessions WHERE token_hash = :token"), {"token": digest(existing_cookie)})
    db.execute(text("DELETE FROM account_sessions WHERE expires_at <= CURRENT_TIMESTAMP"))
    token = secrets.token_urlsafe(32)
    db.execute(text("""
        INSERT INTO account_sessions (token_hash, user_id, organization_id, expires_at)
        VALUES (:token, :user_id, :organization_id, :expires_at)
    """), {
        "token": digest(token), "user_id": user["id"], "organization_id": organization_id,
        "expires_at": datetime.now(UTC) + timedelta(seconds=session_seconds),
    })
    db.commit()
    set_session_cookie(response, token, session_seconds)


def set_session_cookie(response: Response, token: str, lifetime: int):
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        cookie_name(), token, max_age=lifetime, secure=cookie_name().startswith("__Host-"),
        httponly=True, samesite="lax", path="/",
    )


def require_identity(request: Request, db: Database):
    account = db.execute(text("""
        SELECT actor AS id,email,role,org AS organization_id,organization_name
        FROM public.organization_identity(:token)
    """), {"token": session_token(request)}).mappings().first()
    if account is None:
        raise HTTPException(401, "Sign in to continue.")
    return dict(account)


def require_account(request: Request, db: Database):
    account = require_identity(request, db)
    if account["organization_id"] is None:
        raise HTTPException(403, "Choose an organization before opening its workspace.")
    expected = request.headers.get("x-maritime-workspace")
    if expected and expected != str(account["organization_id"]):
        raise HTTPException(409, {"error": "WORKSPACE_CHANGED", "message": "The active organization changed. Reload this workspace."})
    return account


@router.get("/session")
def current_session(response: Response, account: Annotated[dict, Depends(require_identity)]):
    response.headers["Cache-Control"] = "no-store"
    return account


@router.post("/logout", status_code=204, dependencies=origin_check)
def logout(request: Request, response: Response, db: Database):
    db.execute(text("DELETE FROM account_sessions WHERE token_hash = :token"), {"token": session_token(request)})
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(
        cookie_name(), path="/", secure=cookie_name().startswith("__Host-"),
        httponly=True, samesite="lax",
    )
