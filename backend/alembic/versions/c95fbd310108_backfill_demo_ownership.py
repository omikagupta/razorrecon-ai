"""Assign legacy financial rows to the contained synthetic workspace."""

from alembic import op

revision = "c95fbd310108"
down_revision = "b8e3dc220091"
demo_id = "00000000-0000-4000-8000-000000000001"
tables = (
    "merchants", "orders", "payments", "settlements", "fees", "refunds", "adjustments",
    "reconciliation_runs", "reconciliation_results", "exceptions", "evidence",
    "investigations", "human_reviews", "audit_logs",
)


def upgrade():
    for table in tables:
        # PostgreSQL 16 adds a constant default without rewriting existing rows.
        # Keep the demo-only invariant until all query and write paths are scoped.
        op.execute(f"""
            ALTER TABLE {table}
            ADD COLUMN organization_id UUID NOT NULL DEFAULT '{demo_id}',
            ADD CONSTRAINT {table}_organization_fk FOREIGN KEY (organization_id)
                REFERENCES organizations (id),
            ADD CONSTRAINT {table}_synthetic_only CHECK (organization_id = '{demo_id}')
        """)
    for table in ("human_reviews", "audit_logs"):
        op.execute(f"""
            ALTER TABLE {table} ADD COLUMN verified_actor_id UUID
                REFERENCES account_users (id)
        """)


def downgrade():
    for table in ("human_reviews", "audit_logs"):
        op.drop_column(table, "verified_actor_id")
    for table in reversed(tables):
        op.drop_column(table, "organization_id")
