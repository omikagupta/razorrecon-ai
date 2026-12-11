"""Add narrowly scoped team and organization lifecycle capabilities."""

from alembic import op

revision = "80ae6dce5041"
down_revision = "67d401a2c335"


def upgrade():
    op.execute("""
        CREATE INDEX ix_memberships_user_org ON organization_memberships (user_id, organization_id);
        ALTER TABLE account_sessions ALTER COLUMN organization_id DROP NOT NULL;
        ALTER TABLE account_sessions ADD CONSTRAINT account_sessions_identity_fk
            FOREIGN KEY (user_id) REFERENCES account_users(id);
        CREATE TABLE organization_invitations (
            id uuid PRIMARY KEY,
            organization_id uuid NOT NULL REFERENCES organizations(id),
            email varchar(254) NOT NULL,
            role varchar(16) NOT NULL CHECK (role IN ('admin','analyst','reviewer','auditor')),
            token_hash bytea NOT NULL UNIQUE CHECK (octet_length(token_hash)=32),
            created_by uuid NOT NULL REFERENCES account_users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            sent_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            resolved_at timestamptz,
            state varchar(12) NOT NULL CHECK (state IN ('pending','accepted','revoked','expired')),
            CHECK ((state='pending') = (resolved_at IS NULL))
        );
        CREATE UNIQUE INDEX uq_workspace_pending_invite
            ON organization_invitations(organization_id,email) WHERE state='pending';
        CREATE INDEX ix_workspace_invitation_page ON organization_invitations (organization_id,id);
        CREATE TABLE organization_events (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            organization_id uuid NOT NULL REFERENCES organizations(id),
            actor_id uuid NOT NULL REFERENCES account_users(id),
            action varchar(32) NOT NULL,
            subject_id uuid NOT NULL,
            old_role varchar(16),
            new_role varchar(16),
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_workspace_event_page ON organization_events (organization_id,id DESC);

        CREATE FUNCTION public.create_personal_workspace(account_id uuid, workspace_id uuid)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $fn$
        BEGIN
            IF NOT EXISTS (SELECT FROM public.account_users WHERE id=account_id AND verified_at IS NOT NULL) THEN
                RAISE EXCEPTION 'A verified account is required' USING ERRCODE='23514';
            END IF;
            INSERT INTO public.organizations(id,name) VALUES (workspace_id,'My workspace');
            INSERT INTO public.organization_memberships(organization_id,user_id,role) VALUES (workspace_id,account_id,'owner');
        END $fn$;
        REVOKE ALL ON FUNCTION public.create_personal_workspace(uuid,uuid) FROM PUBLIC;

        CREATE FUNCTION public.default_account_workspace(account_id uuid)
        RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $fn$
            SELECT m.organization_id FROM public.organization_memberships m
            WHERE m.user_id=account_id ORDER BY m.organization_id LIMIT 1
        $fn$;
        REVOKE ALL ON FUNCTION public.default_account_workspace(uuid) FROM PUBLIC;

        CREATE FUNCTION public.prevent_last_workspace_owner() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $fn$
        BEGIN
            IF TG_OP='UPDATE' THEN
                IF (NEW.organization_id,NEW.user_id) IS DISTINCT FROM (OLD.organization_id,OLD.user_id) THEN
                    RAISE EXCEPTION 'Membership identity is immutable' USING ERRCODE='23514';
                END IF;
                IF NEW.role=OLD.role THEN RETURN NEW; END IF;
            END IF;
            IF OLD.role='owner' THEN
                UPDATE public.organizations SET name=name WHERE id=OLD.organization_id;
                IF NOT EXISTS (SELECT 1 FROM public.organization_memberships
                    WHERE organization_id=OLD.organization_id AND role='owner' AND user_id<>OLD.user_id) THEN
                    RAISE EXCEPTION 'The organization must retain an owner' USING ERRCODE='23514';
                END IF;
            END IF;
            IF TG_OP='DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END $fn$;
        REVOKE ALL ON FUNCTION public.prevent_last_workspace_owner() FROM PUBLIC;
        CREATE TRIGGER preserve_workspace_owner BEFORE UPDATE OR DELETE ON organization_memberships
          FOR EACH ROW EXECUTE FUNCTION public.prevent_last_workspace_owner();

        CREATE FUNCTION public.organization_identity(session_hash bytea)
        RETURNS TABLE(actor uuid, email text, org uuid, role text, expiry timestamptz, organization_name text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $fn$
            SELECT u.id,u.email::text,s.organization_id,m.role::text,s.expires_at,o.name::text
            FROM public.account_sessions s
            JOIN public.account_users u ON u.id=s.user_id
            LEFT JOIN public.organization_memberships m ON m.organization_id=s.organization_id AND m.user_id=s.user_id
            LEFT JOIN public.organizations o ON o.id=s.organization_id
            WHERE s.token_hash=session_hash AND s.expires_at>statement_timestamp() AND u.verified_at IS NOT NULL
              AND (s.organization_id IS NULL OR m.user_id IS NOT NULL)
        $fn$;
        REVOKE ALL ON FUNCTION public.organization_identity(bytea) FROM PUBLIC;

        CREATE FUNCTION public.organization_read(session_hash bytea, view_name text, after_id uuid, before_event bigint)
        RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $fn$
        DECLARE principal record; result jsonb;
        BEGIN
            SELECT * INTO principal FROM public.organization_identity(session_hash);
            IF NOT FOUND THEN RETURN NULL; END IF;
            CASE view_name
            WHEN 'workspaces' THEN
                SELECT COALESCE(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') INTO result FROM (
                    SELECT o.id,o.name,m.role FROM public.organization_memberships m
                    JOIN public.organizations o ON o.id=m.organization_id
                    WHERE m.user_id=principal.actor AND (after_id IS NULL OR o.id>after_id)
                    ORDER BY o.id LIMIT 21
                ) x;
                RETURN jsonb_build_object('active_id',principal.org,'items',result);
            WHEN 'settings' THEN
                IF principal.org IS NULL THEN RETURN jsonb_build_object('error','forbidden'); END IF;
                SELECT jsonb_build_object('id',id,'name',name,'role',principal.role,
                    'can_rename',principal.role='owner') INTO result
                FROM public.organizations WHERE id=principal.org;
                RETURN result;
            WHEN 'members','invitations','events' THEN
                IF principal.role IS NULL OR principal.role NOT IN ('owner','admin') THEN
                    RETURN jsonb_build_object('error','forbidden');
                END IF;
                IF view_name='members' THEN
                    SELECT COALESCE(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') INTO result FROM (
                        SELECT u.id,u.email,m.role,'active' AS status FROM public.organization_memberships m
                        JOIN public.account_users u ON u.id=m.user_id
                        WHERE m.organization_id=principal.org AND (after_id IS NULL OR u.id>after_id)
                        ORDER BY u.id LIMIT 21
                    ) x;
                ELSIF view_name='invitations' THEN
                    SELECT COALESCE(jsonb_agg(to_jsonb(x) ORDER BY x.id),'[]') INTO result FROM (
                        SELECT id,email,role,created_at,sent_at,expires_at,
                            CASE WHEN expires_at<=clock_timestamp() THEN 'expired' ELSE state END AS state
                        FROM public.organization_invitations
                        WHERE organization_id=principal.org AND state='pending' AND (after_id IS NULL OR id>after_id)
                        ORDER BY id LIMIT 21
                    ) x;
                ELSE
                    SELECT COALESCE(jsonb_agg(to_jsonb(x) ORDER BY x.id DESC),'[]') INTO result FROM (
                        SELECT id,actor_id,action,subject_id,old_role,new_role,created_at
                        FROM public.organization_events
                        WHERE organization_id=principal.org AND (before_event IS NULL OR id<before_event)
                        ORDER BY id DESC LIMIT 21
                    ) x;
                END IF;
                RETURN jsonb_build_object('items',result,'role',principal.role,'actor_id',principal.actor);
            ELSE RETURN NULL;
            END CASE;
        END $fn$;
        REVOKE ALL ON FUNCTION public.organization_read(bytea,text,uuid,bigint) FROM PUBLIC;

        CREATE FUNCTION public.rotate_workspace_session(old_hash bytea, new_hash bytea, target uuid)
        RETURNS timestamptz LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $fn$
        DECLARE principal record; saved_expiry timestamptz;
        BEGIN
            SELECT * INTO principal FROM public.organization_identity(old_hash);
            IF NOT FOUND THEN RETURN NULL; END IF;
            PERFORM 1 FROM public.organizations WHERE id=target FOR UPDATE;
            IF NOT EXISTS (SELECT 1 FROM public.organization_memberships
                           WHERE organization_id=target AND user_id=principal.actor) THEN RETURN NULL; END IF;
            DELETE FROM public.account_sessions WHERE token_hash=old_hash AND expires_at>clock_timestamp()
                RETURNING expires_at INTO saved_expiry;
            IF NOT FOUND THEN RETURN NULL; END IF;
            INSERT INTO public.account_sessions(token_hash,user_id,organization_id,expires_at)
                VALUES (new_hash,principal.actor,target,saved_expiry);
            INSERT INTO public.organization_events(organization_id,actor_id,action,subject_id)
                VALUES (target,principal.actor,'WORKSPACE_SWITCHED',target);
            RETURN saved_expiry;
        END $fn$;
        REVOKE ALL ON FUNCTION public.rotate_workspace_session(bytea,bytea,uuid) FROM PUBLIC;
    """)
    op.execute(TEAM_MUTATION)


TEAM_MUTATION = """
    CREATE FUNCTION public.organization_write(session_hash bytea, command text, subject uuid,
        target_role text, target_value text, invitation_hash bytea)
    RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $fn$
    DECLARE principal record; invitation record; target_org uuid; previous_role text;
        event_action text; result jsonb := jsonb_build_object('ok',true);
    BEGIN
        SELECT * INTO principal FROM public.organization_identity(session_hash);
        IF NOT FOUND THEN RETURN jsonb_build_object('error','unauthorized'); END IF;
        target_org := principal.org;
        IF command='accept' THEN
            SELECT organization_id INTO target_org FROM public.organization_invitations WHERE token_hash=invitation_hash;
            IF NOT FOUND THEN RETURN jsonb_build_object('error','invalid_invitation'); END IF;
        END IF;
        PERFORM 1 FROM public.organizations WHERE id=target_org FOR UPDATE;
        SELECT * INTO principal FROM public.organization_identity(session_hash);
        IF NOT FOUND THEN RETURN jsonb_build_object('error','unauthorized'); END IF;
        IF command='accept' THEN
            SELECT * INTO invitation FROM public.organization_invitations WHERE token_hash=invitation_hash;
            IF NOT FOUND OR invitation.organization_id<>target_org OR invitation.state<>'pending'
                OR invitation.expires_at<=clock_timestamp() OR invitation.email<>principal.email THEN
                RETURN jsonb_build_object('error','invalid_invitation');
            END IF;
            INSERT INTO public.organization_memberships(organization_id,user_id,role)
                VALUES (target_org,principal.actor,invitation.role) ON CONFLICT DO NOTHING;
            IF NOT FOUND THEN RETURN jsonb_build_object('error','already_member'); END IF;
            UPDATE public.organization_invitations SET state='accepted',resolved_at=now() WHERE id=invitation.id;
            subject := invitation.id;
            target_role := invitation.role;
            event_action := 'INVITATION_ACCEPTED';
            result := jsonb_build_object('organization_id',target_org);
        ELSIF principal.role IS NULL OR principal.role NOT IN ('owner','admin') THEN
            RETURN jsonb_build_object('error','forbidden');
        ELSIF command='rename' THEN
            IF principal.role<>'owner' THEN RETURN jsonb_build_object('error','forbidden'); END IF;
            IF target_value IS NULL OR char_length(target_value) NOT BETWEEN 2 AND 100
                OR target_value<>btrim(target_value) OR target_value ~ '[[:cntrl:]]' THEN
                RETURN jsonb_build_object('error','invalid_name');
            END IF;
            UPDATE public.organizations SET name=target_value WHERE id=target_org AND name<>target_value;
            IF NOT FOUND THEN RETURN result; END IF;
            subject := target_org;
            event_action := 'ORGANIZATION_RENAMED';
        ELSIF command='invite' THEN
            IF target_role IS NULL OR target_role NOT IN ('admin','analyst','reviewer','auditor')
                OR (principal.role='admin' AND target_role='admin') THEN
                RETURN jsonb_build_object('error','forbidden');
            END IF;
            IF invitation_hash IS NULL OR octet_length(invitation_hash)<>32 OR target_value IS NULL
                OR char_length(target_value)>254 OR target_value<>lower(target_value) THEN
                RETURN jsonb_build_object('error','invalid_invitation');
            END IF;
            UPDATE public.organization_invitations SET state='expired',resolved_at=now()
                WHERE organization_id=target_org AND state='pending' AND email=target_value AND expires_at<=clock_timestamp();
            IF EXISTS (SELECT 1 FROM public.organization_memberships m JOIN public.account_users u ON u.id=m.user_id
                       WHERE m.organization_id=target_org AND u.email=target_value)
                OR EXISTS (SELECT 1 FROM public.organization_invitations
                           WHERE organization_id=target_org AND email=target_value AND state='pending') THEN
                RETURN result;
            END IF;
            IF (SELECT count(*) FROM public.organization_invitations WHERE organization_id=target_org
                AND state='pending' AND expires_at>clock_timestamp())>=100 THEN
                RETURN jsonb_build_object('error','limited');
            END IF;
            INSERT INTO public.organization_invitations(id,organization_id,email,role,token_hash,created_by,expires_at,state)
              VALUES (subject,target_org,target_value,target_role,invitation_hash,principal.actor,now()+interval '48 hours','pending');
            result := jsonb_build_object('deliver_to',target_value);
            event_action := 'INVITATION_CREATED';
        ELSIF command IN ('resend','revoke_invite') THEN
            SELECT * INTO invitation FROM public.organization_invitations
                WHERE id=subject AND organization_id=target_org AND state='pending';
            IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
            IF principal.role='admin' AND invitation.role='admin' THEN RETURN jsonb_build_object('error','forbidden'); END IF;
            target_role := invitation.role;
            IF command='resend' THEN
                IF invitation.sent_at>clock_timestamp()-interval '60 seconds' THEN
                    RETURN jsonb_build_object('error','limited');
                END IF;
                UPDATE public.organization_invitations SET token_hash=invitation_hash,sent_at=now(),
                    expires_at=now()+interval '48 hours' WHERE id=subject;
                result := jsonb_build_object('deliver_to',invitation.email);
                event_action := 'INVITATION_RESENT';
            ELSE
                UPDATE public.organization_invitations SET state='revoked',resolved_at=now() WHERE id=subject;
                event_action := 'INVITATION_REVOKED';
            END IF;
        ELSIF command IN ('role','remove') THEN
            SELECT role INTO previous_role FROM public.organization_memberships
                WHERE organization_id=target_org AND user_id=subject;
            IF NOT FOUND THEN RETURN jsonb_build_object('error','not_found'); END IF;
            IF principal.role='admin' AND (previous_role IN ('owner','admin') OR target_role IN ('owner','admin')) THEN
                RETURN jsonb_build_object('error','forbidden');
            END IF;
            IF target_value IS DISTINCT FROM previous_role THEN
                RETURN jsonb_build_object('error','membership_changed');
            END IF;
            IF command='role' AND previous_role=target_role THEN RETURN result; END IF;
            IF previous_role='owner' AND NOT EXISTS (SELECT 1 FROM public.organization_memberships
                 WHERE organization_id=target_org AND role='owner' AND user_id<>subject) THEN
                RETURN jsonb_build_object('error','last_owner');
            END IF;
            IF command='remove' THEN
                DELETE FROM public.organization_memberships WHERE organization_id=target_org AND user_id=subject;
                event_action := 'MEMBER_REMOVED';
            ELSE
                IF target_role IS NULL OR target_role NOT IN ('owner','admin','analyst','reviewer','auditor') THEN
                    RETURN jsonb_build_object('error','forbidden');
                END IF;
                UPDATE public.organization_memberships SET role=target_role WHERE organization_id=target_org AND user_id=subject;
                DELETE FROM public.account_sessions WHERE organization_id=target_org AND user_id=subject;
                event_action := 'MEMBER_ROLE_CHANGED';
            END IF;
        ELSE
            RETURN jsonb_build_object('error','forbidden');
        END IF;
        INSERT INTO public.organization_events(organization_id,actor_id,action,subject_id,old_role,new_role)
            VALUES (target_org,principal.actor,event_action,subject,previous_role,target_role);
        RETURN result;
    END $fn$;
    REVOKE ALL ON FUNCTION public.organization_write(bytea,text,uuid,text,text,bytea) FROM PUBLIC;
"""


def downgrade():
    op.execute("""
        LOCK TABLE organization_events, organization_invitations, account_sessions IN ACCESS EXCLUSIVE MODE;
        DO $guard$ BEGIN
            IF EXISTS (SELECT FROM organization_events) OR EXISTS (SELECT FROM organization_invitations)
                OR EXISTS (SELECT FROM account_sessions WHERE organization_id IS NULL) THEN
                RAISE EXCEPTION 'Organization lifecycle history exists. Preserve it and roll forward.';
            END IF;
        END $guard$;
        DROP FUNCTION public.organization_write(bytea,text,uuid,text,text,bytea);
        DROP FUNCTION public.rotate_workspace_session(bytea,bytea,uuid);
        DROP FUNCTION public.organization_read(bytea,text,uuid,bigint);
        DROP FUNCTION public.organization_identity(bytea);
        DROP FUNCTION public.create_personal_workspace(uuid,uuid);
        DROP FUNCTION public.default_account_workspace(uuid);
        DROP TRIGGER preserve_workspace_owner ON organization_memberships;
        DROP FUNCTION public.prevent_last_workspace_owner();
        DROP TABLE organization_events, organization_invitations;
        ALTER TABLE account_sessions ALTER COLUMN organization_id SET NOT NULL;
        ALTER TABLE account_sessions DROP CONSTRAINT account_sessions_identity_fk;
        DROP INDEX ix_memberships_user_org;
    """)
