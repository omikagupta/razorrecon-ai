\set ON_ERROR_STOP on
\getenv target_db POSTGRES_DB
\getenv migration_pw DB_MIGRATION_PASSWORD
\getenv account_pw DB_ACCOUNT_PASSWORD
\getenv finance_pw DB_FINANCE_PASSWORD
\getenv backup_pw DB_BACKUP_PASSWORD

BEGIN;
SELECT current_database() = :'target_db' AS intended_database \gset
\if :intended_database
\else
DO $$ BEGIN RAISE EXCEPTION 'Connected database does not match POSTGRES_DB'; END $$;
\endif

DO $roles$
DECLARE name text;
BEGIN
    FOREACH name IN ARRAY ARRAY['razorrecon_migrator', 'razorrecon_account',
                                'razorrecon_finance', 'razorrecon_backup', 'razorrecon_workspace']
    LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = name) THEN
            EXECUTE format('CREATE ROLE %I NOINHERIT NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS', name);
        END IF;
        IF EXISTS (SELECT FROM pg_roles WHERE rolname = name
                   AND (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication OR rolinherit))
           OR EXISTS (SELECT FROM pg_auth_members WHERE member = name::regrole
                      AND NOT (name IN ('razorrecon_migrator', 'razorrecon_finance')
                               AND roleid = to_regrole('razorrecon_workspace')
                               AND NOT inherit_option AND set_option
                               AND admin_option = (name = 'razorrecon_migrator'))) THEN
            RAISE EXCEPTION 'Unexpected privileges or memberships for role %', name;
        END IF;
    END LOOP;
END $roles$;

ALTER ROLE razorrecon_migrator LOGIN PASSWORD :'migration_pw';
ALTER ROLE razorrecon_account LOGIN PASSWORD :'account_pw';
ALTER ROLE razorrecon_finance LOGIN PASSWORD :'finance_pw';
ALTER ROLE razorrecon_backup LOGIN PASSWORD :'backup_pw';
ALTER ROLE razorrecon_workspace NOLOGIN;
GRANT razorrecon_workspace TO razorrecon_migrator WITH ADMIN TRUE, INHERIT FALSE, SET TRUE;
GRANT razorrecon_workspace TO razorrecon_finance WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;
REVOKE CONNECT, TEMP ON DATABASE :"target_db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"target_db" TO razorrecon_migrator, razorrecon_account, razorrecon_finance, razorrecon_backup;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO razorrecon_migrator WITH GRANT OPTION;
GRANT USAGE ON SCHEMA public TO razorrecon_account, razorrecon_backup, razorrecon_workspace;
COMMIT;
