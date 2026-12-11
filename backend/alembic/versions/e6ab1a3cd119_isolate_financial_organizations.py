"""Enforce organization ownership in financial transactions."""

import sqlalchemy as sa
from alembic import op

revision = "e6ab1a3cd119"
down_revision = "c95fbd310108"
DEMO_ID = "00000000-0000-4000-8000-000000000001"
ROLE = "razorrecon_workspace"
KEYS = {
    "merchants": "merchant_id",
    "orders": "order_id",
    "payments": "payment_id",
    "settlements": "settlement_id",
    "fees": "fee_id",
    "refunds": "refund_id",
    "adjustments": "adjustment_id",
    "reconciliation_runs": "run_id",
    "exceptions": "exception_id",
    "investigations": "investigation_id",
}
TABLES = (*KEYS, "reconciliation_results", "evidence", "human_reviews", "audit_logs")
OPTIONAL_PAYMENT_LINKS = ("settlements", "fees", "refunds", "adjustments")
REFERENCES = (
    ("orders", "merchant_id", "merchants", "merchant_id"),
    ("payments", "order_id", "orders", "order_id"),
    ("payments", "merchant_id", "merchants", "merchant_id"),
    ("settlements", "payment_id", "payments", "payment_id"),
    ("settlements", "merchant_id", "merchants", "merchant_id"),
    ("fees", "payment_id", "payments", "payment_id"),
    ("refunds", "payment_id", "payments", "payment_id"),
    ("refunds", "order_id", "orders", "order_id"),
    ("adjustments", "payment_id", "payments", "payment_id"),
    ("reconciliation_results", "run_id", "reconciliation_runs", "run_id"),
    ("reconciliation_results", "transaction_id", "payments", "payment_id"),
    ("exceptions", "transaction_id", "payments", "payment_id"),
    ("audit_logs", "transaction_id", "payments", "payment_id"),
    ("evidence", "exception_id", "exceptions", "exception_id"),
    ("investigations", "exception_id", "exceptions", "exception_id"),
    ("human_reviews", "exception_id", "exceptions", "exception_id"),
)


def upgrade():
    op.execute(f"""
        DO $role$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{ROLE}') THEN
                CREATE ROLE {ROLE} NOLOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;
            END IF;
            IF EXISTS (
                SELECT FROM pg_roles WHERE rolname = '{ROLE}'
                AND (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb
                     OR rolinherit OR rolreplication)
            ) OR EXISTS (
                SELECT FROM pg_auth_members WHERE member = '{ROLE}'::regrole
            ) THEN
                RAISE EXCEPTION 'Unsafe workspace database role';
            END IF;
        END $role$;
        GRANT {ROLE} TO CURRENT_USER;
        GRANT USAGE ON SCHEMA public TO {ROLE};
    """)
    scope = "organization_id = NULLIF(current_setting('razorrecon.organization_id', true), '')::uuid"
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN organization_id DROP DEFAULT")
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {table}_synthetic_only")
        if table in KEYS:
            key = KEYS[table]
            op.create_unique_constraint(f"uq_{table}_organization_key", table, ["organization_id", key])
            op.drop_index(f"ix_{table}_{key}", table_name=table)
        else:
            op.create_index(f"ix_{table}_organization", table, ["organization_id"])
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY organization_scope ON {table} TO {ROLE} USING ({scope}) WITH CHECK ({scope})")
        op.execute(f"GRANT SELECT, INSERT ON {table} TO {ROLE}")
        op.execute(f"GRANT USAGE ON SEQUENCE {table}_id_seq TO {ROLE}")
    op.execute(f"GRANT UPDATE ON exceptions, reconciliation_runs TO {ROLE}")
    for table in OPTIONAL_PAYMENT_LINKS:
        op.alter_column(table, "payment_id", nullable=True)
    for table, column, parent, key in REFERENCES:
        op.create_foreign_key(
            f"fk_{table}_org_{column}", table, parent,
            ["organization_id", column], ["organization_id", key],
            deferrable=True, initially="DEFERRED",
            postgresql_not_valid=column == "payment_id" and table in OPTIONAL_PAYMENT_LINKS,
        )
    op.create_unique_constraint(
        "uq_results_organization_run_payment", "reconciliation_results",
        ["organization_id", "run_id", "transaction_id"],
    )
    op.add_column("reconciliation_results", sa.Column("expected_currency", sa.String(3)))
    op.add_column("reconciliation_results", sa.Column("actual_currency", sa.String(3)))
    op.execute("""
        UPDATE reconciliation_results r SET
            expected_currency = p.currency,
            actual_currency = CASE
                WHEN r.actual_amount IS NULL THEN NULL
                WHEN r.status <> 'CURRENCY_MISMATCH' THEN p.currency
            END
        FROM payments p
        WHERE p.organization_id = r.organization_id AND p.payment_id = r.transaction_id
    """)
    op.execute("""
        CREATE FUNCTION enforce_evidence_source_organization() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, public AS $function$
        DECLARE source_key text;
        DECLARE has_source boolean;
        BEGIN
            source_key := CASE NEW.source_table
                WHEN 'payments' THEN 'payment_id'
                WHEN 'orders' THEN 'order_id'
                WHEN 'settlements' THEN 'settlement_id'
                WHEN 'refunds' THEN 'refund_id'
                WHEN 'fees' THEN 'fee_id'
                WHEN 'adjustments' THEN 'adjustment_id'
            END;
            IF source_key IS NOT NULL THEN
                EXECUTE format(
                    'SELECT EXISTS (SELECT FROM public.%I WHERE organization_id = $1 AND %I = $2)',
                    NEW.source_table, source_key
                ) INTO has_source USING NEW.organization_id, NEW.source_record_id;
            END IF;
            IF has_source IS DISTINCT FROM true THEN
                RAISE EXCEPTION 'Evidence source must exist in the organization' USING ERRCODE = '23503';
            END IF;
            RETURN NEW;
        END $function$;
        CREATE CONSTRAINT TRIGGER evidence_source_organization
        AFTER INSERT OR UPDATE ON evidence
        DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
        EXECUTE FUNCTION enforce_evidence_source_organization();
    """)
    op.execute("""
        CREATE FUNCTION enforce_verified_review_actor() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $function$
        BEGIN
            IF NEW.verified_actor_id IS NOT NULL AND NOT EXISTS (
                SELECT FROM public.organization_memberships
                WHERE organization_id = NEW.organization_id
                AND user_id = NEW.verified_actor_id AND role = 'reviewer'
            ) THEN
                RAISE EXCEPTION 'Verified review actor must belong to the organization'
                    USING ERRCODE = '23503';
            END IF;
            RETURN NEW;
        END $function$;
        REVOKE EXECUTE ON FUNCTION enforce_verified_review_actor() FROM PUBLIC;
        CREATE TRIGGER verified_review_actor_organization
        BEFORE INSERT OR UPDATE OF verified_actor_id, organization_id ON human_reviews
        FOR EACH ROW EXECUTE FUNCTION enforce_verified_review_actor();
        CREATE TRIGGER verified_audit_actor_organization
        BEFORE INSERT OR UPDATE OF verified_actor_id, organization_id ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION enforce_verified_review_actor();
    """)


def downgrade():
    op.execute(f"LOCK TABLE {', '.join(TABLES)} IN ACCESS EXCLUSIVE MODE")
    for table in TABLES:
        op.execute(f"""
            DO $guard$ BEGIN
                IF EXISTS (SELECT FROM {table} WHERE organization_id <> '{DEMO_ID}') THEN
                    RAISE EXCEPTION 'Downgrade refused: non-demo financial rows exist in {table}';
                END IF;
            END $guard$
        """)
    op.execute("""
        DO $guard$ BEGIN
            IF EXISTS (
                SELECT FROM reconciliation_results r
                JOIN payments p ON p.organization_id = r.organization_id AND p.payment_id = r.transaction_id
                WHERE r.expected_currency IS DISTINCT FROM p.currency
                   OR r.actual_currency IS DISTINCT FROM CASE
                       WHEN r.actual_amount IS NOT NULL AND r.status <> 'CURRENCY_MISMATCH' THEN p.currency
                   END
            ) THEN
                RAISE EXCEPTION 'Downgrade refused: reconciliation currency metadata cannot be recovered';
            END IF;
        END $guard$
    """)
    op.execute("DROP TRIGGER evidence_source_organization ON evidence")
    op.execute("DROP FUNCTION enforce_evidence_source_organization()")
    op.execute("DROP TRIGGER verified_review_actor_organization ON human_reviews")
    op.execute("DROP TRIGGER verified_audit_actor_organization ON audit_logs")
    op.execute("DROP FUNCTION enforce_verified_review_actor()")
    for table in OPTIONAL_PAYMENT_LINKS:
        op.alter_column(table, "payment_id", nullable=False)
    op.drop_column("reconciliation_results", "actual_currency")
    op.drop_column("reconciliation_results", "expected_currency")
    op.drop_constraint("uq_results_organization_run_payment", "reconciliation_results", type_="unique")
    for table, column, _, _ in reversed(REFERENCES):
        op.drop_constraint(f"fk_{table}_org_{column}", table, type_="foreignkey")
    for table in reversed(TABLES):
        op.execute(f"DROP POLICY organization_scope ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE SELECT, INSERT, UPDATE ON {table} FROM {ROLE}")
        op.execute(f"REVOKE USAGE ON SEQUENCE {table}_id_seq FROM {ROLE}")
        if table in KEYS:
            key = KEYS[table]
            op.create_index(f"ix_{table}_{key}", table, [key], unique=True)
            op.drop_constraint(f"uq_{table}_organization_key", table, type_="unique")
        else:
            op.drop_index(f"ix_{table}_organization", table_name=table)
        op.execute(f"ALTER TABLE {table} ALTER COLUMN organization_id SET DEFAULT '{DEMO_ID}'")
        op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {table}_synthetic_only CHECK (organization_id = '{DEMO_ID}')")
