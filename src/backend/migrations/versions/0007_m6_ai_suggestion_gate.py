"""M6 AI suggestion gate

Revision ID: 0007_m6_ai_suggestion_gate
Revises: 0006_m5_resume_studio
Create Date: 2026-12-21 00:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_m6_ai_suggestion_gate"
down_revision: str | None = "0006_m5_resume_studio"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PROMPT_HASH = "fca9528a71ec524537f825fa2c7d9814205427c0bc8bf723f854122e95793f87"
_EMPTY_NOTES = '\'{"schema_version": 1, "tips": []}\'::jsonb'
_EMPTY_REPORT = '\'{"schema_version": 1}\'::jsonb'


def upgrade() -> None:
    op.create_table(
        "ai_prompt_templates",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("capability_key", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("system_template_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("output_schema_version", sa.SmallInteger(), server_default=sa.text("1"), nullable=False),
        sa.Column("is_active_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("capability_key", "prompt_version", name="uq_ai_prompt_capability_version"),
    )
    op.create_index(
        "uq_ai_prompt_one_default",
        "ai_prompt_templates",
        ["capability_key"],
        unique=True,
        postgresql_where=sa.text("is_active_default = true"),
    )
    op.create_table(
        "ai_suggestions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("capability_key", sa.String(length=64), nullable=False),
        sa.Column("prompt_template_id", sa.Uuid(), nullable=False),
        sa.Column("target_domain", sa.String(length=24), nullable=False),
        sa.Column("target_parent_id", sa.Uuid(), nullable=False),
        sa.Column("target_entity_type", sa.String(length=40), nullable=False),
        sa.Column("target_entity_id", sa.Uuid(), nullable=False),
        sa.Column("target_field_key", sa.String(length=64), nullable=False),
        sa.Column("tone_preset", sa.String(length=32), server_default="PROFESSIONAL", nullable=False),
        sa.Column("source_facts_snapshot_jsonb", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("suggested_payload_jsonb", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "coaching_notes_jsonb",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text(_EMPTY_NOTES),
            nullable=False,
        ),
        sa.Column(
            "validation_report_jsonb",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text(_EMPTY_REPORT),
            nullable=False,
        ),
        sa.Column("approved_final_payload_jsonb", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=28), server_default="REQUESTED", nullable=False),
        sa.Column("provider_key", sa.String(length=24), nullable=True),
        sa.Column("model_id", sa.String(length=80), nullable=True),
        sa.Column("superseded_by_suggestion_id", sa.Uuid(), nullable=True),
        sa.Column("decided_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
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
            "target_domain IN ('PROFILE', 'PORTFOLIO_OVERRIDE', 'RESUME_OVERRIDE')",
            name="ck_ai_suggestions_domain",
        ),
        sa.CheckConstraint(
            "tone_preset IN ('CONCISE', 'ACTION_ORIENTED', 'EXECUTIVE', 'ENTRY_LEVEL', 'PROFESSIONAL')",
            name="ck_ai_suggestions_tone",
        ),
        sa.CheckConstraint(
            "status IN ('REQUESTED', 'PENDING_REVIEW', 'APPROVED', 'EDITED_AND_APPROVED', "
            "'REJECTED', 'SUPERSEDED', 'EXPIRED', 'FAILED')",
            name="ck_ai_suggestions_status",
        ),
        sa.CheckConstraint(
            "(status IN ('APPROVED', 'EDITED_AND_APPROVED') "
            "AND approved_final_payload_jsonb IS NOT NULL "
            "AND decided_by_user_id IS NOT NULL AND decided_at IS NOT NULL) "
            "OR (status NOT IN ('APPROVED', 'EDITED_AND_APPROVED') "
            "AND approved_final_payload_jsonb IS NULL)",
            name="ck_ai_suggestions_approval",
        ),
        sa.CheckConstraint(
            "(status = 'PENDING_REVIEW' AND suggested_payload_jsonb IS NOT NULL) "
            "OR status <> 'PENDING_REVIEW'",
            name="ck_ai_suggestions_pending_payload",
        ),
        sa.CheckConstraint(
            "provider_key IS NULL OR provider_key IN ('OPENAI', 'ANTHROPIC')",
            name="ck_ai_suggestions_provider",
        ),
        sa.CheckConstraint("version >= 1", name="ck_ai_suggestions_version"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["decided_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["prompt_template_id"], ["ai_prompt_templates.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_ai_suggestions_workspace_id"),
    )
    op.create_index(
        "uq_ai_suggestions_one_pending",
        "ai_suggestions",
        [
            "workspace_id",
            "target_domain",
            "target_parent_id",
            "target_entity_id",
            "target_field_key",
        ],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING_REVIEW'"),
    )
    op.create_index(
        "ix_ai_suggestions_expiry",
        "ai_suggestions",
        [sa.literal_column("expires_at ASC")],
        unique=False,
        postgresql_where=sa.text("status = 'PENDING_REVIEW'"),
    )
    op.create_foreign_key(
        "fk_ai_suggestions_superseded_by",
        "ai_suggestions",
        "ai_suggestions",
        ["workspace_id", "superseded_by_suggestion_id"],
        ["workspace_id", "id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "ai_usage_ledger",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("pb_uuid_v7()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("ai_suggestion_id", sa.Uuid(), nullable=True),
        sa.Column("capability_key", sa.String(length=64), nullable=False),
        sa.Column("provider_key", sa.String(length=24), nullable=False),
        sa.Column("is_fallback_attempt", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("input_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("cached_input_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("estimated_cost_micros_usd", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("latency_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("outcome_status", sa.String(length=32), nullable=False),
        sa.Column("provider_request_id", sa.String(length=128), nullable=True),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "provider_key IN ('OPENAI', 'ANTHROPIC')",
            name="ck_ai_usage_provider",
        ),
        sa.CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0 AND cached_input_tokens >= 0",
            name="ck_ai_usage_tokens",
        ),
        sa.CheckConstraint(
            "estimated_cost_micros_usd >= 0",
            name="ck_ai_usage_cost",
        ),
        sa.CheckConstraint(
            "outcome_status IN ('SUCCEEDED', 'VALIDATION_REJECTED', "
            "'RATE_LIMITED_UPSTREAM', 'TIMEOUT', 'PROVIDER_ERROR')",
            name="ck_ai_usage_outcome",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("created_at", "id"),
        postgresql_partition_by="RANGE (created_at)",
    )
    op.execute(
        """
        CREATE TABLE ai_usage_ledger_default PARTITION OF ai_usage_ledger DEFAULT
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION maintain_ai_usage_partitions() RETURNS void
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
                    'ai_usage_ledger_y%sm%s', to_char(month_start, 'YYYY'), to_char(month_start, 'MM')
                );
                IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = part_name) THEN
                    EXECUTE format(
                        'CREATE TABLE %I PARTITION OF ai_usage_ledger FOR VALUES FROM (%L) TO (%L)',
                        part_name, month_start, month_end
                    );
                END IF;
            END LOOP;
        END;
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION maintain_ai_usage_partitions() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION maintain_ai_usage_partitions() TO pb_app_rw")
    op.execute("SELECT maintain_ai_usage_partitions()")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION expire_stale_ai_suggestions() RETURNS integer
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        DECLARE
            affected integer;
        BEGIN
            UPDATE ai_suggestions
            SET status = 'EXPIRED', version = version + 1, updated_at = now()
            WHERE status = 'PENDING_REVIEW' AND expires_at <= now();
            GET DIAGNOSTICS affected = ROW_COUNT;
            RETURN affected;
        END;
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION expire_stale_ai_suggestions() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION expire_stale_ai_suggestions() TO pb_app_rw")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION rollup_ai_usage_metrics()
        RETURNS TABLE (workspace_id uuid, requests bigint, tokens bigint)
        LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
            SELECT ledger.workspace_id,
                   count(*)::bigint,
                   coalesce(sum(ledger.input_tokens + ledger.output_tokens), 0)::bigint
            FROM ai_usage_ledger AS ledger
            WHERE ledger.created_at >= date_trunc('month', timezone('utc', now()))
            GROUP BY ledger.workspace_id
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION rollup_ai_usage_metrics() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION rollup_ai_usage_metrics() TO pb_app_rw")
    op.execute("REVOKE UPDATE, DELETE ON ai_usage_ledger FROM pb_app_rw")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON ai_prompt_templates FROM pb_app_rw")
    op.execute(
        """
        DO $$
        DECLARE
            table_name text;
        BEGIN
            FOREACH table_name IN ARRAY ARRAY['ai_suggestions', 'ai_usage_ledger']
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
        f"""
        INSERT INTO ai_prompt_templates (
            capability_key, prompt_version, system_template_hash, is_active_default
        ) VALUES
            ('AI_IMPROVE_HEADLINE', 'v1.0.0', '{_PROMPT_HASH}', true),
            ('AI_IMPROVE_SUMMARY', 'v1.0.0', '{_PROMPT_HASH}', true),
            ('AI_POLISH_EXPERIENCE_BULLETS', 'v1.0.0', '{_PROMPT_HASH}', true),
            ('AI_POLISH_PROJECT_DESCRIPTION', 'v1.0.0', '{_PROMPT_HASH}', true),
            ('AI_TAILOR_RESUME_TO_ROLE', 'v1.0.0', '{_PROMPT_HASH}', false)
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS rollup_ai_usage_metrics()")
    op.execute("DROP FUNCTION IF EXISTS expire_stale_ai_suggestions()")
    op.execute("DROP FUNCTION IF EXISTS maintain_ai_usage_partitions()")
    op.execute("DROP TABLE IF EXISTS ai_usage_ledger")
    op.drop_table("ai_suggestions")
    op.drop_table("ai_prompt_templates")
