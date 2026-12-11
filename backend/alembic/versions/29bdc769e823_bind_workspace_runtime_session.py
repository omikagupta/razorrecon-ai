"""Bind restricted runtime financial transactions to a live account session."""

from alembic import op

revision = "29bdc769e823"
down_revision = "e6ab1a3cd119"
TABLES = (
    "merchants", "orders", "payments", "settlements", "fees", "refunds", "adjustments",
    "reconciliation_runs", "reconciliation_results", "exceptions", "evidence",
    "investigations", "human_reviews", "audit_logs",
)


def upgrade():
    op.execute("""
        CREATE FUNCTION public.razorrecon_runtime_scope() RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $function$
            SELECT s.organization_id
            FROM public.account_sessions s
            JOIN public.account_users u ON u.id = s.user_id
            JOIN public.organization_memberships m
              ON m.organization_id = s.organization_id AND m.user_id = s.user_id
            WHERE s.token_hash = CASE
                WHEN current_setting('razorrecon.session_digest', true) ~ '^[0-9a-f]{64}$'
                THEN decode(current_setting('razorrecon.session_digest', true), 'hex')
            END
            AND u.verified_at IS NOT NULL AND s.expires_at > statement_timestamp()
        $function$;
        REVOKE ALL ON FUNCTION public.razorrecon_runtime_scope() FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.razorrecon_runtime_scope() TO razorrecon_workspace;
    """)
    for table in TABLES:
        op.execute(f"""
            CREATE POLICY live_runtime_session ON {table} AS RESTRICTIVE TO razorrecon_workspace
            USING (
                session_user <> 'razorrecon_finance'
                OR organization_id = public.razorrecon_runtime_scope()
            )
            WITH CHECK (
                session_user <> 'razorrecon_finance'
                OR organization_id = public.razorrecon_runtime_scope()
            )
        """)


def downgrade():
    for table in TABLES:
        op.execute(f"DROP POLICY live_runtime_session ON {table}")
    op.execute("DROP FUNCTION public.razorrecon_runtime_scope()")
