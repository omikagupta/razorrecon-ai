"""Run against a disposable database seeded at the original financial revision."""

import hashlib
import secrets
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db.session import engine

TABLES = (
    "merchants", "orders", "payments", "settlements", "fees", "refunds", "adjustments",
    "reconciliation_runs", "reconciliation_results", "exceptions", "evidence",
    "investigations", "human_reviews", "audit_logs",
)
ACCOUNT_REVISION = "c95fbd310108"


def financial_fingerprints():
    with engine.connect() as connection:
        return {
            table: connection.execute(text(f"""
                SELECT count(*), md5(string_agg(
                    (to_jsonb(row) - 'expected_currency' - 'actual_currency'
                    {legacy_projection.get(table, "")})::text,
                    E'\n' ORDER BY id))
                FROM {table} AS row
            """)).one()
            for table in TABLES
        }


legacy_projection = {
    "exceptions": "- 'source_run_id'",
    "evidence": "- 'snapshot'",
    "investigations": "- 'context' - 'dedupe_key' - 'verified_actor_id'",
}


def verify_no_invented_provenance():
    with engine.connect() as connection:
        for table, fields in (
            ("exceptions", ("source_run_id",)),
            ("evidence", ("snapshot",)),
            ("investigations", ("context", "dedupe_key", "verified_actor_id")),
        ):
            condition = " OR ".join(f"{field} IS NOT NULL" for field in fields)
            assert not connection.execute(text(f"SELECT EXISTS (SELECT FROM {table} WHERE {condition})")).scalar_one()


def run():
    config = Config("backend/alembic.ini")
    command.upgrade(config, ACCOUNT_REVISION)
    before = financial_fingerprints()
    organization, actor = uuid4(), uuid4()
    session_hash = hashlib.sha256(secrets.token_bytes(32)).digest()
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO organizations (id, name) VALUES (:id, 'Rollback fixture')"),
                           {"id": organization})
        connection.execute(text("INSERT INTO account_users (id, email) VALUES (:id, :email)"),
                           {"id": actor, "email": f"{actor}@example.org"})
        connection.execute(text("""
            INSERT INTO organization_memberships (organization_id, user_id, role)
            VALUES (:organization, :actor, 'owner')
        """), {"organization": organization, "actor": actor})
        connection.execute(text("""
            INSERT INTO account_sessions (token_hash, organization_id, user_id, expires_at)
            VALUES (:token, :organization, :actor, CURRENT_TIMESTAMP + INTERVAL '15 minutes')
        """), {"token": session_hash, "organization": organization, "actor": actor})

    command.upgrade(config, "head")
    assert financial_fingerprints() == before, "Upgrade changed historical financial data."
    verify_no_invented_provenance()
    command.downgrade(config, ACCOUNT_REVISION)
    assert financial_fingerprints() == before, "Downgrade changed historical financial data."
    command.upgrade(config, "head")
    with engine.connect() as connection:
        saved = connection.execute(text("""
            SELECT organization_id, user_id FROM account_sessions WHERE token_hash = :token
        """), {"token": session_hash}).one()
        assert saved == (organization, actor), "The migration round trip changed account state."
    print("Legacy financial fingerprints and account session preserved across the migration round trip.")


if __name__ == "__main__":
    run()
