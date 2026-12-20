"""M5 resume studio

Revision ID: 0006_m5_resume_studio
Revises: 0005_m4_publish_mode_ab
Create Date: 2026-12-20 10:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_m5_resume_studio"
down_revision: str | None = "0005_m4_publish_mode_ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FORMAT = (
    '\'{"schema_version": 1, "page_size": "A4", "margin_preset": "NORMAL", '
    '"font_scale": "MEDIUM"}\'::jsonb'
)
_HIGHLIGHTS = '\'{"schema_version": 1, "highlight_ids": []}\'::jsonb'


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("target_role_title", sa.String(length=140), nullable=True),
        sa.Column("target_company_or_domain", sa.String(length=140), nullable=True),
        sa.Column("target_job_description_text", sa.Text(), nullable=True),
        sa.Column("template_id", sa.Uuid(), nullable=False),
        sa.Column("pinned_template_version_id", sa.Uuid(), nullable=False),
        sa.Column(
            "formatting_tokens_jsonb",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text(_FORMAT),
            nullable=False,
        ),
        sa.Column(
            "latest_version_number", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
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
        sa.CheckConstraint("version >= 1", name="ck_resumes_version"),
        sa.CheckConstraint("latest_version_number >= 0", name="ck_resumes_latest_version"),
        sa.CheckConstraint(
            "target_job_description_text IS NULL "
            "OR char_length(target_job_description_text) <= 12000",
            name="ck_resumes_job_description",
        ),
        sa.CheckConstraint(
            "(formatting_tokens_jsonb->>'page_size') IN ('A4', 'LETTER')",
            name="ck_resumes_page_size",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(formatting_tokens_jsonb) = 'object' "
            "AND octet_length((formatting_tokens_jsonb)::text) <= 16384",
            name="ck_resumes_formatting",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "profile_id"],
            ["professional_profiles.workspace_id", "professional_profiles.id"],
            name="fk_resumes_profile",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pinned_template_version_id"],
            ["template_versions.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["template_id"], ["templates.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_resumes_workspace_id"),
    )
    op.create_index(
        "ix_resumes_ws_list",
        "resumes",
        ["workspace_id", sa.literal_column("updated_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_table(
        "resume_section_configs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("section_slot_key", sa.String(length=40), nullable=False),
        sa.Column("custom_section_id", sa.Uuid(), nullable=True),
        sa.Column("display_heading_override", sa.String(length=80), nullable=True),
        sa.Column("is_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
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
        sa.CheckConstraint(
            "section_slot_key IN ('SUMMARY', 'EXPERIENCE', 'PROJECTS', 'SKILLS', 'EDUCATION', "
            "'CERTIFICATIONS', 'PUBLICATIONS', 'ACHIEVEMENTS', 'CUSTOM')",
            name="ck_resume_sections_slot",
        ),
        sa.CheckConstraint("version >= 1", name="ck_resume_sections_version"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            name="fk_resume_sections_resume",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_resume_section_configs_workspace_id"),
        sa.UniqueConstraint(
            "resume_id",
            "section_slot_key",
            "custom_section_id",
            name="uq_resume_section_slot",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "resume_item_selections",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("section_config_id", sa.Uuid(), nullable=False),
        sa.Column("source_entity_type", sa.String(length=40), nullable=False),
        sa.Column("source_entity_id", sa.Uuid(), nullable=False),
        sa.Column(
            "selected_highlight_ids_jsonb",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text(_HIGHLIGHTS),
            nullable=False,
        ),
        sa.Column("is_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(selected_highlight_ids_jsonb) = 'object' "
            "AND octet_length((selected_highlight_ids_jsonb)::text) <= 16384",
            name="ck_resume_items_highlights",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            name="fk_resume_items_resume",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "section_config_id"],
            ["resume_section_configs.workspace_id", "resume_section_configs.id"],
            name="fk_resume_items_section",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "section_config_id",
            "source_entity_type",
            "source_entity_id",
            name="uq_resume_item_source",
        ),
    )
    op.create_table(
        "resume_copy_overrides",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("target_entity_type", sa.String(length=40), nullable=False),
        sa.Column("target_entity_id", sa.Uuid(), nullable=True),
        sa.Column("field_key", sa.String(length=64), nullable=False),
        sa.Column("override_payload_jsonb", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("based_on_profile_version", sa.Integer(), nullable=False),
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
        sa.CheckConstraint("version >= 1", name="ck_resume_overrides_version"),
        sa.CheckConstraint(
            "jsonb_typeof(override_payload_jsonb) = 'object' "
            "AND octet_length((override_payload_jsonb)::text) <= 16384",
            name="ck_resume_overrides_payload",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            name="fk_resume_overrides_resume",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "resume_id",
            "target_entity_type",
            "target_entity_id",
            "field_key",
            name="uq_resume_copy_override",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "resume_versions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("version_label", sa.String(length=140), nullable=False),
        sa.Column("template_version_id", sa.Uuid(), nullable=False),
        sa.Column(
            "snapshot_schema_version",
            sa.SmallInteger(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column("snapshot_payload_jsonb", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("content_checksum_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("version_number >= 1", name="ck_resume_versions_number"),
        sa.CheckConstraint("snapshot_schema_version = 1", name="ck_resume_versions_schema"),
        sa.CheckConstraint(
            "jsonb_typeof(snapshot_payload_jsonb) = 'object' "
            "AND octet_length((snapshot_payload_jsonb)::text) <= 262144",
            name="ck_resume_versions_payload",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            name="fk_resume_versions_resume",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["template_version_id"], ["template_versions.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("resume_id", "version_number", name="uq_resume_versions_number"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_resume_versions_workspace_id"),
    )
    op.create_table(
        "resume_export_artifacts",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("resume_version_id", sa.Uuid(), nullable=False),
        sa.Column("export_format", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), server_default=sa.text("'QUEUED'"), nullable=False),
        sa.Column("private_s3_key", sa.Text(), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("checksum_sha256", sa.CHAR(length=64), nullable=True),
        sa.Column("renderer_version", sa.String(length=32), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("export_format IN ('PDF', 'DOCX')", name="ck_resume_exports_format"),
        sa.CheckConstraint(
            "status IN ('QUEUED', 'RENDERING', 'READY', 'FAILED', 'EXPIRED')",
            name="ck_resume_exports_status",
        ),
        sa.CheckConstraint("version >= 1", name="ck_resume_exports_version"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "resume_version_id"],
            ["resume_versions.workspace_id", "resume_versions.id"],
            name="fk_resume_exports_version",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "resume_version_id", "export_format", name="uq_resume_export_version_format"
        ),
    )
    op.execute(
        """
        CREATE FUNCTION resume_versions_deny_update() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'resume_versions are immutable';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER resume_versions_no_update
            BEFORE UPDATE ON resume_versions
            FOR EACH ROW EXECUTE FUNCTION resume_versions_deny_update()
        """
    )
    op.execute("REVOKE UPDATE ON resume_versions FROM pb_app_rw")
    op.execute(
        """
        DO $$
        DECLARE
            table_name text;
        BEGIN
            FOREACH table_name IN ARRAY ARRAY[
                'resumes',
                'resume_section_configs',
                'resume_item_selections',
                'resume_copy_overrides',
                'resume_versions',
                'resume_export_artifacts'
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
        END $$
        """
    )
    op.execute(
        """
        UPDATE templates
        SET description = CASE slug
            WHEN 'ats-classic-single-column' THEN 'A single-column resume layout for role-targeted drafts.'
            WHEN 'ats-modern-compact' THEN 'A compact resume layout for role-targeted drafts.'
            WHEN 'ats-academic-cv' THEN 'An academic resume layout for role-targeted drafts.'
            ELSE description
        END,
        updated_at = now()
        WHERE slug IN ('ats-classic-single-column', 'ats-modern-compact', 'ats-academic-cv')
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS resume_versions_no_update ON resume_versions")
    op.execute("DROP FUNCTION IF EXISTS resume_versions_deny_update()")
    op.drop_table("resume_export_artifacts")
    op.drop_table("resume_versions")
    op.drop_table("resume_copy_overrides")
    op.drop_table("resume_item_selections")
    op.drop_table("resume_section_configs")
    op.drop_index("ix_resumes_ws_list", table_name="resumes")
    op.drop_table("resumes")
    op.execute(
        """
        UPDATE templates
        SET description = CASE slug
            WHEN 'ats-classic-single-column'
                THEN 'A single-column resume layout. Resume drafting is a later milestone.'
            WHEN 'ats-modern-compact'
                THEN 'A compact resume layout. Resume drafting is a later milestone.'
            WHEN 'ats-academic-cv'
                THEN 'An academic resume layout. Resume drafting is a later milestone.'
            ELSE description
        END,
        updated_at = now()
        WHERE slug IN ('ats-classic-single-column', 'ats-modern-compact', 'ats-academic-cv')
        """
    )
