"""Add append-only export events to the verified financial workspace."""

from alembic import op

revision = "67d401a2c335"
down_revision = "51cf9a3b1042"


def upgrade():
    op.execute("""
        CREATE TABLE report_export_events (
            organization_id uuid NOT NULL REFERENCES organizations(id),
            id uuid PRIMARY KEY,
            actor_id uuid NOT NULL REFERENCES account_users(id),
            report_type varchar(20) NOT NULL CHECK (report_type IN ('overview','transactions')),
            filters jsonb NOT NULL,
            outcome varchar(12) NOT NULL CHECK (outcome IN ('generated','limit')),
            row_count integer NOT NULL CHECK (row_count BETWEEN 0 AND 1001),
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_report_export_events_workspace_time
            ON report_export_events (organization_id, created_at DESC, id DESC);
        CREATE INDEX ix_audit_logs_workspace_time ON audit_logs (organization_id, created_at DESC, id DESC);
        CREATE INDEX ix_human_reviews_workspace_time ON human_reviews (organization_id, created_at DESC, id DESC);
        ALTER TABLE report_export_events ENABLE ROW LEVEL SECURITY;
        CREATE POLICY organization_scope ON report_export_events TO razorrecon_workspace
          USING (organization_id = NULLIF(current_setting('razorrecon.organization_id',true),'')::uuid)
          WITH CHECK (organization_id = NULLIF(current_setting('razorrecon.organization_id',true),'')::uuid);
        CREATE POLICY live_runtime_session ON report_export_events AS RESTRICTIVE TO razorrecon_workspace
          USING (session_user <> 'razorrecon_finance' OR organization_id = public.razorrecon_runtime_scope())
          WITH CHECK (session_user <> 'razorrecon_finance' OR organization_id = public.razorrecon_runtime_scope());
        GRANT SELECT, INSERT ON report_export_events TO razorrecon_workspace;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE report_export_events IN ACCESS EXCLUSIVE MODE;
        DO $guard$ BEGIN
            IF EXISTS (SELECT FROM report_export_events) THEN
                RAISE EXCEPTION 'Export audit history exists. Preserve it and roll forward.';
            END IF;
        END $guard$;
        DROP TABLE report_export_events;
        DROP INDEX ix_audit_logs_workspace_time;
        DROP INDEX ix_human_reviews_workspace_time;
    """)
