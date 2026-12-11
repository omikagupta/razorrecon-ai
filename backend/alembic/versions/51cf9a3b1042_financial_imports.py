"""Persist tenant-scoped import batches and immutable financial provenance."""

from alembic import op

revision = "51cf9a3b1042"
down_revision = "29bdc769e823"

TABLES = ("financial_imports", "financial_import_records", "payment_taxes")


def upgrade():
    op.execute("""
        CREATE TABLE financial_imports (
            organization_id uuid NOT NULL REFERENCES organizations(id),
            id uuid NOT NULL,
            actor_id uuid NOT NULL REFERENCES account_users(id),
            kind varchar(16) NOT NULL,
            fingerprint char(64) NOT NULL,
            source varchar(12) NOT NULL CHECK (source IN ('csv','synthetic')),
            status varchar(12) NOT NULL CHECK (status IN ('ready','invalid','committed')),
            record_count integer NOT NULL CHECK (record_count BETWEEN 0 AND 500),
            errors jsonb NOT NULL,
            staged jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            committed_at timestamptz,
            committed_by uuid REFERENCES account_users(id),
            PRIMARY KEY (organization_id, id),
            UNIQUE (organization_id, kind, fingerprint)
        );
        CREATE INDEX ix_financial_imports_history ON financial_imports
            (organization_id, created_at DESC, id DESC);
        CREATE TABLE financial_import_records (
            organization_id uuid NOT NULL,
            import_id uuid NOT NULL,
            kind varchar(16) NOT NULL,
            business_id varchar(50) NOT NULL,
            PRIMARY KEY (organization_id, kind, business_id),
            FOREIGN KEY (organization_id, import_id) REFERENCES financial_imports(organization_id, id)
        );
        CREATE INDEX ix_financial_import_records_batch ON financial_import_records
            (organization_id, import_id, kind, business_id);
        CREATE TABLE payment_taxes (
            organization_id uuid NOT NULL,
            payment_id varchar(50) NOT NULL,
            amount numeric(18,2) NOT NULL CHECK (amount >= 0),
            PRIMARY KEY (organization_id, payment_id),
            FOREIGN KEY (organization_id, payment_id) REFERENCES payments(organization_id, payment_id)
        );
        CREATE INDEX ix_payments_workspace_date ON payments (organization_id, payment_timestamp DESC, id DESC);
        CREATE INDEX ix_results_workspace_payment_latest ON reconciliation_results (organization_id, transaction_id, id DESC);
        CREATE FUNCTION enforce_workspace_audit_actor() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $function$
        BEGIN
            IF (NEW.action = 'FINANCIAL_IMPORT' OR NEW.verified_actor_id IS NOT NULL) AND NOT EXISTS (
                SELECT FROM public.organization_memberships m
                WHERE m.organization_id = NEW.organization_id AND m.user_id = NEW.verified_actor_id
                  AND (
                    (NEW.action = 'FINANCIAL_IMPORT' AND m.role IN ('owner','admin','analyst'))
                    OR (NEW.action <> 'FINANCIAL_IMPORT' AND m.role = 'reviewer')
                  )
            ) THEN
                RAISE EXCEPTION 'Verified audit actor must have the workspace role for this event'
                    USING ERRCODE = '23503';
            END IF;
            RETURN NEW;
        END $function$;
        REVOKE ALL ON FUNCTION enforce_workspace_audit_actor() FROM PUBLIC;
        DROP TRIGGER verified_audit_actor_organization ON audit_logs;
        CREATE TRIGGER verified_audit_actor_organization
          BEFORE INSERT OR UPDATE OF action, verified_actor_id, organization_id ON audit_logs
          FOR EACH ROW EXECUTE FUNCTION enforce_workspace_audit_actor();
    """)
    for table in ("settlements", "refunds", "fees", "adjustments"):
        op.execute(f"CREATE INDEX ix_{table}_workspace_payment ON {table} (organization_id, payment_id, id DESC)")
    for table in TABLES:
        op.execute(f"""
            ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            CREATE POLICY organization_scope ON {table} TO razorrecon_workspace
              USING (organization_id = NULLIF(current_setting('razorrecon.organization_id', true), '')::uuid)
              WITH CHECK (organization_id = NULLIF(current_setting('razorrecon.organization_id', true), '')::uuid);
            CREATE POLICY live_runtime_session ON {table} AS RESTRICTIVE TO razorrecon_workspace
              USING (session_user <> 'razorrecon_finance' OR organization_id = public.razorrecon_runtime_scope())
              WITH CHECK (session_user <> 'razorrecon_finance' OR organization_id = public.razorrecon_runtime_scope());
            GRANT SELECT, INSERT ON {table} TO razorrecon_workspace;
        """)
    op.execute("GRANT UPDATE (status, staged, errors, committed_at, committed_by) ON financial_imports TO razorrecon_workspace")


def downgrade():
    for table in ("settlements", "refunds", "fees", "adjustments"):
        op.execute(f"DROP INDEX ix_{table}_workspace_payment")
    op.execute("""
        DO $guard$ BEGIN
            IF EXISTS (SELECT 1 FROM financial_imports) THEN
                RAISE EXCEPTION 'Preserve import history. Roll forward or restore to a separate database.';
            END IF;
        END $guard$;
        DROP TRIGGER verified_audit_actor_organization ON audit_logs;
        CREATE TRIGGER verified_audit_actor_organization
          BEFORE INSERT OR UPDATE OF verified_actor_id, organization_id ON audit_logs
          FOR EACH ROW EXECUTE FUNCTION enforce_verified_review_actor();
        DROP FUNCTION enforce_workspace_audit_actor();
        DROP INDEX ix_results_workspace_payment_latest;
        DROP INDEX ix_payments_workspace_date;
        DROP TABLE payment_taxes, financial_import_records, financial_imports;
    """)
