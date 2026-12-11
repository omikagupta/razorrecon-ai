\set ON_ERROR_STOP on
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
