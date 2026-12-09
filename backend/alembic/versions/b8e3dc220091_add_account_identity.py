"""Add account identity, memberships and revocable sessions."""

from alembic import op

revision = "b8e3dc220091"
down_revision = "d7e4a1b9c2f0"


def upgrade():
    op.execute("""
        CREATE TABLE organizations (
            id UUID PRIMARY KEY,
            name VARCHAR(160) NOT NULL
        )
    """)
    op.execute("""
        INSERT INTO organizations (id, name)
        VALUES ('00000000-0000-4000-8000-000000000001', 'RazorRecon Synthetic Demo')
    """)
    op.execute("""
        CREATE TABLE account_users (
            id UUID PRIMARY KEY,
            email VARCHAR(254) NOT NULL UNIQUE,
            password_hash TEXT,
            verified_at TIMESTAMPTZ,
            CHECK ((verified_at IS NULL) = (password_hash IS NULL))
        )
    """)
    op.execute("""
        CREATE TABLE organization_memberships (
            organization_id UUID REFERENCES organizations (id),
            user_id UUID REFERENCES account_users (id),
            role VARCHAR(16) NOT NULL CHECK (role IN ('owner', 'admin', 'analyst', 'reviewer', 'auditor')),
            PRIMARY KEY (organization_id, user_id)
        )
    """)
    op.execute("""
        CREATE TABLE account_sessions (
            token_hash BYTEA PRIMARY KEY,
            user_id UUID NOT NULL,
            organization_id UUID NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            FOREIGN KEY (organization_id, user_id)
                REFERENCES organization_memberships (organization_id, user_id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX account_sessions_user_idx ON account_sessions (user_id)")
    op.execute("CREATE INDEX account_sessions_expiry_idx ON account_sessions (expires_at)")
    op.execute("""
        CREATE TABLE account_challenges (
            token_hash BYTEA PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES account_users (id) ON DELETE CASCADE,
            purpose VARCHAR(8) NOT NULL CHECK (purpose IN ('verify', 'reset')),
            expires_at TIMESTAMPTZ NOT NULL
        )
    """)
    op.execute("CREATE INDEX account_challenges_user_idx ON account_challenges (user_id)")
    op.execute("CREATE INDEX account_challenges_expiry_idx ON account_challenges (expires_at)")
    op.execute("""
        CREATE TABLE account_attempt_windows (
            subject_hash BYTEA NOT NULL,
            window_start BIGINT NOT NULL,
            attempts INTEGER NOT NULL CHECK (attempts > 0),
            PRIMARY KEY (subject_hash, window_start)
        )
    """)
    op.execute("CREATE INDEX account_attempt_windows_start_idx ON account_attempt_windows (window_start)")


def downgrade():
    for table in (
        "account_attempt_windows", "account_challenges", "account_sessions",
        "organization_memberships", "account_users", "organizations",
    ):
        op.drop_table(table)
