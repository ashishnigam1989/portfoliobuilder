"""m1 tenancy kernel

Revision ID: 47f444d63aca
Revises: 0001_m0_empty_baseline
Create Date: 2026-12-20 07:20:16.688040
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_m1_tenancy_kernel"
down_revision: str | None = "0001_m0_empty_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UUID_V7 = r"""
CREATE OR REPLACE FUNCTION pb_uuid_v7() RETURNS uuid
LANGUAGE plpgsql VOLATILE AS $$
DECLARE
  unix_ms bytea;
  rnd bytea;
  bytes bytea;
BEGIN
  unix_ms := substring(
    int8send((extract(epoch FROM clock_timestamp()) * 1000)::bigint) FROM 3 FOR 6
  );
  rnd := substring(uuid_send(gen_random_uuid()) FROM 1 FOR 10);
  bytes := unix_ms || rnd;
  bytes := set_byte(bytes, 6, (get_byte(bytes, 6) & 15) | 112);
  bytes := set_byte(bytes, 8, (get_byte(bytes, 8) & 63) | 128);
  RETURN encode(bytes, 'hex')::uuid;
END;
$$;
"""

_RLS_AND_SEED = r"""
CREATE OR REPLACE FUNCTION app_rls_mode() RETURNS text
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT COALESCE(NULLIF(current_setting('app.rls_mode', true), ''), 'NONE');
$$;

CREATE OR REPLACE FUNCTION app_current_workspace_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT NULLIF(current_setting('app.current_workspace_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_current_org_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT NULLIF(current_setting('app.current_org_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_current_user_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT NULLIF(current_setting('app.current_user_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_membership_workspace_ids(p_user_id uuid)
RETURNS SETOF uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT workspace_id FROM workspace_memberships
    WHERE user_id = p_user_id AND status = 'ACTIVE';
$$;

CREATE OR REPLACE FUNCTION app_workspace_slug_exists(p_slug text)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT EXISTS (SELECT 1 FROM workspaces WHERE slug_normalized = p_slug);
$$;

REVOKE ALL ON FUNCTION app_membership_workspace_ids(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION app_workspace_slug_exists(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app_membership_workspace_ids(uuid) TO pb_app_rw;
GRANT EXECUTE ON FUNCTION app_workspace_slug_exists(text) TO pb_app_rw;

CREATE OR REPLACE FUNCTION audit_logs_deny_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'insufficient_privilege' USING ERRCODE = '42501';
END;
$$;

CREATE TRIGGER audit_logs_immutable
BEFORE UPDATE OR DELETE ON audit_logs
FOR EACH ROW EXECUTE FUNCTION audit_logs_deny_mutation();

CREATE OR REPLACE FUNCTION maintain_audit_partitions() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
    month_start timestamptz;
    month_end timestamptz;
    part_name text;
    i int;
BEGIN
    FOR i IN 0..3 LOOP
        month_start := date_trunc('month', timezone('utc', now()) + make_interval(months => i));
        month_end := month_start + interval '1 month';
        part_name := format(
            'audit_logs_y%sm%s', to_char(month_start, 'YYYY'), to_char(month_start, 'MM')
        );
        IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = part_name) THEN
            EXECUTE format(
                'CREATE TABLE %I PARTITION OF audit_logs FOR VALUES FROM (%L) TO (%L)',
                part_name, month_start, month_end
            );
        END IF;
    END LOOP;
END;
$$;

REVOKE ALL ON FUNCTION maintain_audit_partitions() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION maintain_audit_partitions() TO pb_app_rw;

CREATE OR REPLACE FUNCTION app_purge_due_workspaces(cutoff timestamptz)
RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
    affected integer;
BEGIN
    UPDATE users
    SET status = 'PURGED',
        email_normalized = 'deleted-' || id::text || '@purged.invalid',
        email_display = 'deleted@purged.invalid',
        full_name = 'Deleted User',
        deleted_at = now(),
        updated_at = now(),
        version = version + 1
    WHERE status = 'PENDING_DELETION'
      AND deletion_requested_at IS NOT NULL
      AND deletion_requested_at <= cutoff;
    DELETE FROM user_credentials
    WHERE user_id IN (SELECT id FROM users WHERE status = 'PURGED');
    DELETE FROM oauth_accounts
    WHERE user_id IN (SELECT id FROM users WHERE status = 'PURGED');
    UPDATE workspaces
    SET status = 'PURGED',
        display_name = 'Deleted workspace',
        deleted_at = now(),
        updated_at = now(),
        version = version + 1
    WHERE status = 'PENDING_DELETION'
      AND deletion_requested_at IS NOT NULL
      AND deletion_requested_at <= cutoff;
    GET DIAGNOSTICS affected = ROW_COUNT;
    RETURN affected;
END;
$$;

REVOKE ALL ON FUNCTION app_purge_due_workspaces(timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app_purge_due_workspaces(timestamptz) TO pb_app_rw;
SELECT maintain_audit_partitions();
CREATE TABLE IF NOT EXISTS audit_logs_default PARTITION OF audit_logs DEFAULT;

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'workspace_invitations',
        'workspace_export_jobs',
        'professional_profiles',
        'workspace_entitlement_overrides'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', table_name);
        EXECUTE format(
            'CREATE POLICY p_tenant_isolation ON %I FOR ALL TO pb_app_rw '
            'USING (app_rls_mode() = ''TENANT'' AND workspace_id = app_current_workspace_id()) '
            'WITH CHECK (app_rls_mode() = ''TENANT'' AND workspace_id = app_current_workspace_id())',
            table_name
        );
    END LOOP;
END $$;

ALTER TABLE workspace_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace_memberships FORCE ROW LEVEL SECURITY;
CREATE POLICY p_tenant_isolation ON workspace_memberships
    FOR ALL TO pb_app_rw
    USING (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id())
    WITH CHECK (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id());
CREATE POLICY p_membership_self_select ON workspace_memberships
    FOR SELECT TO pb_app_rw
    USING (app_rls_mode() = 'TENANT' AND user_id = app_current_user_id());

ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspaces FORCE ROW LEVEL SECURITY;
CREATE POLICY p_workspaces_member_select ON workspaces
    FOR SELECT TO pb_app_rw
    USING (
        app_rls_mode() = 'TENANT'
        AND id IN (SELECT app_membership_workspace_ids(app_current_user_id()))
    );
CREATE POLICY p_workspaces_insert ON workspaces
    FOR INSERT TO pb_app_rw
    WITH CHECK (
        app_rls_mode() = 'TENANT'
        AND id = app_current_workspace_id()
        AND owner_user_id = app_current_user_id()
    );
CREATE POLICY p_workspaces_update ON workspaces
    FOR UPDATE TO pb_app_rw
    USING (
        app_rls_mode() = 'TENANT'
        AND id = app_current_workspace_id()
        AND id IN (SELECT app_membership_workspace_ids(app_current_user_id()))
    )
    WITH CHECK (
        app_rls_mode() = 'TENANT'
        AND id = app_current_workspace_id()
    );

ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE organizations FORCE ROW LEVEL SECURITY;
CREATE POLICY p_org_scope ON organizations
    FOR ALL TO pb_app_rw
    USING (app_rls_mode() = 'ORG' AND id = app_current_org_id())
    WITH CHECK (app_rls_mode() = 'ORG' AND id = app_current_org_id());

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'organization_memberships',
        'cohorts',
        'cohort_placements',
        'organization_invitations'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', table_name);
        EXECUTE format(
            'CREATE POLICY p_org_scope ON %I FOR ALL TO pb_app_rw '
            'USING (app_rls_mode() = ''ORG'' AND organization_id = app_current_org_id()) '
            'WITH CHECK (app_rls_mode() = ''ORG'' AND organization_id = app_current_org_id())',
            table_name
        );
    END LOOP;
END $$;

ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions FORCE ROW LEVEL SECURITY;
CREATE POLICY p_subscriptions_tenant ON subscriptions
    FOR ALL TO pb_app_rw
    USING (
        app_rls_mode() = 'TENANT'
        AND workspace_id IS NOT NULL
        AND workspace_id = app_current_workspace_id()
    )
    WITH CHECK (
        app_rls_mode() = 'TENANT'
        AND workspace_id IS NOT NULL
        AND workspace_id = app_current_workspace_id()
    );

ALTER TABLE billing_invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing_invoices FORCE ROW LEVEL SECURITY;
CREATE POLICY p_billing_invoices_tenant ON billing_invoices
    FOR ALL TO pb_app_rw
    USING (
        app_rls_mode() = 'TENANT'
        AND workspace_id IS NOT NULL
        AND workspace_id = app_current_workspace_id()
    )
    WITH CHECK (
        app_rls_mode() = 'TENANT'
        AND workspace_id IS NOT NULL
        AND workspace_id = app_current_workspace_id()
    );

ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
CREATE POLICY p_audit_select ON audit_logs
    FOR SELECT TO pb_app_rw
    USING (
        app_rls_mode() = 'TENANT'
        AND workspace_id IS NOT NULL
        AND workspace_id = app_current_workspace_id()
    );
CREATE POLICY p_audit_insert ON audit_logs
    FOR INSERT TO pb_app_rw
    WITH CHECK (
        app_rls_mode() = 'TENANT'
        AND (workspace_id IS NULL OR workspace_id = app_current_workspace_id())
    );

GRANT SELECT, INSERT, UPDATE, DELETE ON
    users, user_credentials, oauth_accounts, auth_sessions, verification_tokens,
    workspaces, workspace_memberships, workspace_invitations, workspace_export_jobs,
    organizations, organization_memberships, cohorts, cohort_placements, organization_invitations,
    professional_profiles,
    billing_plans, plan_entitlements, workspace_entitlement_overrides, subscriptions,
    payment_webhook_events, billing_invoices
TO pb_app_rw;
GRANT SELECT, INSERT ON audit_logs TO pb_app_rw;
REVOKE UPDATE, DELETE, TRUNCATE ON audit_logs FROM pb_app_rw;

GRANT SELECT ON workspaces, audit_logs, billing_plans, plan_entitlements TO pb_support_ro;
REVOKE SELECT ON user_credentials, auth_sessions, verification_tokens, oauth_accounts FROM pb_support_ro;

INSERT INTO billing_plans (
    plan_code, plan_scope, display_name, is_active, is_default_fallback,
    provider_product_mappings_jsonb, metadata_jsonb
) VALUES
    ('DEFAULT_LAUNCH_B2C', 'B2C_WORKSPACE', 'Launch default', true, true,
     '{"schema_version": 1}'::jsonb, '{"schema_version": 1}'::jsonb),
    ('DEFAULT_LAUNCH_B2B', 'B2B_ORGANIZATION', 'Launch default for organizations', true, true,
     '{"schema_version": 1}'::jsonb, '{"schema_version": 1}'::jsonb);

INSERT INTO plan_entitlements (plan_id, capability_key, limit_type)
SELECT plans.id, keys.capability_key, 'UNLIMITED'
FROM billing_plans AS plans
CROSS JOIN (
    VALUES
        ('MAX_PORTFOLIOS'),
        ('MAX_PUBLISHED_PORTFOLIOS'),
        ('CUSTOM_DOMAIN_ENABLED'),
        ('MAX_RESUMES'),
        ('AI_MONTHLY_REQUESTS'),
        ('AI_MONTHLY_TOKENS'),
        ('MEDIA_STORAGE_BYTES')
) AS keys(capability_key)
WHERE plans.plan_code IN ('DEFAULT_LAUNCH_B2C', 'DEFAULT_LAUNCH_B2B');
"""

_DROP_FUNCTIONS = """
DROP FUNCTION IF EXISTS app_purge_due_workspaces(timestamptz);
DROP FUNCTION IF EXISTS maintain_audit_partitions();
DROP FUNCTION IF EXISTS app_workspace_slug_exists(text);
DROP FUNCTION IF EXISTS app_membership_workspace_ids(uuid);
DROP FUNCTION IF EXISTS audit_logs_deny_mutation();
DROP FUNCTION IF EXISTS app_current_user_id();
DROP FUNCTION IF EXISTS app_current_org_id();
DROP FUNCTION IF EXISTS app_current_workspace_id();
DROP FUNCTION IF EXISTS app_rls_mode();
DROP FUNCTION IF EXISTS pb_uuid_v7();
"""


def _execute_script(sql: str) -> None:
    """Run a SQL script. asyncpg rejects multiple commands in one prepared statement."""

    current: list[str] = []
    in_dollar = False
    for line in sql.splitlines():
        if line.count("$$") % 2 == 1:
            in_dollar = not in_dollar
        current.append(line)
        if not in_dollar and line.rstrip().endswith(";"):
            statement = "\n".join(current).strip().rstrip(";").strip()
            current = []
            if statement:
                op.execute(statement)


def upgrade() -> None:
    """Expand: M1 tenancy tables, RLS, and permissive billing seed rows."""

    _execute_script(_UUID_V7)
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table('audit_logs',
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('actor_type', sa.String(length=24), nullable=False),
    sa.Column('actor_user_id', sa.Uuid(), nullable=True),
    sa.Column('actor_role', sa.String(length=32), nullable=True),
    sa.Column('workspace_id', sa.Uuid(), nullable=True),
    sa.Column('organization_id', sa.Uuid(), nullable=True),
    sa.Column('action_key', sa.String(length=80), nullable=False),
    sa.Column('target_entity_type', sa.String(length=40), nullable=False),
    sa.Column('target_entity_id', sa.String(length=128), nullable=False),
    sa.Column('ticket_or_reason_code', sa.String(length=120), nullable=True),
    sa.Column('ip_prefix', sa.String(length=64), nullable=True),
    sa.Column('correlation_id', sa.Uuid(), nullable=False),
    sa.Column('trace_id', sa.CHAR(length=32), nullable=True),
    sa.Column('metadata_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.CheckConstraint("actor_type IN ('USER', 'PLATFORM_ADMIN', 'SUPPORT_ADMIN', 'SYSTEM_WORKER', 'WEBHOOK')", name='ck_audit_logs_actor_type'),
    sa.CheckConstraint("actor_type NOT IN ('PLATFORM_ADMIN', 'SUPPORT_ADMIN') OR (ticket_or_reason_code IS NOT NULL AND char_length(btrim(ticket_or_reason_code)) >= 3)", name='ck_audit_logs_admin_reason'),
    sa.PrimaryKeyConstraint('occurred_at', 'id'),
    postgresql_partition_by='RANGE (occurred_at)'
    )
    op.create_index('ix_audit_logs_actor_cursor', 'audit_logs', ['actor_user_id', 'occurred_at', 'id'], unique=False)
    op.create_index('ix_audit_logs_ws_cursor', 'audit_logs', ['workspace_id', 'occurred_at', 'id'], unique=False)
    op.create_table('billing_plans',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('plan_code', sa.String(length=48), nullable=False),
    sa.Column('plan_scope', sa.String(length=24), nullable=False),
    sa.Column('display_name', sa.String(length=120), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('is_default_fallback', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('provider_product_mappings_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('metadata_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("plan_scope IN ('B2C_WORKSPACE', 'B2B_ORGANIZATION')", name='ck_billing_plans_plan_scope'),
    sa.CheckConstraint('version >= 1', name='ck_billing_plans_version'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('plan_code', name='uq_billing_plans_plan_code')
    )
    op.create_index('uq_billing_plans_default_fallback', 'billing_plans', ['plan_scope'], unique=True, postgresql_where=sa.text('is_default_fallback = true'))
    op.create_table('organizations',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('slug_normalized', sa.String(length=63), nullable=False),
    sa.Column('legal_name', sa.String(length=200), nullable=False),
    sa.Column('display_name', sa.String(length=160), nullable=False),
    sa.Column('org_type', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'ACTIVE'"), nullable=False),
    sa.Column('verified_institutional_domain', sa.String(length=253), nullable=True),
    sa.Column('branding_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('sso_config_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("org_type IN ('UNIVERSITY', 'COLLEGE', 'BOOTCAMP', 'COMPANY', 'AGENCY', 'OTHER')", name='ck_organizations_org_type'),
    sa.CheckConstraint("slug_normalized ~ '^[a-z0-9]([a-z0-9-]{1,61}[a-z0-9])?$'", name='ck_organizations_slug_normalized'),
    sa.CheckConstraint("status IN ('ACTIVE', 'SUSPENDED', 'ARCHIVED')", name='ck_organizations_status'),
    sa.CheckConstraint('version >= 1', name='ck_organizations_version'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug_normalized')
    )
    op.create_table('payment_webhook_events',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('payment_provider', sa.String(length=24), nullable=False),
    sa.Column('provider_event_id', sa.String(length=160), nullable=False),
    sa.Column('event_type', sa.String(length=120), nullable=False),
    sa.Column('provider_created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('signature_verified', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('payload_jsonb', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('processing_status', sa.String(length=28), server_default=sa.text("'RECEIVED'"), nullable=False),
    sa.Column('attempt_count', sa.SmallInteger(), server_default=sa.text('0'), nullable=False),
    sa.Column('error_detail', sa.String(length=500), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("payment_provider IN ('RAZORPAY', 'STRIPE')", name='ck_payment_webhook_events_provider'),
    sa.CheckConstraint("processing_status IN ('RECEIVED', 'PROCESSING', 'PROCESSED', 'IGNORED_STALE', 'FAILED_DEAD_LETTER')", name='ck_payment_webhook_events_status'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('payment_provider', 'provider_event_id', name='uq_payment_webhook_events_provider_event')
    )
    op.create_table('users',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('email_normalized', sa.String(length=320), nullable=False),
    sa.Column('email_display', sa.String(length=320), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('status', sa.String(length=32), server_default=sa.text("'PENDING_VERIFICATION'"), nullable=False),
    sa.Column('platform_role', sa.String(length=32), nullable=True),
    sa.Column('session_epoch', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('last_sign_in_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deletion_requested_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("email_normalized = lower(btrim(email_normalized)) AND position('@' in email_normalized) > 1", name='ck_users_email_normalized'),
    sa.CheckConstraint("platform_role IS NULL OR platform_role IN ('PLATFORM_ADMIN', 'SUPPORT_ADMIN')", name='ck_users_platform_role'),
    sa.CheckConstraint("status IN ('PENDING_VERIFICATION', 'ACTIVE', 'SUSPENDED', 'PENDING_DELETION', 'PURGED')", name='ck_users_status'),
    sa.CheckConstraint('version >= 1', name='ck_users_version'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email_normalized')
    )
    op.create_table('auth_sessions',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('token_sha256', sa.CHAR(length=64), nullable=False),
    sa.Column('session_epoch_snapshot', sa.Integer(), nullable=False),
    sa.Column('csrf_secret_hmac', sa.CHAR(length=64), nullable=False),
    sa.Column('ip_prefix', sa.String(length=64), nullable=True),
    sa.Column('user_agent_summary', sa.String(length=160), nullable=True),
    sa.Column('step_up_verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_active_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoke_reason', sa.String(length=40), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('expires_at > created_at', name='ck_auth_sessions_expires_at'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_sha256')
    )
    op.create_table('cohorts',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('organization_id', sa.Uuid(), nullable=False),
    sa.Column('code', sa.String(length=48), nullable=False),
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('graduation_or_end_date', sa.Date(), nullable=True),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'ACTIVE'"), nullable=False),
    sa.Column('settings_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('UPCOMING', 'ACTIVE', 'GRADUATED', 'ARCHIVED')", name='ck_cohorts_status'),
    sa.CheckConstraint('version >= 1', name='ck_cohorts_version'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('organization_id', 'code', name='uq_cohorts_organization_code'),
    sa.UniqueConstraint('organization_id', 'id', name='uq_cohorts_organization_id_id')
    )
    op.create_table('oauth_accounts',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('provider_subject_id', sa.String(length=255), nullable=False),
    sa.Column('provider_email_normalized', sa.String(length=320), nullable=True),
    sa.Column('organization_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("provider IN ('GOOGLE', 'GITHUB', 'LINKEDIN', 'OIDC_ENTERPRISE', 'SAML_ENTERPRISE')", name='ck_oauth_accounts_provider'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('provider', 'provider_subject_id', name='uq_oauth_accounts_provider_subject')
    )
    op.create_table('organization_memberships',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('organization_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('org_role', sa.String(length=24), nullable=False),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'ACTIVE'"), nullable=False),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("org_role IN ('ORG_ADMIN', 'ORG_REVIEWER', 'ORG_MEMBER')", name='ck_organization_memberships_org_role'),
    sa.CheckConstraint("status IN ('ACTIVE', 'ALUMNI_DETACHED', 'REVOKED')", name='ck_organization_memberships_status'),
    sa.CheckConstraint('version >= 1', name='ck_organization_memberships_version'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('organization_id', 'user_id', name='uq_organization_memberships_org_user')
    )
    op.create_table('plan_entitlements',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('plan_id', sa.Uuid(), nullable=False),
    sa.Column('capability_key', sa.String(length=64), nullable=False),
    sa.Column('limit_type', sa.String(length=24), nullable=False),
    sa.Column('boolean_value', sa.Boolean(), nullable=True),
    sa.Column('integer_value', sa.BigInteger(), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(limit_type = 'BOOLEAN' AND boolean_value IS NOT NULL AND integer_value IS NULL) OR (limit_type = 'INTEGER_CAP' AND integer_value IS NOT NULL AND integer_value >= 0 AND boolean_value IS NULL) OR (limit_type = 'UNLIMITED' AND boolean_value IS NULL AND integer_value IS NULL)", name='ck_plan_entitlements_value'),
    sa.CheckConstraint("limit_type IN ('BOOLEAN', 'INTEGER_CAP', 'UNLIMITED')", name='ck_plan_entitlements_limit_type'),
    sa.CheckConstraint('version >= 1', name='ck_plan_entitlements_version'),
    sa.ForeignKeyConstraint(['plan_id'], ['billing_plans.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('plan_id', 'capability_key', name='uq_plan_entitlements_plan_capability')
    )
    op.create_table('user_credentials',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('password_hash', sa.Text(), nullable=False),
    sa.Column('hash_params_version', sa.SmallInteger(), server_default=sa.text('1'), nullable=False),
    sa.Column('failed_attempt_count', sa.SmallInteger(), server_default=sa.text('0'), nullable=False),
    sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('password_changed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("password_hash LIKE '$argon2id$%'", name='ck_user_credentials_password_hash'),
    sa.CheckConstraint('version >= 1', name='ck_user_credentials_version'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_table('verification_tokens',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('purpose', sa.String(length=32), nullable=False),
    sa.Column('token_sha256', sa.CHAR(length=64), nullable=False),
    sa.Column('target_email_normalized', sa.String(length=320), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("purpose IN ('EMAIL_VERIFY', 'PASSWORD_RESET', 'MAGIC_LINK', 'STEP_UP_CHALLENGE', 'ACCOUNT_DELETE_CONFIRM')", name='ck_verification_tokens_purpose'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_sha256')
    )
    op.create_table('workspaces',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('slug_normalized', sa.String(length=63), nullable=False),
    sa.Column('display_name', sa.String(length=120), nullable=False),
    sa.Column('workspace_kind', sa.String(length=24), server_default=sa.text("'PERSONAL'"), nullable=False),
    sa.Column('owner_user_id', sa.Uuid(), nullable=False),
    sa.Column('sponsoring_org_id', sa.Uuid(), nullable=True),
    sa.Column('status', sa.String(length=32), server_default=sa.text("'ACTIVE'"), nullable=False),
    sa.Column('settings_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('deletion_requested_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("slug_normalized ~ '^[a-z0-9]([a-z0-9-]{1,61}[a-z0-9])?$'", name='ck_workspaces_slug_normalized'),
    sa.CheckConstraint("status IN ('ACTIVE', 'SUSPENDED_ABUSE', 'ARCHIVED', 'PENDING_DELETION', 'PURGED')", name='ck_workspaces_status'),
    sa.CheckConstraint("workspace_kind IN ('PERSONAL', 'ORGANIZATIONAL')", name='ck_workspaces_workspace_kind'),
    sa.CheckConstraint('version >= 1', name='ck_workspaces_version'),
    sa.ForeignKeyConstraint(['owner_user_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['sponsoring_org_id'], ['organizations.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug_normalized')
    )
    op.create_table('cohort_placements',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('organization_id', sa.Uuid(), nullable=False),
    sa.Column('cohort_id', sa.Uuid(), nullable=False),
    sa.Column('member_user_id', sa.Uuid(), nullable=False),
    sa.Column('affiliated_workspace_id', sa.Uuid(), nullable=False),
    sa.Column('assigned_reviewer_user_id', sa.Uuid(), nullable=True),
    sa.Column('readiness_status', sa.String(length=32), server_default=sa.text("'ONBOARDING'"), nullable=False),
    sa.Column('consent_granted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('detached_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("readiness_status IN ('ONBOARDING', 'IN_PROGRESS', 'SUBMITTED_FOR_REVIEW', 'CHANGES_REQUESTED', 'PLACEMENT_READY')", name='ck_cohort_placements_readiness_status'),
    sa.CheckConstraint('version >= 1', name='ck_cohort_placements_version'),
    sa.ForeignKeyConstraint(['affiliated_workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['assigned_reviewer_user_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['member_user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['organization_id', 'cohort_id'], ['cohorts.organization_id', 'cohorts.id'], name='fk_cohort_placements_cohort', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('cohort_id', 'affiliated_workspace_id', name='uq_cohort_placements_cohort_workspace')
    )
    op.create_table('organization_invitations',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('organization_id', sa.Uuid(), nullable=False),
    sa.Column('cohort_id', sa.Uuid(), nullable=True),
    sa.Column('invitee_email_normalized', sa.String(length=320), nullable=False),
    sa.Column('org_role', sa.String(length=24), server_default=sa.text("'ORG_MEMBER'"), nullable=False),
    sa.Column('token_sha256', sa.CHAR(length=64), nullable=False),
    sa.Column('batch_upload_id', sa.Uuid(), nullable=True),
    sa.Column('invited_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'PENDING'"), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("org_role IN ('ORG_ADMIN', 'ORG_REVIEWER', 'ORG_MEMBER')", name='ck_organization_invitations_org_role'),
    sa.CheckConstraint("status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')", name='ck_organization_invitations_status'),
    sa.ForeignKeyConstraint(['invited_by_user_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['organization_id', 'cohort_id'], ['cohorts.organization_id', 'cohorts.id'], name='fk_organization_invitations_cohort', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_sha256')
    )
    op.create_table('professional_profiles',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('is_primary', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('headline', sa.String(length=180), nullable=True),
    sa.Column('career_stage', sa.String(length=32), nullable=True),
    sa.Column('summary_ast', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1, "type": "doc", "content": []}\'::jsonb'), nullable=False),
    sa.Column('location_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('contact_preferences_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('avatar_media_id', sa.Uuid(), nullable=True),
    sa.Column('completeness_score', sa.SmallInteger(), server_default=sa.text('0'), nullable=False),
    sa.Column('completeness_breakdown_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("career_stage IS NULL OR career_stage IN ('STUDENT', 'FRESHER', 'WORKING_PROFESSIONAL', 'DEVELOPER', 'DESIGNER', 'FREELANCER', 'CONSULTANT', 'FOUNDER', 'OTHER')", name='ck_professional_profiles_career_stage'),
    sa.CheckConstraint('char_length(btrim(full_name)) BETWEEN 1 AND 120', name='ck_professional_profiles_full_name'),
    sa.CheckConstraint('completeness_score BETWEEN 0 AND 100', name='ck_professional_profiles_completeness_score'),
    sa.CheckConstraint('version >= 1', name='ck_professional_profiles_version'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'id', name='uq_professional_profiles_workspace_id')
    )
    op.create_index('uq_professional_profiles_primary', 'professional_profiles', ['workspace_id'], unique=True, postgresql_where=sa.text('is_primary = true'))
    op.create_table('subscriptions',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('billing_scope', sa.String(length=24), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=True),
    sa.Column('organization_id', sa.Uuid(), nullable=True),
    sa.Column('plan_id', sa.Uuid(), nullable=False),
    sa.Column('payment_provider', sa.String(length=24), nullable=False),
    sa.Column('provider_customer_id', sa.String(length=128), nullable=True),
    sa.Column('provider_subscription_id', sa.String(length=128), nullable=True),
    sa.Column('currency_code', sa.CHAR(length=3), server_default=sa.text("'INR'"), nullable=False),
    sa.Column('billing_country_code', sa.CHAR(length=2), server_default=sa.text("'IN'"), nullable=False),
    sa.Column('seat_quantity', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('tax_identifier_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('current_period_start', sa.DateTime(timezone=True), nullable=True),
    sa.Column('current_period_end', sa.DateTime(timezone=True), nullable=True),
    sa.Column('grace_period_ends_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cancel_at_period_end', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('last_provider_event_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(billing_scope = 'WORKSPACE' AND workspace_id IS NOT NULL AND organization_id IS NULL) OR (billing_scope = 'ORGANIZATION' AND organization_id IS NOT NULL AND workspace_id IS NULL)", name='ck_subscriptions_scope'),
    sa.CheckConstraint("payment_provider IN ('RAZORPAY', 'STRIPE', 'INTERNAL_DEFAULT', 'MANUAL_INVOICE')", name='ck_subscriptions_payment_provider'),
    sa.CheckConstraint("status IN ('TRIALING', 'ACTIVE', 'PAST_DUE', 'GRACE_PERIOD', 'CANCELED', 'EXPIRED')", name='ck_subscriptions_status'),
    sa.CheckConstraint('version >= 1', name='ck_subscriptions_version'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['plan_id'], ['billing_plans.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('workspace_entitlement_overrides',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('capability_key', sa.String(length=64), nullable=False),
    sa.Column('limit_type', sa.String(length=24), nullable=False),
    sa.Column('boolean_value', sa.Boolean(), nullable=True),
    sa.Column('integer_value', sa.BigInteger(), nullable=True),
    sa.Column('reason', sa.String(length=200), nullable=False),
    sa.Column('granted_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(limit_type = 'BOOLEAN' AND boolean_value IS NOT NULL AND integer_value IS NULL) OR (limit_type = 'INTEGER_CAP' AND integer_value IS NOT NULL AND integer_value >= 0 AND boolean_value IS NULL) OR (limit_type = 'UNLIMITED' AND boolean_value IS NULL AND integer_value IS NULL)", name='ck_workspace_entitlement_overrides_value'),
    sa.CheckConstraint("limit_type IN ('BOOLEAN', 'INTEGER_CAP', 'UNLIMITED')", name='ck_workspace_entitlement_overrides_limit_type'),
    sa.CheckConstraint('version >= 1', name='ck_workspace_entitlement_overrides_version'),
    sa.ForeignKeyConstraint(['granted_by_user_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'capability_key', name='uq_workspace_entitlement_overrides_capability')
    )
    op.create_table('workspace_export_jobs',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('requested_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'QUEUED'"), nullable=False),
    sa.Column('private_s3_key', sa.Text(), nullable=True),
    sa.Column('file_size_bytes', sa.BigInteger(), nullable=True),
    sa.Column('checksum_sha256', sa.CHAR(length=64), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('QUEUED', 'BUILDING', 'READY', 'FAILED', 'EXPIRED')", name='ck_workspace_export_jobs_status'),
    sa.CheckConstraint('file_size_bytes IS NULL OR file_size_bytes >= 0', name='ck_workspace_export_jobs_file_size'),
    sa.ForeignKeyConstraint(['requested_by_user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('workspace_invitations',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('invitee_email_normalized', sa.String(length=320), nullable=False),
    sa.Column('role', sa.String(length=24), nullable=False),
    sa.Column('token_sha256', sa.CHAR(length=64), nullable=False),
    sa.Column('invited_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'PENDING'"), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('WS_EDITOR', 'WS_REVIEWER')", name='ck_workspace_invitations_role'),
    sa.CheckConstraint("status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')", name='ck_workspace_invitations_status'),
    sa.CheckConstraint('invitee_email_normalized = lower(invitee_email_normalized)', name='ck_workspace_invitations_email'),
    sa.ForeignKeyConstraint(['invited_by_user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_sha256')
    )
    op.create_index('uq_workspace_invitations_pending_email', 'workspace_invitations', ['workspace_id', 'invitee_email_normalized'], unique=True, postgresql_where=sa.text("status = 'PENDING'"))
    op.create_table('workspace_memberships',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('role', sa.String(length=24), nullable=False),
    sa.Column('status', sa.String(length=24), server_default=sa.text("'ACTIVE'"), nullable=False),
    sa.Column('granted_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('version', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('WS_OWNER', 'WS_EDITOR', 'WS_REVIEWER')", name='ck_workspace_memberships_role'),
    sa.CheckConstraint("status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')", name='ck_workspace_memberships_status'),
    sa.CheckConstraint('version >= 1', name='ck_workspace_memberships_version'),
    sa.ForeignKeyConstraint(['granted_by_user_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('uq_workspace_memberships_active_owner', 'workspace_memberships', ['workspace_id'], unique=True, postgresql_where=sa.text("role = 'WS_OWNER' AND status = 'ACTIVE'"))
    op.create_index('uq_workspace_memberships_workspace_user', 'workspace_memberships', ['workspace_id', 'user_id'], unique=True)
    op.create_table('billing_invoices',
    sa.Column('id', sa.Uuid(), server_default=sa.text('pb_uuid_v7()'), nullable=False),
    sa.Column('subscription_id', sa.Uuid(), nullable=False),
    sa.Column('workspace_id', sa.Uuid(), nullable=True),
    sa.Column('organization_id', sa.Uuid(), nullable=True),
    sa.Column('payment_provider', sa.String(length=24), nullable=False),
    sa.Column('provider_invoice_id', sa.String(length=160), nullable=False),
    sa.Column('currency_code', sa.CHAR(length=3), nullable=False),
    sa.Column('subtotal_minor_units', sa.BigInteger(), nullable=False),
    sa.Column('tax_minor_units', sa.BigInteger(), nullable=False),
    sa.Column('total_minor_units', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('hosted_invoice_url', sa.String(length=512), nullable=True),
    sa.Column('tax_metadata_jsonb', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'{"schema_version": 1}\'::jsonb'), nullable=False),
    sa.Column('issued_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['subscription_id'], ['subscriptions.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('payment_provider', 'provider_invoice_id', name='uq_billing_invoices_provider_invoice')
    )
    # ### end Alembic commands ###
    _execute_script(_RLS_AND_SEED)


def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_table('billing_invoices')
    op.drop_index('uq_workspace_memberships_workspace_user', table_name='workspace_memberships')
    op.drop_index('uq_workspace_memberships_active_owner', table_name='workspace_memberships', postgresql_where=sa.text("role = 'WS_OWNER' AND status = 'ACTIVE'"))
    op.drop_table('workspace_memberships')
    op.drop_index('uq_workspace_invitations_pending_email', table_name='workspace_invitations', postgresql_where=sa.text("status = 'PENDING'"))
    op.drop_table('workspace_invitations')
    op.drop_table('workspace_export_jobs')
    op.drop_table('workspace_entitlement_overrides')
    op.drop_table('subscriptions')
    op.drop_index('uq_professional_profiles_primary', table_name='professional_profiles', postgresql_where=sa.text('is_primary = true'))
    op.drop_table('professional_profiles')
    op.drop_table('organization_invitations')
    op.drop_table('cohort_placements')
    op.drop_table('workspaces')
    op.drop_table('verification_tokens')
    op.drop_table('user_credentials')
    op.drop_table('plan_entitlements')
    op.drop_table('organization_memberships')
    op.drop_table('oauth_accounts')
    op.drop_table('cohorts')
    op.drop_table('auth_sessions')
    op.drop_table('users')
    op.drop_table('payment_webhook_events')
    op.drop_table('organizations')
    op.drop_index('uq_billing_plans_default_fallback', table_name='billing_plans', postgresql_where=sa.text('is_default_fallback = true'))
    op.drop_table('billing_plans')
    op.drop_index('ix_audit_logs_ws_cursor', table_name='audit_logs')
    op.drop_index('ix_audit_logs_actor_cursor', table_name='audit_logs')
    op.drop_table('audit_logs')
    # ### end Alembic commands ###
    _execute_script(_DROP_FUNCTIONS)
