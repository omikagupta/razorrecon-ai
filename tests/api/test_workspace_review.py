from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.v1.accounts import cookie_name, digest, dummy_password_hash
from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app


def test_production_review_permission_scope_attribution_and_lock(monkeypatch):
    origin = "https://recon.example.org"
    monkeypatch.setattr(settings, "account_origin", origin)
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "enable_synthetic_demo_api", True)

    def create_session(db, organization, role):
        actor, token = uuid4(), token_urlsafe(32)
        db.execute(text("""
            INSERT INTO account_users (id, email, password_hash, verified_at)
            VALUES (:id, :email, :hash, CURRENT_TIMESTAMP)
        """), {"id": actor, "email": f"{actor}@example.org", "hash": dummy_password_hash})
        db.execute(text("""
            INSERT INTO organization_memberships (organization_id, user_id, role)
            VALUES (:organization, :id, :role)
        """), {"organization": organization, "id": actor, "role": role})
        db.execute(text("""
            INSERT INTO account_sessions (token_hash, organization_id, user_id, expires_at)
            VALUES (:token, :organization, :id, CURRENT_TIMESTAMP + INTERVAL '20 minutes')
        """), {"token": digest(token), "organization": organization, "id": actor})
        return actor, token

    with SessionLocal.begin() as db:
        row = db.execute(text("""
            SELECT exception_id, organization_id, transaction_id FROM exceptions WHERE status = 'OPEN' LIMIT 1
        """)).mappings().one()
        other_org = uuid4()
        db.execute(text("INSERT INTO organizations (id, name) VALUES (:id, 'Foreign workspace')"), {"id": other_org})
        _, auditor = create_session(db, row["organization_id"], "auditor")
        _, foreign = create_session(db, other_org, "reviewer")
        actor, reviewer = create_session(db, row["organization_id"], "reviewer")

    exception_id = row["exception_id"]

    def submit(token=None, *, object_id=exception_id, action="APPROVE", **extras):
        headers = {"Origin": origin}
        if token:
            headers["Cookie"] = f"{cookie_name()}={token}"
        with TestClient(app, base_url=origin) as client:
            return client.post(
                f"/api/v1/workspace/exceptions/{object_id}/review", headers=headers,
                json={"action": action, "reason": "Synthetic operations review", **extras},
            )

    assert submit().status_code == 401
    assert submit(auditor).status_code == 403
    foreign_result = submit(foreign)
    assert foreign_result.status_code == 404
    unknown_result = submit(foreign, object_id="unknown")
    assert unknown_result.status_code == 404
    assert foreign_result.json()["message"] == unknown_result.json()["message"]
    assert submit(reviewer, reviewer="spoofed").status_code == 422

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda action: submit(reviewer, action=action), ("APPROVE", "ESCALATE")))
    assert sorted(response.status_code for response in responses) == [200, 409]
    success = next(response.json() for response in responses if response.status_code == 200)
    assert success["actor_id"] == str(actor)
    with SessionLocal() as db:
        review_actor = db.execute(text("""
            SELECT verified_actor_id FROM human_reviews WHERE exception_id = :id AND verified_actor_id = :actor
        """), {"id": exception_id, "actor": actor}).scalar_one()
        audit = db.execute(text("""
            SELECT verified_actor_id, previous_state, new_state FROM audit_logs
            WHERE transaction_id = :id AND verified_actor_id = :actor
        """), {"id": row["transaction_id"], "actor": actor}).one()
        assert review_actor == actor
        assert audit == (actor, "OPEN", success["new_state"])
