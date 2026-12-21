"""M7 admin, audit read, and moderation

Revision ID: 0008_m7_admin_audit_moderation
Revises: 0007_m6_ai_suggestion_gate
Create Date: 2026-12-21 03:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_m7_admin_audit_moderation"
down_revision: str | None = "0007_m6_ai_suggestion_gate"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE IF NOT EXISTS moderation_cases_case_number_seq AS bigint")
    op.create_table(
        "moderation_cases",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column(
            "case_number",
            sa.BigInteger(),
            server_default=sa.text("nextval('moderation_cases_case_number_seq')"),
            nullable=False,
        ),
        sa.Column("target_workspace_id", sa.Uuid(), nullable=False),
        sa.Column("target_portfolio_id", sa.Uuid(), nullable=True),
        sa.Column("target_custom_domain_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("reason_category", sa.String(length=32), nullable=False),
        sa.Column("reporter_notes", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=28), server_default="OPEN", nullable=False),
        sa.Column("action_taken", sa.String(length=40), nullable=True),
        sa.Column("assigned_admin_id", sa.Uuid(), nullable=True),
        sa.Column("resolution_justification", sa.String(length=1000), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("source IN ('PUBLIC_REPORT', 'STAFF')", name="ck_moderation_cases_source"),
        sa.CheckConstraint(
            "reason_category IN ('PHISHING', 'MALWARE', 'IMPERSONATION', 'ILLEGAL_CONTENT', 'SPAM', 'OTHER')",
            name="ck_moderation_cases_reason",
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'UNDER_REVIEW', 'ACTIONED_SUSPENDED', 'DISMISSED', 'RESTORED')",
            name="ck_moderation_cases_status",
        ),
        sa.CheckConstraint(
            "status NOT IN ('ACTIONED_SUSPENDED', 'DISMISSED', 'RESTORED') "
            "OR (assigned_admin_id IS NOT NULL AND resolution_justification IS NOT NULL)",
            name="ck_moderation_cases_resolution",
        ),
        sa.CheckConstraint("version >= 1", name="ck_moderation_cases_version"),
        sa.ForeignKeyConstraint(
            ["target_workspace_id"], ["workspaces.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["target_portfolio_id"], ["portfolios.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["target_custom_domain_id"], ["custom_domains.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["assigned_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_number", name="uq_moderation_cases_number"),
    )
    op.execute(
        "ALTER SEQUENCE moderation_cases_case_number_seq OWNED BY moderation_cases.case_number"
    )
    op.create_index(
        "ix_moderation_cases_queue",
        "moderation_cases",
        ["status", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.execute("REVOKE DELETE ON moderation_cases FROM pb_app_rw")
    statements = [
        "ALTER TABLE moderation_cases ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE moderation_cases FORCE ROW LEVEL SECURITY",
        """
        CREATE POLICY p_moderation_cases_platform ON moderation_cases
            FOR ALL TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_moderation_cases_public_insert ON moderation_cases
            FOR INSERT TO pb_app_rw
            WITH CHECK (
                app_rls_mode() = 'PUBLIC_RESOLVER'
                AND source = 'PUBLIC_REPORT'
                AND status = 'OPEN'
            )
        """,
        "ALTER TABLE system_reserved_handles ENABLE ROW LEVEL SECURITY",
        """
        CREATE POLICY p_reserved_handles_read ON system_reserved_handles
            FOR SELECT TO pb_app_rw
            USING (true)
        """,
        """
        CREATE POLICY p_reserved_handles_platform_write ON system_reserved_handles
            FOR ALL TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        "GRANT INSERT, UPDATE, DELETE ON system_reserved_handles TO pb_app_rw",
        """
        CREATE OR REPLACE FUNCTION system_reserved_handles_block_locked_delete()
        RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.is_system_locked THEN
                RAISE EXCEPTION 'reserved handle is system locked' USING ERRCODE = '42501';
            END IF;
            RETURN OLD;
        END;
        $$
        """,
        """
        CREATE TRIGGER trg_reserved_handles_lock_delete
        BEFORE DELETE ON system_reserved_handles
        FOR EACH ROW EXECUTE FUNCTION system_reserved_handles_block_locked_delete()
        """,
        "GRANT INSERT, UPDATE ON templates TO pb_app_rw",
        "GRANT INSERT ON template_versions TO pb_app_rw",
        """
        CREATE POLICY p_templates_platform_select ON templates
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_templates_platform_insert ON templates
            FOR INSERT TO pb_app_rw
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_templates_platform_update ON templates
            FOR UPDATE TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_template_versions_platform_select ON template_versions
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_template_versions_platform_insert ON template_versions
            FOR INSERT TO pb_app_rw
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_portfolios_platform_select ON portfolios
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_portfolios_platform_update ON portfolios
            FOR UPDATE TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_slug_platform_select ON slug_reservations
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_cache_outbox_platform_insert ON publishing_cache_outbox
            FOR INSERT TO pb_app_rw
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_cache_outbox_platform_update ON publishing_cache_outbox
            FOR UPDATE TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_workspaces_support_read ON workspaces
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'SUPPORT_READONLY')
        """,
        """
        CREATE POLICY p_portfolios_support_read ON portfolios
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'SUPPORT_READONLY')
        """,
        """
        CREATE POLICY p_custom_domains_support_read ON custom_domains
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'SUPPORT_READONLY')
        """,
        """
        CREATE POLICY p_ai_usage_support_read ON ai_usage_ledger
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'SUPPORT_READONLY')
        """,
        """
        CREATE POLICY p_audit_support_read ON audit_logs
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'SUPPORT_READONLY')
        """,
        """
        CREATE POLICY p_audit_platform_read ON audit_logs
            FOR SELECT TO pb_app_rw
            USING (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
        """
        CREATE POLICY p_audit_platform_insert ON audit_logs
            FOR INSERT TO pb_app_rw
            WITH CHECK (app_rls_mode() = 'PLATFORM_ADMIN')
        """,
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "DROP POLICY IF EXISTS p_audit_platform_insert ON audit_logs",
        "DROP POLICY IF EXISTS p_audit_platform_read ON audit_logs",
        "DROP POLICY IF EXISTS p_audit_support_read ON audit_logs",
        "DROP POLICY IF EXISTS p_ai_usage_support_read ON ai_usage_ledger",
        "DROP POLICY IF EXISTS p_custom_domains_support_read ON custom_domains",
        "DROP POLICY IF EXISTS p_portfolios_support_read ON portfolios",
        "DROP POLICY IF EXISTS p_workspaces_support_read ON workspaces",
        "DROP POLICY IF EXISTS p_cache_outbox_platform_update ON publishing_cache_outbox",
        "DROP POLICY IF EXISTS p_cache_outbox_platform_insert ON publishing_cache_outbox",
        "DROP POLICY IF EXISTS p_slug_platform_select ON slug_reservations",
        "DROP POLICY IF EXISTS p_portfolios_platform_update ON portfolios",
        "DROP POLICY IF EXISTS p_portfolios_platform_select ON portfolios",
        "DROP POLICY IF EXISTS p_template_versions_platform_insert ON template_versions",
        "DROP POLICY IF EXISTS p_template_versions_platform_select ON template_versions",
        "DROP POLICY IF EXISTS p_templates_platform_update ON templates",
        "DROP POLICY IF EXISTS p_templates_platform_insert ON templates",
        "DROP POLICY IF EXISTS p_templates_platform_select ON templates",
        "REVOKE INSERT, UPDATE ON templates FROM pb_app_rw",
        "REVOKE INSERT ON template_versions FROM pb_app_rw",
        "DROP TRIGGER IF EXISTS trg_reserved_handles_lock_delete ON system_reserved_handles",
        "DROP FUNCTION IF EXISTS system_reserved_handles_block_locked_delete()",
        "DROP POLICY IF EXISTS p_reserved_handles_platform_write ON system_reserved_handles",
        "DROP POLICY IF EXISTS p_reserved_handles_read ON system_reserved_handles",
        "ALTER TABLE system_reserved_handles DISABLE ROW LEVEL SECURITY",
        "REVOKE INSERT, UPDATE, DELETE ON system_reserved_handles FROM pb_app_rw",
        "DROP POLICY IF EXISTS p_moderation_cases_public_insert ON moderation_cases",
        "DROP POLICY IF EXISTS p_moderation_cases_platform ON moderation_cases",
    ):
        op.execute(statement)
    op.drop_index("ix_moderation_cases_queue", table_name="moderation_cases")
    op.drop_table("moderation_cases")
    op.execute("DROP SEQUENCE IF EXISTS moderation_cases_case_number_seq")
