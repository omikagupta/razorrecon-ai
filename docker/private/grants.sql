\set ON_ERROR_STOP on
BEGIN;
-- Logical archives omit ACLs. Reapply the narrowly scoped migration grants
-- and function revocations before allowing any runtime connection.
REVOKE ALL ON FUNCTION public.create_personal_workspace(uuid,uuid), public.default_account_workspace(uuid),
    public.organization_identity(bytea), public.organization_read(bytea,text,uuid,bigint),
    public.rotate_workspace_session(bytea,bytea,uuid), public.organization_write(bytea,text,uuid,text,text,bytea),
    public.prevent_last_workspace_owner(), public.enforce_verified_review_actor(), public.enforce_workspace_audit_actor(),
    public.razorrecon_runtime_scope(), public.investigation_actor_matches(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.razorrecon_runtime_scope(), public.investigation_actor_matches(uuid,uuid)
    TO razorrecon_workspace;

GRANT SELECT, INSERT ON merchants, orders, payments, settlements, fees, refunds, adjustments,
    reconciliation_runs, reconciliation_results, exceptions, evidence, investigations, human_reviews,
    audit_logs, financial_imports, financial_import_records, payment_taxes, report_export_events,
    investigation_provider_windows TO razorrecon_workspace;
GRANT USAGE ON SEQUENCE merchants_id_seq, orders_id_seq, payments_id_seq, settlements_id_seq, fees_id_seq,
    refunds_id_seq, adjustments_id_seq, reconciliation_runs_id_seq, reconciliation_results_id_seq,
    exceptions_id_seq, evidence_id_seq, investigations_id_seq, human_reviews_id_seq, audit_logs_id_seq
    TO razorrecon_workspace;
GRANT UPDATE ON reconciliation_runs TO razorrecon_workspace;
REVOKE UPDATE ON exceptions FROM razorrecon_workspace;
GRANT UPDATE (status, resolved_at) ON exceptions TO razorrecon_workspace;
GRANT UPDATE (status, staged, errors, committed_at, committed_by) ON financial_imports TO razorrecon_workspace;
GRANT UPDATE (attempts) ON investigation_provider_windows TO razorrecon_workspace;

GRANT SELECT, INSERT ON account_users TO razorrecon_account;
GRANT UPDATE (password_hash, verified_at) ON account_users TO razorrecon_account;
REVOKE ALL ON organizations, organization_memberships FROM razorrecon_account;
GRANT SELECT, INSERT, DELETE ON account_sessions, account_challenges, account_attempt_windows TO razorrecon_account;
GRANT UPDATE (attempts) ON account_attempt_windows TO razorrecon_account;
GRANT EXECUTE ON FUNCTION public.create_personal_workspace(uuid,uuid), public.default_account_workspace(uuid),
    public.organization_identity(bytea),
    public.organization_read(bytea,text,uuid,bigint),
    public.rotate_workspace_session(bytea,bytea,uuid),
    public.organization_write(bytea,text,uuid,text,text,bytea) TO razorrecon_account;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO razorrecon_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO razorrecon_backup;

DO $backup$
DECLARE tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['merchants', 'orders', 'payments', 'settlements', 'fees', 'refunds',
      'adjustments', 'reconciliation_runs', 'reconciliation_results', 'exceptions', 'evidence',
      'investigations', 'human_reviews', 'audit_logs', 'financial_imports',
      'financial_import_records', 'payment_taxes', 'report_export_events', 'investigation_provider_windows']
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS private_backup_read ON public.%I', tbl);
        EXECUTE format('CREATE POLICY private_backup_read ON public.%I FOR SELECT TO razorrecon_backup USING (true)', tbl);
    END LOOP;
END $backup$;
COMMIT;
