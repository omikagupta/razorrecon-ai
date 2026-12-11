from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.v1 import accounts
from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app

origin = "https://recon.example.org"
password = "synthetic test password"


def test_verified_account_lifecycle(monkeypatch):
    monkeypatch.setattr(settings, "account_origin", origin)
    monkeypatch.setattr(settings, "account_smtp_host", "test-smtp")
    monkeypatch.setattr(settings, "account_smtp_from", "sender@example.org")
    delivered = []
    monkeypatch.setattr(accounts, "deliver_challenge", lambda *args: delivered.append(args))
    email = f"{uuid4()}@example.org"
    missing = f"{uuid4()}@example.org"

    with TestClient(app, base_url=origin, headers={"Origin": origin}) as client:
        def post(action, data):
            return client.post(f"/api/v1/accounts/{action}", json=data)

        assert client.get("/api/v1/accounts/session").status_code == 401
        registration = post("register", {"email": email})
        assert registration.status_code == 202
        assert post("login", {"email": email, "password": password}).status_code == 401
        verify_email, path, verification = delivered.pop()
        assert (verify_email, path) == (email, "verify-email")
        assert post("verify-email", {"token": verification, "password": password}).status_code == 204
        assert post("verify-email", {"token": verification, "password": password}).status_code == 400
        duplicate = post("register", {"email": email})
        assert duplicate.status_code == registration.status_code
        assert duplicate.json() == registration.json()
        assert not delivered

        response = post("login", {"email": email, "password": password})
        assert response.status_code == 204
        cookie = response.headers["set-cookie"]
        assert cookie.startswith("__Host-razorrecon_session=")
        for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
            assert attribute in cookie
        token = client.cookies[accounts.cookie_name()]
        session = client.get("/api/v1/accounts/session")
        assert session.status_code == 200
        assert session.json()["role"] == "owner"
        assert session.json()["email"] == email
        assert session.headers["cache-control"] == "no-store"
        csrf = client.post("/api/v1/accounts/logout", headers={"Origin": "https://foreign.example.org"})
        assert csrf.status_code == 403
        assert client.get("/api/v1/accounts/session").status_code == 200

        unknown_reset = post("forgot-password", {"email": missing})
        known_reset = post("forgot-password", {"email": email})
        assert unknown_reset.status_code == known_reset.status_code == 202
        assert unknown_reset.json() == known_reset.json()
        assert len(delivered) == 1
        _, path, reset = delivered.pop()
        assert path == "reset-password"
        assert post("reset-password", {"token": reset, "password": password + " new"}).status_code == 204
        assert client.get("/api/v1/accounts/session").status_code == 401
        assert post("login", {"email": email, "password": password}).status_code == 401
        assert post("login", {"email": email, "password": password + " new"}).status_code == 204

        new_cookie = client.cookies[accounts.cookie_name()]
        assert token != new_cookie
        with SessionLocal.begin() as db:
            db.execute(text("""
                UPDATE account_sessions SET expires_at = clock_timestamp() - INTERVAL '1 minute'
                WHERE token_hash = :token
            """), {"token": accounts.digest(new_cookie)})
        assert client.get("/api/v1/accounts/session").status_code == 401
        assert post("login", {"email": email, "password": password + " new"}).status_code == 204
        assert post("logout", {}).status_code == 204
        assert client.get("/api/v1/accounts/session").status_code == 401
        assert post("login", {"email": email, "password": password + " new"}).status_code == 429


def test_missing_delivery_and_secret_validation(monkeypatch, caplog):
    monkeypatch.setattr(settings, "account_origin", origin)
    monkeypatch.setattr(settings, "account_smtp_host", "")
    secret = "invalid-private-token"
    with TestClient(app, base_url=origin, headers={"Origin": origin}) as client:
        response = client.post("/api/v1/accounts/register", json={"email": "nobody@example.org"})
        assert response.status_code == 503
        response = client.post("/api/v1/accounts/reset-password", json={"token": secret, "password": "a"})
        assert response.status_code == 422
        assert secret not in response.text
        assert secret not in caplog.text


def test_two_demo_review_requests_have_one_winner():
    with SessionLocal() as db:
        exception_id = db.execute(text("""
            SELECT exception_id FROM exceptions WHERE status = 'OPEN' LIMIT 1
        """)).scalar_one()
        before = db.execute(text("""
            SELECT count(*) FROM human_reviews WHERE exception_id = :id
        """), {"id": exception_id}).scalar_one()

    def submit(action):
        with TestClient(app) as client:
            return client.post(f"/api/v1/exceptions/{exception_id}/review", json={
                "reviewer": "concurrency fixture", "action": action, "reason": "Synthetic concurrency check",
            }).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(submit, ("APPROVE", "ESCALATE"))) == [200, 409]

    with SessionLocal() as db:
        after = db.execute(text("""
            SELECT count(*) FROM human_reviews WHERE exception_id = :id
        """), {"id": exception_id}).scalar_one()
        assert after == before + 1
