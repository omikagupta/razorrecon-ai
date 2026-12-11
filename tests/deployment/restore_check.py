import os

from sqlalchemy import create_engine, text

FINANCIAL = (
    "merchants", "orders", "payments", "settlements", "fees", "refunds", "adjustments",
    "reconciliation_runs", "reconciliation_results", "exceptions", "evidence",
    "investigations", "human_reviews", "audit_logs", "financial_imports", "financial_import_records",
    "payment_taxes", "report_export_events", "investigation_provider_windows",
)
IDENTITY = ("organizations", "account_users", "organization_memberships", "account_sessions",
            "account_challenges", "account_attempt_windows", "organization_invitations", "organization_events")


def fingerprints(dsn):
    engine = create_engine(dsn, hide_parameters=True)
    with engine.connect() as db:
        ownership = db.execute(text("""
            SELECT count(DISTINCT organization_id) FROM merchants
        """)).scalar_one()
        assert ownership >= 2
        finance_rows = db.execute(text("SELECT count(*) FROM reconciliation_results")).scalar_one()
        assert finance_rows >= 1
        accounts = db.execute(text("SELECT count(*) FROM account_users WHERE verified_at IS NOT NULL")).scalar_one()
        assert accounts >= 1
        rls = db.execute(text("""
            SELECT count(DISTINCT tablename) FROM pg_policies
            WHERE policyname = 'live_runtime_session' AND schemaname = 'public'
        """)).scalar_one()
        assert rls == len(FINANCIAL)
        assert db.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "9adc870bf135"
        assert db.execute(text("SELECT count(*) FROM investigations WHERE verified_actor_id IS NOT NULL AND context IS NOT NULL")).scalar_one() >= 1
        assert db.execute(text("SELECT count(*) FROM organization_invitations WHERE state='accepted'")).scalar_one() >= 1
        assert db.execute(text("SELECT count(*) FROM organization_events WHERE action='WORKSPACE_SWITCHED'")).scalar_one() >= 1
        assert db.execute(text("SELECT count(*) FROM report_export_events")).scalar_one() >= 1
        assert db.execute(text("SELECT count(*) FROM financial_import_records")).scalar_one() >= 240
        assert db.execute(text("SELECT count(*) FROM payment_taxes")).scalar_one() >= 1
        return {
            table: db.execute(text(f"""
                SELECT count(*), md5(string_agg(to_jsonb(row)::text, chr(10) ORDER BY to_jsonb(row)::text))
                FROM {table} AS row
            """)).one()
            for table in (*FINANCIAL, *IDENTITY, "alembic_version")
        }


if __name__ == "__main__":
    original = fingerprints(os.environ["VERIFY_MIGRATION_DSN"])
    restored = fingerprints(os.environ["VERIFY_RESTORE_DSN"])
    assert restored == original, [table for table in original if original[table] != restored[table]]
    print(f"PASS: encrypted restore matched {len(original)} table fingerprints, two organizations and the migrated schema")
    privilege_queries = (
        """SELECT table_name, grantee, privilege_type FROM information_schema.role_table_grants
           WHERE table_schema = 'public' AND grantee IN ('razorrecon_workspace','razorrecon_account')""",
        """SELECT table_name, column_name, grantee, privilege_type FROM information_schema.role_column_grants
           WHERE table_schema = 'public' AND grantee IN ('razorrecon_workspace','razorrecon_account')""",
        """SELECT object_name, grantee, privilege_type FROM information_schema.usage_privileges
           WHERE object_schema = 'public' AND grantee = 'razorrecon_workspace'""",
        """SELECT routine_name, grantee, privilege_type FROM information_schema.routine_privileges
           WHERE routine_schema = 'public' AND grantee IN ('PUBLIC','razorrecon_workspace','razorrecon_account')""",
    )
    source = create_engine(os.environ["VERIFY_MIGRATION_DSN"], hide_parameters=True)
    recovery = create_engine(os.environ["VERIFY_RESTORE_DSN"], hide_parameters=True)
    with source.connect() as before, recovery.connect() as after:
        for query in privilege_queries:
            assert set(before.execute(text(query))) == set(after.execute(text(query))), "Restore ACL mismatch."
    print("PASS: restore preserved runtime grants and function restrictions")
