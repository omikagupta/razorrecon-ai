"""Link new exceptions to exact run results and version investigations."""

from alembic import op

revision = "9adc870bf135"
down_revision = "80ae6dce5041"


def upgrade():
    op.execute("""
        ALTER TABLE exceptions ADD COLUMN source_run_id varchar(100),
            ADD CONSTRAINT fk_exception_source_result FOREIGN KEY (organization_id,source_run_id,transaction_id)
                REFERENCES reconciliation_results (organization_id,run_id,transaction_id)
                DEFERRABLE INITIALLY DEFERRED;
        REVOKE UPDATE ON exceptions FROM razorrecon_workspace;
        GRANT UPDATE (status, resolved_at) ON exceptions TO razorrecon_workspace;
        ALTER TABLE evidence ADD COLUMN snapshot jsonb;
        ALTER TABLE investigations ADD COLUMN context jsonb,
            ADD COLUMN verified_actor_id uuid REFERENCES account_users(id),
            ADD COLUMN dedupe_key varchar(64);
        CREATE UNIQUE INDEX uq_investigation_workspace_retry ON investigations (organization_id,dedupe_key)
            WHERE dedupe_key IS NOT NULL;
        CREATE INDEX ix_investigation_history ON investigations (organization_id,exception_id,id DESC);
        CREATE INDEX ix_workspace_evidence_package ON evidence (organization_id,exception_id,id);
        CREATE FUNCTION public.investigation_actor_matches(workspace uuid, actor uuid)
        RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $fn$
            SELECT EXISTS (
                SELECT FROM public.organization_identity(CASE
                    WHEN current_setting('razorrecon.session_digest',true) ~ '^[0-9a-f]{64}$'
                    THEN decode(current_setting('razorrecon.session_digest',true),'hex') END) i
                WHERE i.actor=$2 AND i.org=$1 AND i.role IN ('owner','admin','analyst')
            )
        $fn$;
        REVOKE ALL ON FUNCTION public.investigation_actor_matches(uuid,uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION public.investigation_actor_matches(uuid,uuid) TO razorrecon_workspace;
        CREATE POLICY verified_investigation_actor ON investigations AS RESTRICTIVE FOR INSERT TO razorrecon_workspace
            WITH CHECK (session_user <> 'razorrecon_finance'
                OR public.investigation_actor_matches(organization_id,verified_actor_id));
        CREATE TABLE investigation_provider_windows (
            organization_id uuid NOT NULL REFERENCES organizations(id),
            hour bigint NOT NULL,
            attempts integer NOT NULL CHECK (attempts BETWEEN 1 AND 5),
            PRIMARY KEY (organization_id,hour)
        );
        ALTER TABLE investigation_provider_windows ENABLE ROW LEVEL SECURITY;
        CREATE POLICY organization_scope ON investigation_provider_windows TO razorrecon_workspace
            USING (organization_id = NULLIF(current_setting('razorrecon.organization_id',true),'')::uuid)
            WITH CHECK (organization_id = NULLIF(current_setting('razorrecon.organization_id',true),'')::uuid);
        CREATE POLICY live_runtime_session ON investigation_provider_windows AS RESTRICTIVE TO razorrecon_workspace
            USING (session_user <> 'razorrecon_finance' OR organization_id = public.razorrecon_runtime_scope())
            WITH CHECK (session_user <> 'razorrecon_finance' OR organization_id = public.razorrecon_runtime_scope());
        GRANT SELECT, INSERT ON investigation_provider_windows TO razorrecon_workspace;
        GRANT UPDATE (attempts) ON investigation_provider_windows TO razorrecon_workspace;
    """)


def downgrade():
    op.execute("""
        LOCK TABLE investigations, exceptions, evidence, investigation_provider_windows IN ACCESS EXCLUSIVE MODE;
        DO $guard$ BEGIN
            IF EXISTS (SELECT FROM investigations WHERE context IS NOT NULL)
                OR EXISTS (SELECT FROM exceptions WHERE source_run_id IS NOT NULL)
                OR EXISTS (SELECT FROM evidence WHERE snapshot IS NOT NULL)
                OR EXISTS (SELECT FROM investigation_provider_windows) THEN
                RAISE EXCEPTION 'Investigation provenance exists. Preserve it and roll forward.';
            END IF;
        END $guard$;
        DROP TABLE investigation_provider_windows;
        DROP POLICY verified_investigation_actor ON investigations;
        DROP FUNCTION public.investigation_actor_matches(uuid,uuid);
        DROP INDEX ix_workspace_evidence_package;
        DROP INDEX ix_investigation_history;
        DROP INDEX uq_investigation_workspace_retry;
        ALTER TABLE investigations DROP COLUMN context, DROP COLUMN verified_actor_id, DROP COLUMN dedupe_key;
        ALTER TABLE evidence DROP COLUMN snapshot;
        ALTER TABLE exceptions DROP CONSTRAINT fk_exception_source_result, DROP COLUMN source_run_id;
        REVOKE UPDATE (status, resolved_at) ON exceptions FROM razorrecon_workspace;
        GRANT UPDATE ON exceptions TO razorrecon_workspace;
    """)
