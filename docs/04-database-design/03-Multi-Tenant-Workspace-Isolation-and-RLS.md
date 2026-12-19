# Phase 4: Multi-Tenant Workspace Isolation, Composite Foreign Keys, and PostgreSQL RLS

**Document ID:** `DOC-P4-03`  
**Phase:** Phase 4 - Database Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-003` & `ADR-008`; Submitted for Phase 4 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-003`](../00-project-management/01-Architecture-Decision-Log.md#adr-003-workspace-as-server-side-ownership-and-authorization-boundary), [`.cursor/rules/03-security-rules.mdc`](../../.cursor/rules/03-security-rules.mdc), [`03-Auth-RBAC-and-Workspace-Isolation-Architecture.md`](../03-system-architecture/03-Auth-RBAC-and-Workspace-Isolation-Architecture.md), [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md)

---

## 1. Defense-in-Depth Tenancy Philosophy (`Confirmed` via `ADR-003`)

In Portfolio Builder, **`Workspace` is the mandatory server-side ownership, scoping, and security boundary** (`INV-01`, `INV-02`). While application layers (`FastAPI` route guards, domain service cross-entity checks, and `WorkspaceScopedRepository`) enforce authorization first (`DOC-P3-03` Sec. 4), **physical PostgreSQL schema constraints and Row-Level Security (`RLS`) serve as the final, unbypassable safety net**.

Even if an application bug omits a `WHERE workspace_id = :ws_id` filter or passes a cross-workspace entity UUID in a mutation payload, PostgreSQL physically prevents:
1. **Cross-workspace reads or writes** via `FORCE ROW LEVEL SECURITY` (`SET LOCAL app.current_workspace_id`).
2. **Cross-workspace foreign-key attachment** via composite `(workspace_id, <parent_id>)` foreign keys.
3. **Audit log tampering** via role-level `REVOKE UPDATE, DELETE` and immutability triggers.

```mermaid
flowchart TB
    Req["FastAPI Request / ARQ Worker Task"] --> UoW["SqlAlchemyUnitOfWork.begin(ctx)"]
    UoW --> SetLocal["PostgreSQL Transaction Context (SET LOCAL)<br/>app.rls_mode = 'TENANT'<br/>app.current_workspace_id = '<verified_ws_uuid>'<br/>app.current_user_id = '<verified_user_uuid>'"]
    SetLocal --> Repo["WorkspaceScopedRepository[ModelT]<br/>Explicit SQL: WHERE workspace_id = :ws_id AND id = :id"]
    Repo --> RLS["PostgreSQL Engine: FORCE ROW LEVEL SECURITY<br/>Policy USING & WITH CHECK (workspace_id = current_workspace_id)"]
    RLS --> CompFK["PostgreSQL Engine: Composite Foreign Keys<br/>FOREIGN KEY (workspace_id, parent_id) REFERENCES parent(workspace_id, id)"]
    CompFK --> Commit["Transaction Commit -> SET LOCAL Automatically Cleared<br/>(Zero Connection Pool Context Bleed)"]
```

---

## 2. Complete Table Tenancy Classification (`67` Tables)

Every table in [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md) belongs to one of four strict tenancy classes:

| Tenancy Class | Count | Tables Included | `workspace_id` Rule | PostgreSQL RLS Policy Type |
|---|---|---|---|---|
| **Class A1: Strict Workspace-Scoped Authoring & Assets** | `38` | `workspace_memberships`, `workspace_invitations`, `workspace_export_jobs`, `professional_profiles`, all `18` `profile_*` child/join/staging tables, `cms_review_comments`, `portfolios`, `portfolio_section_configs`, `portfolio_item_selections`, `portfolio_copy_overrides`, `resumes`, `resume_section_configs`, `resume_item_selections`, `resume_copy_overrides`, `resume_versions`, `resume_export_artifacts`, `ai_suggestions`, `ai_usage_ledger`, `media_assets`, `workspace_entitlement_overrides`, `portfolio_analytics_daily` | `workspace_id UUID NOT NULL` (denormalized onto every child/join table, zero multi-hop joins required) | **Strict Tenant Policy** (`TENANT` match + `ADMIN_AUDITED` read-only inspection where authorized) |
| **Class A2: Workspace-Scoped with Public Resolver Read Seam** | `6` | `published_versions`, `slug_reservations`, `custom_domains`, `domain_verification_attempts` (tenant/admin only), `published_media_pins`, `shared_access_links`, `analytics_events` (insert seam) | `workspace_id UUID NOT NULL` | **Tenant Write + Controlled Public Resolver Policy** (`rls_mode = 'PUBLIC_RESOLVER'` restricted strictly to `ACTIVE` / published rows; `domain_verification_attempts` excluded from public mode) |
| **Class B: Root Containers & Hybrid B2B / Billing Scope** | `11` | `workspaces`, `organizations`, `organization_memberships`, `cohorts`, `cohort_placements`, `organization_invitations`, `subscriptions`, `billing_invoices`, `moderation_cases`, `audit_logs` | Root `id` (`workspaces`), `organization_id` (`B2B`), or nullable `workspace_id` + `organization_id` (`subscriptions`, `audit_logs`) | **Scoped Container Policy** (`id = current_workspace_id` or `organization_id = current_org_id` or `ADMIN_AUDITED`) |
| **Class C: Global Identity, Catalog & Idempotency Registries** | `11` | `users`, `user_credentials`, `oauth_accounts`, `auth_sessions`, `verification_tokens`, `templates`, `template_versions`, `ai_prompt_templates`, `billing_plans`, `plan_entitlements`, `payment_webhook_events`, `system_reserved_handles` | Global (no `workspace_id`; `templates.org_owner_id` optional for B2B templates) | Application-facade controlled (`Identity`, `Templates`, `Billing`, `Admin`); `user_credentials` & `auth_sessions` restricted to `Identity` service context |

*(Note: Counting `domain_verification_attempts` in A1 (`39`) and the `5` public-seam tables (`published_versions`, `slug_reservations`, `custom_domains`, `published_media_pins`, `shared_access_links`) + `analytics_events` (`6` in A2) + `10` in B + `12` in C = **`67` physical tables total**.)*

---

## 3. Denormalized `workspace_id` & Composite Foreign-Key Integrity

### 3.1 Why Single-Column `id` Foreign Keys Are Insufficient in Multi-Tenant SaaS

If `portfolios` had only `FOREIGN KEY (profile_id) REFERENCES professional_profiles(id)` and `profile_project_media` had only `FOREIGN KEY (media_asset_id) REFERENCES media_assets(id)`, a bug in an API handler could allow `Workspace A` to bind `Workspace B`'s `profile_id` or `media_asset_id` into `Workspace A`'s portfolio, causing **cross-tenant career data or private S3 image exfiltration** when `Workspace A` publishes!

### 3.2 Mandatory Composite `(workspace_id, <fk_id>)` Pattern (`Confirmed` Architecture)

1. **Parent Anchor Constraint:** Every workspace-owned parent table (`professional_profiles`, `profile_experiences`, `profile_projects`, `profile_skills`, `profile_custom_sections`, `media_assets`, `portfolios`, `portfolio_section_configs`, `published_versions`, `custom_domains`, `resumes`, `resume_section_configs`, `resume_versions`, `ai_suggestions`) declares:
   ```sql
   CONSTRAINT uq_<table>_workspace_id_id UNIQUE (workspace_id, id)
   ```
2. **Child Composite Foreign Key:** Every child or cross-module tenant reference includes `workspace_id` in the `FOREIGN KEY` tuple:

```sql
-- Example 1: Preventing cross-workspace Profile -> Portfolio attachment
ALTER TABLE portfolios
    ADD CONSTRAINT fk_portfolios_workspace_id_profile_id_professional_profiles
    FOREIGN KEY (workspace_id, profile_id)
    REFERENCES professional_profiles (workspace_id, id)
    ON DELETE RESTRICT;

-- Example 2: Preventing cross-workspace MediaAsset injection into a Project
ALTER TABLE profile_project_media
    ADD CONSTRAINT fk_profile_project_media_ws_project_profile_projects
    FOREIGN KEY (workspace_id, project_id)
    REFERENCES profile_projects (workspace_id, id)
    ON DELETE CASCADE,
    ADD CONSTRAINT fk_profile_project_media_ws_media_media_assets
    FOREIGN KEY (workspace_id, media_asset_id)
    REFERENCES media_assets (workspace_id, id)
    ON DELETE CASCADE;

-- Example 3: Preventing cross-workspace MediaAsset pinning during Publish
ALTER TABLE published_media_pins
    ADD CONSTRAINT fk_published_media_pins_ws_media_media_assets
    FOREIGN KEY (workspace_id, media_asset_id)
    REFERENCES media_assets (workspace_id, id)
    ON DELETE RESTRICT;

-- Example 4: Nullable composite FK (MATCH SIMPLE) for Profile Avatar
-- Note: In PostgreSQL, MATCH SIMPLE allows avatar_media_id = NULL while workspace_id IS NOT NULL,
-- whereas when avatar_media_id IS NOT NULL, BOTH (workspace_id, avatar_media_id) must match media_assets!
ALTER TABLE professional_profiles
    ADD CONSTRAINT fk_professional_profiles_ws_avatar_media_assets
    FOREIGN KEY (workspace_id, avatar_media_id)
    REFERENCES media_assets (workspace_id, id)
    MATCH SIMPLE
    ON DELETE SET NULL DEFERRABLE INITIALLY IMMEDIATE;
```

> **PostgreSQL `ON DELETE SET NULL (column)` Precision Note (PostgreSQL 15+ / 16+):** On composite foreign keys where `workspace_id` is `NOT NULL` and the optional reference column (`avatar_media_id`, `badge_media_id`, `active_published_version_id`, `portfolio_id` on `slug_reservations`) is nullable, `Alembic` migrations MUST use PostgreSQL 15+ column-targeted syntax:
> ```sql
> FOREIGN KEY (workspace_id, avatar_media_id)
> REFERENCES media_assets (workspace_id, id)
> ON DELETE SET NULL (avatar_media_id)
> ```
> This nulls **only** `avatar_media_id` when the media asset is deleted, keeping `workspace_id NOT NULL` intact!

### 3.3 Polymorphic Reference Integrity (`*_item_selections`, `*_copy_overrides`, `ai_suggestions`)

Three tables reference heterogeneous career item types via `(source_entity_type, source_entity_id)` or `(target_entity_type, target_entity_id)`:
- `portfolio_item_selections` / `resume_item_selections`
- `portfolio_copy_overrides` / `resume_copy_overrides`
- `ai_suggestions`

Because SQL foreign keys target one table per constraint, cross-workspace attachment on polymorphic columns is blocked by **two simultaneous controls**:
1. **Application Layer (`DOC-P3-03` Sec. 4.2):** `ProfileFacade.assert_entities_owned_by_workspace(workspace_id, typed_ids)` verifies every `(entity_type, entity_id)` inside the same `SqlAlchemyUnitOfWork` before insert/update, and projection builders join strictly on `AND child.workspace_id = :workspace_id`.
2. **Database Layer (`RLS`):** Because all target career tables enforce `RLS` on `workspace_id = current_workspace_id`, even if a foreign UUID were stored inside `portfolio_item_selections.source_entity_id`, querying `profile_experiences` or `profile_projects` during draft preview or snapshot assembly returns **zero rows** for any UUID outside `current_workspace_id`.

---

## 4. PostgreSQL Roles and Row-Level Security (`RLS`) Specification

### 4.1 Least-Privilege Database Role Separation

| PostgreSQL Role | Used By | Attributes | Privileges |
|---|---|---|---|
| `pb_migrator` | `Alembic` pre-deploy ECS task only (credentials in dedicated Secrets Manager ARN) | `NOSUPERUSER CREATEROLE NOCREATEDB BYPASSRLS` | Owns all tables, sequences, partitions, indexes, and RLS policies; executes DDL migrations and partition maintenance. |
| `pb_app_rw` | `fastapi-api` & `arq-worker` runtime pools | `NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS` | `SELECT, INSERT, UPDATE, DELETE` on mutable tables (subject to `FORCE ROW LEVEL SECURITY`); `SELECT, INSERT` **only** on `audit_logs`, `published_versions`, `resume_versions`, `template_versions`, `ai_usage_ledger`. Zero DDL privileges. |
| `pb_support_ro` | Optional direct diagnostic read pool / `SUPPORT_ADMIN` read-only transactions | `NOSUPERUSER NOBYPASSRLS` (`default_transaction_read_only = on`) | `SELECT` on non-credential diagnostic tables (`workspaces`, `portfolios`, `custom_domains`, `domain_verification_attempts`, `ai_usage_ledger`, `audit_logs`); **zero `SELECT` privilege** on `user_credentials`, `auth_sessions`, `verification_tokens`, `oauth_accounts`, `shared_access_links`. |

### 4.2 Safe Session Context Helper Functions (`SQL`)

Using `current_setting('...', true)` (missing-ok = `true`) wrapped in `NULLIF(..., '')` ensures that if `SqlAlchemyUnitOfWork` ever forgets to set context, the helper evaluates to `NULL` rather than throwing a raw cast exception on blank strings, causing `workspace_id = NULL` to evaluate to **`UNKNOWN` (Deny-All `0` rows)**!

```sql
CREATE OR REPLACE FUNCTION app_current_workspace_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT NULLIF(current_setting('app.current_workspace_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_current_org_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT NULLIF(current_setting('app.current_org_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_rls_mode() RETURNS text
LANGUAGE sql STABLE PARALLEL SAFE AS $$
    SELECT COALESCE(NULLIF(current_setting('app.rls_mode', true), ''), 'NONE');
$$;
```

### 4.3 Canonical RLS Policy Definitions

#### Policy Template 1: Strict Tenant Tables (`Class A1` + `domain_verification_attempts`)
Applied to all `39` strict workspace tables (`professional_profiles`, `profile_*`, `portfolios`, `portfolio_*`, `resumes`, `resume_*`, `ai_suggestions`, `ai_usage_ledger`, `media_assets`, `domain_verification_attempts`, `cms_review_comments`, `portfolio_analytics_daily`, `workspace_export_jobs`, etc.):

```sql
ALTER TABLE profile_experiences ENABLE ROW LEVEL SECURITY;
ALTER TABLE profile_experiences FORCE ROW LEVEL SECURITY;

-- 1. Standard Tenant Read/Write Isolation (Default Mode)
CREATE POLICY p_tenant_isolation ON profile_experiences
    FOR ALL
    TO pb_app_rw
    USING (
        app_rls_mode() = 'TENANT'
        AND workspace_id = app_current_workspace_id()
    )
    WITH CHECK (
        app_rls_mode() = 'TENANT'
        AND workspace_id = app_current_workspace_id()
    );

-- 2. Audited Platform/Support Admin Read-Only Policy (Diagnostic Tables Only)
-- Note: Applied ONLY to metadata/diagnostic tables (workspaces, portfolios, custom_domains,
-- domain_verification_attempts, ai_usage_ledger, moderation_cases); NOT applied to career prose
-- unless explicit abuse-review mode is invoked with mandatory ticket_id in AuditLog!
CREATE POLICY p_admin_audited_read ON domain_verification_attempts
    FOR SELECT
    TO pb_app_rw, pb_support_ro
    USING (
        app_rls_mode() IN ('SUPPORT_READONLY', 'PLATFORM_ADMIN')
    );
```

#### Policy Template 2: Public Portfolio Resolution Seam (`Class A2`)
When an anonymous visitor requests `https://portfoliobuilder.com/aarav`, `https://kabir.portfoliobuilder.com`, or `https://www.vikramstudio.com`, the caller does not yet know `workspace_id`. `PublishingFacade.resolve_public_portfolio(...)` opens a read-only unit of work with `SET LOCAL app.rls_mode = 'PUBLIC_RESOLVER'`. RLS permits reading **only active, publicly published routing and snapshot rows** - never drafts, revoked domains, or private media:

```sql
ALTER TABLE slug_reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE slug_reservations FORCE ROW LEVEL SECURITY;

CREATE POLICY p_slug_tenant_all ON slug_reservations
    FOR ALL TO pb_app_rw
    USING (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id())
    WITH CHECK (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id());

CREATE POLICY p_slug_public_resolve_select ON slug_reservations
    FOR SELECT TO pb_app_rw
    USING (
        app_rls_mode() = 'PUBLIC_RESOLVER'
        AND status IN ('ACTIVE', 'COOLDOWN_REDIRECT')
    );

ALTER TABLE custom_domains ENABLE ROW LEVEL SECURITY;
ALTER TABLE custom_domains FORCE ROW LEVEL SECURITY;

CREATE POLICY p_custom_domains_tenant_all ON custom_domains
    FOR ALL TO pb_app_rw
    USING (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id())
    WITH CHECK (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id());

-- Allows public SSR resolution (ACTIVE/DEGRADED) and internal Tier 2 SNI TLS check
CREATE POLICY p_custom_domains_public_resolve_select ON custom_domains
    FOR SELECT TO pb_app_rw
    USING (
        app_rls_mode() = 'PUBLIC_RESOLVER'
        AND status IN ('ACTIVE', 'DEGRADED')
    );

ALTER TABLE published_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE published_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY p_published_versions_tenant_rw ON published_versions
    FOR ALL TO pb_app_rw
    USING (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id())
    WITH CHECK (app_rls_mode() = 'TENANT' AND workspace_id = app_current_workspace_id());

-- Critical Isolation Rule: Public resolver can ONLY read the exact active_published_version_id
-- of a portfolio whose visibility_mode = 'PUBLISHED_PUBLIC' and suspended_at IS NULL!
CREATE POLICY p_published_versions_public_select ON published_versions
    FOR SELECT TO pb_app_rw
    USING (
        app_rls_mode() = 'PUBLIC_RESOLVER'
        AND EXISTS (
            SELECT 1
            FROM portfolios p
            WHERE p.workspace_id = published_versions.workspace_id
              AND p.id = published_versions.portfolio_id
              AND p.active_published_version_id = published_versions.id
              AND p.visibility_mode = 'PUBLISHED_PUBLIC'
              AND p.suspended_at IS NULL
        )
    );
```

---

## 5. `SQLAlchemy 2.0` Async Connection Pool & Transaction Protocol

### 5.1 Zero Context Bleed Across `asyncpg` Pooled Connections

Because `SQLAlchemy` `AsyncEngine` pools persistent TCP connections to `RDS PostgreSQL`, session-level `SET app.current_workspace_id = ...` would be dangerous if a connection returned to the pool without resetting. Portfolio Builder enforces three strict invariants in `SqlAlchemyUnitOfWork`:

1. **`SET LOCAL` Only (Never Session-Scoped `SET`):** `SET LOCAL` in PostgreSQL scopes configuration parameters strictly to the current transaction block (`BEGIN ... COMMIT/ROLLBACK`) and resets automatically at transaction end, even on unhandled exceptions.
2. **No Implicit Autocommit Queries:** `async_sessionmaker(expire_on_commit=False, autobegin=False)` requires entering `async with uow.tenant_transaction(ctx):` (or `uow.public_resolver_transaction()`, `uow.support_readonly_transaction(reason)`), executing `SET LOCAL` as the first statement of the transaction.
3. **`SUPPORT_ADMIN` Hardware Read-Only Lock:** `uow.support_readonly_transaction(reason)` executes `SET TRANSACTION READ ONLY;` + `SET LOCAL app.rls_mode = 'SUPPORT_READONLY';` after writing the mandatory `AuditLog` entry in a separate dedicated audit-append transaction (`DOC-P3-03` Sec. 7).

```python
# Illustrative Phase 8 Contract (Not scaffolded in Phase 4)
async def configure_tenant_tx(session: AsyncSession, workspace_id: UUID, user_id: UUID) -> None:
    await session.execute(
        text(
            "SELECT "
            "set_config('app.rls_mode', 'TENANT', true), "
            "set_config('app.current_workspace_id', :ws_id, true), "
            "set_config('app.current_user_id', :user_id, true)"
        ),
        {"ws_id": str(workspace_id), "user_id": str(user_id)},
    )
```

*(Using parameterized `set_config(..., is_local => true)` prevents SQL injection and batches all context tags into one `asyncpg` round-trip.)*

---

## 6. Mandatory Phase 8-10 Database Isolation Negative Test Suite

Every Phase 8+ implementation PR touching persistence must pass the following automated database-level integration tests against a real `PostgreSQL 16` container running under the non-superuser `pb_app_rw` role (`AGENTS.md` Section 6 DoD #3):

| Test ID | Attack / Bug Vector Simulated | Expected PostgreSQL Enforcement |
|---|---|---|
| `DB-ISO-01` | Execute raw `SELECT * FROM professional_profiles` on `pb_app_rw` **without** calling `set_config('app.current_workspace_id', ...)` | Returns `0` rows (`app_rls_mode() = 'NONE'` default-deny). |
| `DB-ISO-02` | Set context to `Workspace A`, then execute raw `SELECT / UPDATE / DELETE` targeting `Workspace B`'s `profile_experiences.id` | `0` rows returned/affected; `Workspace B` row remains untouched. |
| `DB-ISO-03` | Set context to `Workspace A`, attempt `INSERT INTO profile_experiences (workspace_id, ...)` passing `Workspace B`'s UUID | Rejected by RLS `WITH CHECK` violation (`42501 new row violates row-level security policy`). |
| `DB-ISO-04` | Attempt to attach `Workspace B`'s `media_assets.id` to `Workspace A`'s `profile_project_media` or `professional_profiles.avatar_media_id` | Rejected by composite foreign key `(workspace_id, media_asset_id)` (`23503 foreign_key_violation`). |
| `DB-ISO-05` | Set `app.rls_mode = 'PUBLIC_RESOLVER'` and query `published_versions` for a `DRAFT_PRIVATE`, unpublished, rolled-back, or `SUSPENDED_MODERATION` portfolio | Returns `0` rows; only the `active_published_version_id` of an active `PUBLISHED_PUBLIC` portfolio is visible. |
| `DB-ISO-06` | Attempt `UPDATE audit_logs SET action_key = '...'` or `DELETE FROM audit_logs` as `pb_app_rw` | Rejected by PostgreSQL privilege error (`42501 permission denied for table audit_logs`). |
| `DB-ISO-07` | Delete a `media_assets` row referenced by `professional_profiles.avatar_media_id` | `ON DELETE SET NULL (avatar_media_id)` sets `avatar_media_id = NULL` while preserving `workspace_id NOT NULL`. |
