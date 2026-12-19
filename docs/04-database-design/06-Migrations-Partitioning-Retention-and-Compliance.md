# Phase 4: Alembic Migrations, Partitioning, Retention, Seeds, and Privacy Compliance

**Document ID:** `DOC-P4-06`  
**Phase:** Phase 4 - Database Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-008`, `ADR-009`; Submitted for Phase 4 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md), [`03-Multi-Tenant-Workspace-Isolation-and-RLS.md`](03-Multi-Tenant-Workspace-Isolation-and-RLS.md), [`06-AWS-Cloud-Security-and-Observability.md`](../03-system-architecture/06-AWS-Cloud-Security-and-Observability.md), [`05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md)

---

## 1. Zero-Downtime `Alembic` Migration Discipline on `ECS Fargate` (`ADR-008`)

Because `Amazon ECS on AWS Fargate` executes rolling deployments where `vN` (`fastapi-api` / `arq-worker`) and `vN+1` tasks run concurrently against `RDS PostgreSQL` (`DOC-P3-06` Sec. 2.1), every schema change in Phases 8+ must obey **zero-downtime Expand -> Backfill -> Contract** rules.

### 1.1 Migration Runner Guardrails (`src/backend/migrations/env.py`)

1. **Dedicated `pb_migrator` Role:** `Alembic` runs as a one-off pre-deploy `ECS Fargate` task using `pb_migrator` credentials from `AWS Secrets Manager` (never run inside `fastapi-api` container startup hooks).
2. **Global Advisory Lock:** Acquires `SELECT pg_advisory_lock(72040001)` before inspecting `alembic_version`, preventing concurrent deploy pipelines from racing.
3. **Fail-Fast Lock & Statement Timeouts:** Sets `SET lock_timeout = '5s';` and `SET statement_timeout = '60s';` at session start. If a migration cannot acquire an `ACCESS EXCLUSIVE` DDL lock within `5s`, the migration task aborts safely **before** queueing active production queries behind a lock pile-up.
4. **Single Linear Head CI Gate:** CI executes `alembic heads` and `alembic check` against an ephemeral `PostgreSQL 16` container on every PR, rejecting branched migration histories or unmapped ORM drift.
5. **Reversible Expand Steps:** Every `upgrade()` provides a tested `downgrade()` (or explicit documented forward-fix note for irreversible `Contract` steps after data drop approval).

### 1.2 Safe vs Prohibited PostgreSQL DDL Operations Matrix

| Schema Change | Prohibited Blocking Pattern (`ACCESS EXCLUSIVE` Stall) | Mandatory Safe `Alembic` Pattern on `PostgreSQL 16` |
|---|---|---|
| **Add Nullable Column** | Safe natively, *unless* combined with volatile default rewrite | `ALTER TABLE ... ADD COLUMN col TYPE NULL;` (instant metadata-only operation in PG 11+). |
| **Add `NOT NULL` Column to Populated Table** | `ADD COLUMN col TEXT NOT NULL` without default, or scanning large table under table lock | **Release 1 (Expand):** `ADD COLUMN col TEXT NULL;` + dual-write in `vN+1`.<br>**Backfill:** Batched `ARQ` / script (`1,000` rows/tx).<br>**Release 2:** `ADD CONSTRAINT ck_col_not_null CHECK (col IS NOT NULL) NOT VALID;` -> `VALIDATE CONSTRAINT ck_col_not_null;` (`SHARE UPDATE EXCLUSIVE` non-blocking!) -> `ALTER TABLE ... ALTER COLUMN col SET NOT NULL;` (instant in PG 12+ when validated `CHECK` exists!) -> drop `ck_col_not_null`. |
| **Create Secondary Index** | `op.create_index(...)` inside a transaction (`SHARE` lock blocks writes) | Wrap in `with op.get_context().autocommit_block(): op.create_index(..., postgresql_concurrently=True)` + monitor for `INVALID` index state on retry. |
| **Add Foreign Key or `CHECK` Constraint** | `ALTER TABLE ... ADD CONSTRAINT fk_... FOREIGN KEY ...` (locks both tables while scanning) | Step 1: `ALTER TABLE ... ADD CONSTRAINT fk_... FOREIGN KEY ... NOT VALID;` (instant).<br>Step 2: `ALTER TABLE ... VALIDATE CONSTRAINT fk_...;` (does not block concurrent reads or writes). |
| **Rename or Change Column Type** | `ALTER TABLE ... RENAME COLUMN` or `ALTER COLUMN ... TYPE` (breaks live `vN` tasks immediately) | **3-Release Expand/Contract:** (1) Add new column + write both in `vN+1`; (2) Backfill historical rows + switch reads to new column in `vN+2`; (3) Remove code references in `vN+3`, then drop old column in `vN+4`. |
| **Drop Unused Column** | Dropping column in the same PR that removes `SQLAlchemy` mapped attribute (`vN` `SELECT` crashes) | Release `vN+1` ignores/omits column (`deferred` / removed from ORM); Release `vN+2` executes `ALTER TABLE ... DROP COLUMN`. |
| **Add Enum Value** | `PostgreSQL ENUM` `ALTER TYPE` lock/downgrade friction | Avoided by design (`DOC-P4-01` Sec. 2.2): add new `CHECK (...) NOT VALID` including the new string value, `VALIDATE CONSTRAINT`, then drop the prior `CHECK` constraint. |

---

## 2. Time-Range Partitioning & Cold Archival Strategy

Three high-volume append streams use **PostgreSQL 16 Declarative Monthly Range Partitioning (`PARTITION BY RANGE`)** so retention purges execute in milliseconds via `DETACH PARTITION ... CONCURRENTLY` rather than multi-million-row `DELETE` + `VACUUM` storms:

1. **`audit_logs` (`PARTITION BY RANGE (occurred_at)`)**
2. **`ai_usage_ledger` (`PARTITION BY RANGE (created_at)`)**
3. **`analytics_events` (`PARTITION BY RANGE (occurred_at)`)**

### 2.1 Canonical Partitioned Table DDL Pattern (`audit_logs`)

```sql
CREATE TABLE audit_logs (
    occurred_at            TIMESTAMPTZ  NOT NULL DEFAULT now(),
    id                     UUID         NOT NULL DEFAULT pb_uuid_v7(),
    actor_type             VARCHAR(24)  NOT NULL,
    actor_user_id          UUID         NULL,
    actor_role             VARCHAR(32)  NULL,
    workspace_id           UUID         NULL,
    organization_id        UUID         NULL,
    action_key             VARCHAR(80)  NOT NULL,
    target_entity_type     VARCHAR(40)  NOT NULL,
    target_entity_id       VARCHAR(128) NOT NULL,
    ticket_or_reason_code  VARCHAR(120) NULL,
    ip_prefix              VARCHAR(64)  NULL,
    correlation_id         UUID         NOT NULL,
    trace_id               CHAR(32)     NULL,
    metadata_jsonb         JSONB        NOT NULL DEFAULT '{"schema_version":1}'::jsonb,
    CONSTRAINT pk_audit_logs PRIMARY KEY (occurred_at, id),
    CONSTRAINT ck_audit_logs_admin_reason CHECK (
        actor_type NOT IN ('PLATFORM_ADMIN', 'SUPPORT_ADMIN')
        OR (ticket_or_reason_code IS NOT NULL AND char_length(btrim(ticket_or_reason_code)) >= 3)
    )
) PARTITION BY RANGE (occurred_at);

-- Monthly child partition example (auto-inherits PK, indexes, CHECK constraints, and RLS)
CREATE TABLE audit_logs_y2026m12 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00');

-- Safety catch-all partition (CloudWatch alarm triggers if row count > 0)
CREATE TABLE audit_logs_default PARTITION OF audit_logs DEFAULT;
```

### 2.2 Automated Partition Lifecycle (`cron_maintain_partitions`)

1. **Pre-Creation (`+3 Months` Horizon):** Daily `ARQ` maintenance job connects via a tightly scoped partition-maintenance stored procedure (`SECURITY DEFINER` owned by `pb_migrator` validating `YYYYMM` format) to ensure partitions exist for `current_month`, `+1m`, `+2m`, and `+3m`, applying identical `ENABLE/FORCE ROW LEVEL SECURITY` policies and role grants (`SELECT, INSERT` for `pb_app_rw`).
2. **Zero-Bloat Archival & Detach:**
   - **`analytics_events`:** Once daily rollups in `portfolio_analytics_daily` are verified for a closed partition older than the configured raw window (`Proposed` default: `90` days), detach (`ALTER TABLE analytics_events DETACH PARTITION ... CONCURRENTLY`) and `DROP TABLE`.
   - **`audit_logs` & `ai_usage_ledger`:** Partitions older than hot RDS window (`Proposed` default: `12` months in RDS; configurable per `OQ-OPS-02`) are exported as immutable SHA-256-manifested compressed Parquet/JSONL objects to KMS-encrypted **`Amazon S3 Glacier Instant Retrieval`** (`Object Lock` Compliance/Governance mode for `audit_logs`) before detaching from RDS.

---

## 3. Configurable Data Retention Matrix (`OQ-OPS-02`, `OQ-AI-04` Seams)

Exact SLA numbers remain parameterized in runtime settings (`RetentionPolicyConfig`) pending Engineering Lead confirmation of `OQ-OPS-02` and `OQ-AI-04`:

| Data Class & Tables | `Proposed` Default Window (Configurable) | Disposal / Archival Mechanism | Governing Rule / OQ |
|---|---|---|---|
| **Active Career & Presentation Data** (`professional_profiles`, `portfolios`, `resumes`, `published_versions`, `resume_versions`) | Retained while `Workspace` is active | Purged on user/workspace erasure (`FR-WS-03`) | `ADR-004`, `OQ-OPS-02` |
| **`ai_suggestions` (`PENDING_REVIEW`)** | `30` days (`expires_at`) | `ARQ` marks `EXPIRED`; target profile/portfolio/resume untouched | `ADR-005`, `OQ-AI-04` |
| **`ai_suggestions` (`REJECTED` / `EXPIRED` / `FAILED` / `SUPERSEDED`)** | `90` days | Hard-deleted (`ai_usage_ledger` token/cost counts remain intact) | `NFR-PRIV-01`, `OQ-AI-04` |
| **`ai_suggestions` (`APPROVED` / `EDITED_AND_APPROVED`)** | Retained while target workspace exists (or `365` days configurable) | Purged immediately on workspace erasure | `OQ-AI-04`, `OQ-OPS-02` |
| **Ephemeral Auth & Staging** (`verification_tokens`, revoked/expired `auth_sessions`, `profile_import_stagings`) | `7` days (`tokens`/`stagings`), `30` days (`auth_sessions`) | Daily `ARQ` batched hard-delete | `NFR-SEC-05`, `OQ-PROF-02` |
| **Portable Export & Resume Export Files** (`workspace_export_jobs`, `resume_export_artifacts` S3 files) | `72` hours (`workspace_export_jobs`); `90` days cached PDF (`regenerable` on demand from `resume_versions`) | S3 lifecycle expiration + DB status `EXPIRED` | `NFR-PRIV-02` |
| **Raw `analytics_events` vs `portfolio_analytics_daily`** | `90` days raw partition; `24+` months daily aggregate | Partition detach & drop (zero PII in either table) | `FR-ANL-01`, `OQ-OPS-01` |
| **Soft-Deleted `workspaces` / `users` Grace Window** | Configurable `0..14` days (`PENDING_DELETION`) for accidental-click recovery, while **public URLs unpublish in `< 5 min`** | `cron_execute_erasure_purges` executes irreversible purge once `now() >= deletion_requested_at + grace_ttl` | `NFR-PRIV-03`, `OQ-OPS-02` |
| **Statutory Billing & Tamper-Evident `audit_logs`** | `12` months hot RDS + `7` years encrypted S3 Glacier archive | Anonymized UUID tombstones only (zero user career prose or raw email retained) | `FR-AUD-01`, `OQ-OPS-01..02` |

---

## 4. Deterministic Seed & Reference Data Catalog

Idempotent seed runners (`INSERT ... ON CONFLICT DO UPDATE` where `is_system_locked = TRUE`) initialize four foundational reference sets at Phase 8 bootstrap:

1. **`system_reserved_handles` (`BOTH` Mode A Path & Mode B Subdomain Lock):**
   - Infrastructure & routing: `www`, `api`, `app`, `admin`, `auth`, `static`, `assets`, `media`, `cdn`, `pub-media`, `mail`, `smtp`, `imap`, `pop`, `mx`, `dns`, `ns1`, `ns2`, `domains`, `domains-scale`, `status`, `health`, `healthz`, `readyz`, `metrics`, `webhooks`, `internal`, `staging`, `dev`, `test`, `sandbox`, `preview`, `demo`, `localhost`.
   - Application & legal paths: `login`, `signin`, `signup`, `register`, `logout`, `verify`, `recover`, `reset`, `sso`, `oauth`, `dashboard`, `studio`, `workspace`, `workspaces`, `org`, `organizations`, `cohorts`, `profile`, `profiles`, `portfolio`, `portfolios`, `resume`, `resumes`, `templates`, `ai`, `billing`, `settings`, `account`, `support`, `help`, `docs`, `blog`, `pricing`, `about`, `careers`, `contact`, `terms`, `privacy`, `security`, `abuse`, `dmca`, `robots`, `sitemap`, `favicon`, `_next`, `_sites`, `well-known`.
2. **Starter `templates` & `template_versions` (`v1.0.0`, `OQ-TPL-01` Seam):**
   - Portfolio templates (`template_kind = 'PORTFOLIO'`): `student-launchpad`, `developer-minimal`, `designer-case-study`, `executive-consultant`, `freelancer-showcase`, `general-modern`.
   - ATS Resume templates (`template_kind = 'RESUME'`): `ats-classic-single-column`, `ats-modern-compact`, `ats-academic-cv`.
3. **Versioned `ai_prompt_templates` (`v1.0.0`):**
   - `AI_IMPROVE_HEADLINE`, `AI_IMPROVE_SUMMARY`, `AI_POLISH_EXPERIENCE_BULLETS`, `AI_POLISH_PROJECT_DESCRIPTION`, plus `AI_TAILOR_RESUME_TO_ROLE` (gated behind feature flag pending `OQ-RES-04`).
4. **Default Launch `billing_plans` & `plan_entitlements` (`OQ-BILL-01..02` Configurable Seam):**
   - `DEFAULT_LAUNCH_B2C` (`is_default_fallback = TRUE`, `plan_scope = 'B2C_WORKSPACE'`) and `DEFAULT_LAUNCH_B2B` (`plan_scope = 'B2B_ORGANIZATION'`) seeded with generous/configurable `plan_entitlements` rows (`MAX_PORTFOLIOS`, `MAX_PUBLISHED_PORTFOLIOS`, `CUSTOM_DOMAIN_ENABLED`, `MAX_RESUMES`, `AI_MONTHLY_REQUESTS`, `AI_MONTHLY_TOKENS`, `MEDIA_STORAGE_BYTES`) so **zero commercial paywalls block MVP testing while `OQ-BILL-01` and `OQ-BILL-02` remain `Open`**, and future commercial sign-off requires only data updates (`ADR-011`).

---

## 5. GDPR & India DPDP Act Compliance: Portability Export & Right-to-Erasure

### 5.1 Self-Serve Data Portability Archive (`FR-WS-03`, `NFR-PRIV-02`)

When `WS_OWNER` triggers **Export Workspace Data**:
1. `WorkspaceFacade` verifies step-up session freshness, inserts `workspace_export_jobs(status='QUEUED')` + `AuditLog('workspace.export.requested')`, and enqueues `generate_workspace_export`.
2. `ARQ` worker opens a `TENANT` RLS transaction for `workspace_id` and streams a deterministic ZIP archive into `s3://private/workspaces/{ws_id}/exports/archive-{job_id}.zip` containing:
   - `manifest.json` (`schema_version`, timestamp, SHA-256 file hashes)
   - `professional_profile.json` (all `18` normalized career section sets)
   - `portfolios/*.json` (draft configs, overrides, and latest `PublishedPortfolioSnapshotV1`)
   - `resumes/*.json` + rendered `PDF` exports of saved `resume_versions`
   - `media/*` (all `READY_PRIVATE` user-uploaded images/documents)
3. Download requires authenticated `WS_OWNER` verification minting a `60s` presigned `S3 GET` URL; S3 lifecycle deletes the archive after `72h`.

### 5.2 Two-Phase Workspace & Account Erasure Cascade (`FR-IDN-04`, `FR-WS-03`, `NFR-PRIV-03`, `OQ-OPS-02`)

```mermaid
sequenceDiagram
    autonumber
    actor Owner as User / WS_OWNER
    participant API as FastAPI (Workspace / Identity)
    participant PG as RDS PostgreSQL
    participant Redis as ElastiCache Redis
    participant CF as CloudFront + S3 + ACM
    participant Wrk as Python ARQ Purge Worker

    Owner->>API: Confirm Delete Workspace / Account (Step-Up Verified)
    Note over API,PG: Phase A: Synchronous Takedown (< 1 second)
    API->>PG: Atomic UoW:<br/>1. workspaces.status = 'PENDING_DELETION', deletion_requested_at = now()<br/>2. portfolios.visibility_mode = 'DRAFT_PRIVATE', active_published_version_id = NULL<br/>3. slug_reservations.status = 'RELEASED'<br/>4. custom_domains.status = 'REVOKED', revoked_at = now()<br/>5. Revoke auth_sessions (if account delete) + INSERT AuditLog('workspace.deletion.initiated')
    API->>Redis: Immediate UNLINK pub:slug:*, pub:host:*, sess:*, authz:ws:*
    API->>Redis: Enqueue high-priority invalidate_edge_caches (CloudFront < 5 min SLA)
    API-->>Owner: 202 Accepted (Public URLs Immediately Offline -> 404)

    Note over Wrk,CF: Phase B: Governed Permanent Purge (After Configurable Grace Window OQ-OPS-02)
    Wrk->>PG: Select workspaces WHERE status = 'PENDING_DELETION' AND due for purge
    Wrk->>CF: 1. Detach CloudFront Tenant & acm:DeleteCertificate (reclaim ACM quota)<br/>2. Delete S3 s3://pub-media/snapshots/{ws_id}/*<br/>3. Delete S3 s3://private/workspaces/{ws_id}/*
    Wrk->>PG: Atomic Purge Transaction:<br/>- Detach B2B cohort_placements (or preserve personal ws if org-only exit per OQ-B2B-01)<br/>- Anonymize statutory billing_invoices tax PII<br/>- Hard-DELETE cascading tenant rows (portfolios, resumes, profile_*, ai_suggestions, media_assets, workspace_memberships, workspaces)<br/>- Scrub users PII (email_normalized -> 'deleted-{uuid}@purged.invalid', full_name -> 'Deleted User', DROP user_credentials & oauth_accounts)<br/>- INSERT anonymized AuditLog('workspace.deletion.completed')
```

### 5.3 B2B Offboarding vs Personal Erasure Distinction (`FR-ORG-03`, `OQ-B2B-01`)

- **Organization Offboarding / Graduation (`ORG_ADMIN` removes member or cohort graduates):** Sets `cohort_placements.detached_at = now()`, `organization_memberships.status = 'ALUMNI_DETACHED'`, and clears `workspaces.sponsoring_org_id = NULL`. **Zero rows in the individual's `workspaces`, `professional_profiles`, `portfolios`, or `resumes` are deleted.**
- **Individual Erasure Request (`WS_OWNER` deletes personal workspace/account):** Executes the full two-phase takedown and purge above, removing `cohort_placements` via `ON DELETE CASCADE` so the organization no longer retains access to erased personal data.
