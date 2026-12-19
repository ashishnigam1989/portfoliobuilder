# Phase 4: Domain Entity-Relationship Architecture and Module Ownership

**Document ID:** `DOC-P4-01`  
**Phase:** Phase 4 - Database Design  
**Status:** `Proposed` (Submitted for Phase 4 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`AGENTS.md`](../../AGENTS.md), [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md) (`ADR-001`..`ADR-011`), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md), [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md)

---

## 1. Purpose, Scope, and Epistemic Discipline

This specification defines the overarching relational schema architecture, physical naming conventions, 16-module ownership boundaries, and modular Entity-Relationship Diagrams (ERDs) for **Portfolio Builder** on **Amazon RDS for PostgreSQL 16+** (`SQLAlchemy 2.0` async + `Alembic`, `ADR-008`).

### 1.1 Epistemic Classification Summary

| Classification | Application in `DOC-P4-01` |
|---|---|
| `Confirmed` | `PostgreSQL 16+`, `SQLAlchemy 2.0` async (`asyncpg`), `Alembic`, `Redis 7+` (`ARQ`) stack (`ADR-008`); 16-module monolith boundary (`ADR-001`, `ADR-007`); `Workspace` tenancy boundary (`ADR-003`); `ProfessionalProfile` vs `Portfolio` vs `Resume` separation (`ADR-004`); `AISuggestion` human approval gate (`ADR-005`, `ADR-010`); 3-mode publishing (`ADR-006`, `ADR-009`); dual-gateway billing abstraction (`ADR-011`). |
| `Proposed` | Physical table topology (`67` physical tables), `UUIDv7` primary key standard, optimistic concurrency `version` conventions, lifecycle classifications, and cross-module foreign-key seams awaiting Phase 4 Gate approval. |
| `Inferred` | Single-writer module table ownership and composite `(workspace_id, id)` unique parent keys derived directly from `ADR-001` and `ADR-003`. |
| `Open` | Cardinality and policy decisions (`OQ-WS-01..04`, `OQ-PROF-01..04`, `OQ-TPL-04`, `OQ-RES-01,03,04`, `OQ-PUB-01..05`, `OQ-AI-03..04`, `OQ-B2B-01..04`, `OQ-BILL-01..02`, `OQ-OPS-01..03`), preserved behind configurable data-driven constraints rather than destructive DDL assumptions. |

---

## 2. Physical PostgreSQL & SQLAlchemy 2.0 Conventions (`Proposed` Baseline)

### 2.1 Single Schema, Module-Owned Tables (`ADR-001`, `ADR-008`)

1. **Unified Database & `public` Schema:** All tables reside in one `PostgreSQL 16+` database (`portfoliobuilder`) under the `public` schema, managed by a single linear `Alembic` migration tree in `src/backend/migrations/` (`DOC-P3-02` Sec. 5).
2. **Strict Single-Module Write Ownership:** Every table is mapped by `SQLAlchemy 2.0` ORM models inside **exactly one** owning module (`src/backend/app/modules/<owner>/infrastructure/orm.py`). No other module may import that ORM class or issue `INSERT`, `UPDATE`, or `DELETE` statements against that table.
3. **Physical Foreign Keys + Application Facade Reads:** Cross-module foreign keys (for example `portfolios.workspace_id -> workspaces.id` or `portfolios.template_id -> templates.id`) are enforced physically by PostgreSQL for referential integrity, while runtime cross-module reads and mutations execute exclusively through public `contracts.py` facades inside a shared `SqlAlchemyUnitOfWork`.

### 2.2 Global Data Type, Key, and Lifecycle Standards

| Concern | Physical Standard | Engineering Rationale |
|---|---|---|
| **Primary Keys (`id`)** | `UUID NOT NULL` generated as **`UUIDv7`** (RFC 9562 time-ordered 48-bit ms timestamp + 74-bit CSPRNG random bits) | Combines global uniqueness and unguessable anti-enumeration entropy with monotonic B-tree append locality, avoiding `UUIDv4` random page splits and write amplification on RDS. |
| **Timestamps** | `TIMESTAMPTZ NOT NULL DEFAULT now()` | Always stored in UTC; converted to user timezone (`Asia/Calcutta` or browser locale) strictly at presentation boundaries. |
| **Enumerated States** | `VARCHAR(40) NOT NULL` + named PostgreSQL `CHECK` constraint | Avoids `ALTER TYPE ... ADD VALUE` transactional lock pitfalls and inability to drop enum values during zero-downtime `Alembic` expand/contract migrations (`DOC-P4-06`), while preserving strict DB-level domain validation. |
| **Case-Insensitive Identifiers** | Pre-normalized lowercase `VARCHAR` (`email_normalized`, `slug_normalized`, `hostname_normalized`) + `CHECK (col = lower(col))` | Avoids `citext` extension index quirks and guarantees deterministic equality joins, Redis cache key parity, and B-tree prefix performance. |
| **Optimistic Concurrency** | `version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)` (`SQLAlchemy` `version_id_col`) | Prevents lost updates during concurrent studio tabs, reviewer comments, or background worker state transitions (`UPDATE ... SET version = version + 1 WHERE id = :id AND version = :expected`). |
| **Structured Payloads** | `JSONB NOT NULL` with mandatory top-level `"schema_version"` key (`DOC-P4-04`) | Combines relational foreign-key safety on structural columns with versioned flexibility for rich-text ASTs, theme tokens, and frozen snapshots. |
| **Monetary & Token Counters** | `BIGINT NOT NULL` (`estimated_cost_micros_usd`, `size_bytes`, token counts) | Eliminates IEEE-754 floating-point rounding drift in AI cost ledgers, storage quotas, and billing invoices. |

### 2.3 Five Table Lifecycle Archetypes

Every table in [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md) follows one explicit persistence lifecycle:

1. **`MUTABLE_VERSIONED`:** Active authoring entities (`workspaces`, `professional_profiles`, `profile_*`, `portfolios`, `resumes`, `custom_domains`, `subscriptions`) supporting `UPDATE` guarded by `version` optimistic locking.
2. **`SOFT_ARCHIVABLE`:** Root identity and tenancy containers (`users`, `workspaces`, `organizations`, `media_assets`) carrying lifecycle status + `deleted_at TIMESTAMPTZ NULL` to support immediate public takedown followed by governed asynchronous erasure (`OQ-OPS-02`).
3. **`IMMUTABLE_SNAPSHOT`:** Frozen historical artifacts (`template_versions`, `published_versions`, `resume_versions`, `published_media_pins`). Rows are written once via `INSERT` and **never mutated in place** (`INV-05`, `FR-RES-03`).
4. **`APPEND_ONLY_LEDGER`:** Tamper-evident compliance and metering streams (`audit_logs`, `ai_usage_ledger`, `domain_verification_attempts`, `analytics_events`), time-partitioned where high-volume (`DOC-P4-06`) with `UPDATE`/`DELETE` privileges revoked from the application DB role on `audit_logs`.
5. **`EPHEMERAL_HARD_DELETE`:** Short-lived tokens, staging imports, and fine-grained draft join rows (`verification_tokens`, `profile_import_stagings`, `portfolio_item_selections`, `resume_item_selections`) safely replaced or purged on expiry/cascade.

### 2.4 Mandatory `SQLAlchemy` Constraint Naming Convention

To guarantee deterministic `Alembic` autogenerate diffs and reliable constraint drops across staging and production:

```python
POSTGRES_NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
```

---

## 3. 16-Module Table Ownership & Cross-Module Seam Matrix (`ADR-001`)

The table below maps all `67` physical PostgreSQL tables across the `16` FastAPI domain modules defined in `DOC-P3-02`. Modules without owned tables (`authorization`) operate as stateless policy engines over Tier 1 facades and Redis caches.

| # | FastAPI Module | Tier | Owned PostgreSQL Tables (Exclusive Write Authority) | Tenant Scope | Inbound Facade Read Consumers | Outbound Physical FK Dependencies |
|---|---|---|---|---|---|---|
| 1 | `audit` | T0 | `audit_logs` (partitioned) | Hybrid (`workspace_id` nullable for global events) | `admin` (`AuditQueryFacade`) | None (decoupled UUID pointers so user/workspace purge never breaks audit history) |
| 2 | `identity` | T1 | `users`, `user_credentials`, `oauth_accounts`, `auth_sessions`, `verification_tokens` | Global (`user_id`) | `authorization`, `workspace`, `organization`, `admin` | `users.id` |
| 3 | `workspace` | T1 | `workspaces`, `workspace_memberships`, `workspace_invitations`, `workspace_export_jobs` | Root Tenant (`workspace_id`) | All T1-T4 modules (`WorkspaceFacade`) | `users.id`, `organizations.id` (`SET NULL`) |
| 4 | `organization` | T1 | `organizations`, `organization_memberships`, `cohorts`, `cohort_placements`, `organization_invitations` | B2B Org (`organization_id`) | `authorization`, `workspace`, `billing`, `admin` | `users.id`, `workspaces.id` (`CASCADE` on workspace purge) |
| 5 | `authorization` | T1 | *None (Stateless PDP + Redis `authz:*` cache)* | N/A | All API routers & services | Reads via `identity`, `workspace`, `organization` facades |
| 6 | `billing` | T1/T3 | `billing_plans`, `plan_entitlements`, `workspace_entitlement_overrides`, `subscriptions`, `payment_webhook_events`, `billing_invoices` | Global Catalog + Scoped (`workspace_id` / `organization_id`) | All feature modules via `EntitlementServicePort` | `workspaces.id`, `organizations.id`, `billing_plans.id` |
| 7 | `media` | T2 | `media_assets`, `published_media_pins` | Tenant (`workspace_id`) | `profile`, `portfolio`, `publishing`, `resume`, `admin` | `workspaces.id`, `users.id` |
| 8 | `templates` | T2 | `templates`, `template_versions` | Global Catalog (+ optional `org_owner_id` `OQ-B2B-03`) | `portfolio`, `publishing`, `resume`, `admin` | `organizations.id` (`SET NULL`), `users.id` |
| 9 | `profile` | T2 | `professional_profiles`, `profile_experiences`, `profile_experience_highlights`, `profile_educations`, `profile_skills`, `profile_experience_skills`, `profile_projects`, `profile_project_highlights`, `profile_project_skills`, `profile_project_media`, `profile_certifications`, `profile_publications`, `profile_achievements`, `profile_services`, `profile_testimonials`, `profile_custom_sections`, `profile_custom_section_items`, `profile_social_links`, `profile_import_stagings` | Tenant (`workspace_id`) | `cms`, `portfolio`, `publishing`, `resume`, `ai` | `workspaces.id`, `(workspace_id, media_assets.id)` |
| 10 | `cms` | T3 | `cms_review_comments` (`Conditional on OQ-WS-04, OQ-B2B-02`) | Tenant (`workspace_id`) | Studio UI (`CMSFacade`) | `workspaces.id`, `users.id` |
| 11 | `portfolio` | T3 | `portfolios`, `portfolio_section_configs`, `portfolio_item_selections`, `portfolio_copy_overrides` | Tenant (`workspace_id`) | `cms`, `publishing`, `ai`, `admin` | `(workspace_id, professional_profiles.id)`, `templates.id`, `template_versions.id` |
| 12 | `publishing` | T3 | `published_versions`, `slug_reservations`, `custom_domains`, `domain_verification_attempts`, `shared_access_links` | Tenant (`workspace_id`) | Public SSR Renderer, `analytics`, `admin` | `(workspace_id, portfolios.id)`, `template_versions.id`, `(workspace_id, published_media_pins)` |
| 13 | `resume` | T3 | `resumes`, `resume_section_configs`, `resume_item_selections`, `resume_copy_overrides`, `resume_versions`, `resume_export_artifacts` | Tenant (`workspace_id`) | `cms`, `ai` | `(workspace_id, professional_profiles.id)`, `templates.id`, `template_versions.id` |
| 14 | `ai` | T3 | `ai_prompt_templates`, `ai_suggestions`, `ai_usage_ledger` (partitioned) | Tenant (`workspace_id`) + Global Prompt Registry | `cms`, `profile`, `portfolio`, `resume`, `admin` | `workspaces.id`, `organizations.id`, `users.id` |
| 15 | `analytics` | T3 | `analytics_events` (partitioned), `portfolio_analytics_daily` | Tenant (`workspace_id`) | `cms` / Studio Analytics (`Phase-Next`) | `(workspace_id, portfolios.id)` |
| 16 | `admin` | T4 | `system_reserved_handles`, `moderation_cases` | Global Ops (`target_workspace_id` nullable/FK) | `publishing` (`is_reserved_handle`), Ops Console | `workspaces.id`, `portfolios.id`, `custom_domains.id`, `users.id` |

> **Cross-Module Cycle Avoidance Note (`published_media_pins`):** Although `media` owns `published_media_pins` (`S3` object lifecycle and GC), `published_media_pins.published_version_id` stores a logical UUID indexed for lookup (or `publishing` invokes `MediaFacade.pin_snapshot_assets(...)` post-snapshot creation within the same `SqlAlchemyUnitOfWork`) so Tier 2 (`media`) never imports Tier 3 (`publishing`) in Python (`DOC-P3-02` Sec. 3).

---

## 4. Modular Domain Entity-Relationship Diagrams (Mermaid ERDs)

### 4.1 Domain ERD 1: Identity, Workspace Tenancy & B2B Organization Model (`ADR-003`)

Notice how `cohort_placements` connects an `Organization` / `Cohort` to a member's `Workspace` via an explicit, detachable sponsorship/placement record (`detached_at`), guaranteeing that revoking institutional membership or graduating a student **never deletes or transfers ownership** of the student's personal `Workspace` or `ProfessionalProfile` (`FR-ORG-03`, `OQ-B2B-01`).

```mermaid
erDiagram
    users ||--o| user_credentials : "has Argon2id hash"
    users ||--o{ oauth_accounts : "links OAuth/SSO"
    users ||--o{ auth_sessions : "authenticates"
    users ||--o{ verification_tokens : "redeems"

    users ||--o{ workspaces : "owns (owner_user_id)"
    workspaces ||--o{ workspace_memberships : "grants RBAC"
    users ||--o{ workspace_memberships : "holds role"
    workspaces ||--o{ workspace_invitations : "invites"
    workspaces ||--o{ workspace_export_jobs : "exports GDPR/DPDP archive"

    organizations ||--o{ organization_memberships : "employs/enrolls"
    users ||--o{ organization_memberships : "belongs to org"
    organizations ||--o{ cohorts : "organizes batches"
    organizations ||--o{ organization_invitations : "bulk invites"
    cohorts ||--o{ cohort_placements : "tracks readiness"
    workspaces ||--o{ cohort_placements : "affiliates non-destructively"
    organizations |o--o{ workspaces : "optional org-owned ws"

    users {
        uuid id PK "UUIDv7"
        varchar email_normalized UK "lowercase unique"
        timestamptz email_verified_at
        varchar status "ACTIVE|SUSPENDED|PENDING_DELETION"
        varchar platform_role "NULL|PLATFORM_ADMIN|SUPPORT_ADMIN"
        int session_epoch "global revocation counter"
        int version
    }
    user_credentials {
        uuid user_id PK,FK
        text password_hash "Argon2id encoded"
        smallint hash_params_version
        timestamptz password_changed_at
    }
    oauth_accounts {
        uuid id PK
        uuid user_id FK
        varchar provider "GOOGLE|GITHUB|LINKEDIN|OIDC"
        varchar provider_subject_id "UK with provider"
    }
    auth_sessions {
        uuid id PK
        uuid user_id FK
        varchar token_sha256 UK
        timestamptz expires_at
        timestamptz step_up_verified_at "30m admin freshness"
        timestamptz revoked_at
    }
    workspaces {
        uuid id PK "UUIDv7 + UK(id,id)"
        varchar workspace_kind "PERSONAL|ORGANIZATIONAL"
        uuid owner_user_id FK
        uuid sponsoring_org_id FK "nullable ON DELETE SET NULL"
        varchar status "ACTIVE|SUSPENDED|PENDING_DELETION"
        jsonb settings_jsonb
        int version
    }
    workspace_memberships {
        uuid id PK
        uuid workspace_id FK
        uuid user_id FK "UK(workspace_id,user_id)"
        varchar role "WS_OWNER|WS_EDITOR|WS_REVIEWER"
        varchar status "ACTIVE|REVOKED"
    }
    organizations {
        uuid id PK
        varchar slug_normalized UK
        varchar org_type "UNIVERSITY|COLLEGE|BOOTCAMP|COMPANY|AGENCY"
        varchar status
        jsonb branding_jsonb
        int version
    }
    cohorts {
        uuid id PK
        uuid organization_id FK
        varchar name
        varchar code "UK(organization_id,code)"
        date graduation_or_end_date
    }
    cohort_placements {
        uuid id PK
        uuid organization_id FK
        uuid cohort_id FK
        uuid member_user_id FK
        uuid affiliated_workspace_id FK "personal career boundary"
        varchar readiness_status
        timestamptz consent_granted_at
        timestamptz detached_at "alumni offboarding seam"
    }
```

---

### 4.2 Domain ERD 2: Canonical `ProfessionalProfile` & Inclusive Career Sections (`ADR-004`)

Every child table carries `workspace_id` and references `professional_profiles (workspace_id, id)` via composite foreign keys. Individual `profile_experience_highlights` and `profile_project_highlights` have stable `UUIDv7` primary keys so `Resumes` can cherry-pick specific bullets and `AISuggestions` can target individual items without positional array drift (`FR-PROF-01..05`).

```mermaid
erDiagram
    workspaces ||--o{ professional_profiles : "scopes (1:1 default via partial UK)"
    professional_profiles ||--o{ profile_experiences : "contains"
    profile_experiences ||--o{ profile_experience_highlights : "orders bullets"
    profile_experiences ||--o{ profile_experience_skills : "tags skills"

    professional_profiles ||--o{ profile_educations : "contains"
    professional_profiles ||--o{ profile_skills : "catalogs"

    professional_profiles ||--o{ profile_projects : "showcases"
    profile_projects ||--o{ profile_project_highlights : "orders bullets"
    profile_projects ||--o{ profile_project_skills : "tags skills"
    profile_projects ||--o{ profile_project_media : "attaches visuals"

    professional_profiles ||--o{ profile_certifications : "verifies"
    professional_profiles ||--o{ profile_publications : "publishes"
    professional_profiles ||--o{ profile_achievements : "recognizes"
    professional_profiles ||--o{ profile_services : "offers (freelancer/consultant)"
    professional_profiles ||--o{ profile_testimonials : "social proof"
    professional_profiles ||--o{ profile_custom_sections : "extends"
    profile_custom_sections ||--o{ profile_custom_section_items : "orders items"
    professional_profiles ||--o{ profile_social_links : "links external"
    professional_profiles ||--o{ profile_import_stagings : "stages resume import"

    professional_profiles {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        boolean is_primary "OQ-WS-03 1:1 default seam"
        varchar full_name
        varchar headline
        varchar career_stage
        jsonb summary_ast
        jsonb location_jsonb
        jsonb contact_preferences_jsonb
        uuid avatar_media_id FK
        smallint completeness_score
        int version
    }
    profile_experiences {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid profile_id FK
        varchar engagement_type "FULL_TIME|INTERNSHIP|FREELANCE|CONSULTING|FOUNDER..."
        varchar role_title
        varchar organization_name
        char start_year_month "YYYY-MM"
        char end_year_month "YYYY-MM nullable"
        boolean is_current
        int sort_order
        int version
    }
    profile_experience_highlights {
        uuid id PK
        uuid workspace_id FK
        uuid experience_id FK
        text highlight_text
        int sort_order
        int version
    }
    profile_educations {
        uuid id PK
        uuid workspace_id FK
        uuid profile_id FK
        varchar institution_name
        varchar credential_type
        varchar field_of_study
        int sort_order
    }
    profile_projects {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid profile_id FK
        varchar title
        varchar project_category
        jsonb summary_ast
        jsonb links_jsonb
        int sort_order
        int version
    }
    profile_skills {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid profile_id FK
        varchar name
        varchar name_normalized
        varchar category
        int sort_order
    }
    profile_certifications {
        uuid id PK
        uuid workspace_id FK
        uuid profile_id FK
        varchar name
        varchar issuing_organization
        int sort_order
    }
    profile_publications {
        uuid id PK
        uuid workspace_id FK
        uuid profile_id FK
        varchar title
        varchar publisher_or_venue
        int sort_order
    }
    profile_services {
        uuid id PK
        uuid workspace_id FK
        uuid profile_id FK
        varchar service_title
        jsonb description_ast
        int sort_order
    }
    profile_testimonials {
        uuid id PK
        uuid workspace_id FK
        uuid profile_id FK
        varchar author_name
        text quote_text
        int sort_order
    }
    profile_custom_sections {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid profile_id FK
        varchar section_title
        int sort_order
    }
    profile_import_stagings {
        uuid id PK
        uuid workspace_id FK
        uuid profile_id FK
        uuid source_media_id FK
        varchar status "PARSING|PENDING_USER_REVIEW|COMMITTED|DISCARDED"
        jsonb extracted_payload_jsonb
    }
```

---

### 4.3 Domain ERD 3: `Templates`, `Portfolio` Overrides, `PublishedVersion` & 3-Mode Domains (`ADR-004`, `ADR-006`, `ADR-009`)

`portfolio_section_configs`, `portfolio_item_selections`, and `portfolio_copy_overrides` map against **canonical slot keys** (`HERO`, `SUMMARY`, `EXPERIENCE`, `PROJECTS`, `SKILLS`, `EDUCATION`, `CERTIFICATIONS`, `PUBLICATIONS`, `ACHIEVEMENTS`, `SERVICES`, `TESTIMONIALS`, `CUSTOM`, `CONTACT`) and canonical `ProfessionalProfile` entity IDs. Switching `portfolios.template_id` therefore preserves 100% of career facts, item curations, and copy overrides (`INV-03`, `INV-04`).

```mermaid
erDiagram
    templates ||--o{ template_versions : "publishes immutable semver"
    templates ||--o{ portfolios : "styles"
    template_versions ||--o{ portfolios : "pins draft version"
    professional_profiles ||--o{ portfolios : "projects into web"

    portfolios ||--o{ portfolio_section_configs : "orders canonical slots"
    portfolio_section_configs ||--o{ portfolio_item_selections : "curates profile items"
    portfolios ||--o{ portfolio_copy_overrides : "layers local overrides"

    portfolios ||--o{ published_versions : "freezes immutable snapshots"
    template_versions ||--o{ published_versions : "pins live renderer"
    published_versions ||--o{ published_media_pins : "allowlists public CDN assets"

    portfolios ||--o{ slug_reservations : "binds Mode A /slug & Mode B subdomain"
    portfolios ||--o{ custom_domains : "binds Mode C verified domain"
    custom_domains ||--o{ domain_verification_attempts : "logs DNS/TLS checks"
    portfolios ||--o{ shared_access_links : "optional unlisted token (OQ-PUB-05)"

    templates {
        uuid id PK
        varchar slug UK
        varchar template_kind "PORTFOLIO|RESUME"
        varchar persona_category
        varchar status "DRAFT|ACTIVE|DEPRECATED"
        uuid latest_version_id FK
    }
    template_versions {
        uuid id PK
        uuid template_id FK
        varchar semver "UK(template_id,semver)"
        varchar renderer_key
        jsonb slot_schema_jsonb
        jsonb theme_token_schema_jsonb
        timestamptz published_at "IMMUTABLE"
    }
    portfolios {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid profile_id FK
        uuid template_id FK
        uuid pinned_template_version_id FK
        uuid active_published_version_id FK "nullable when unpublished"
        varchar visibility_mode "DRAFT_PRIVATE|PUBLISHED_PUBLIC|UNLISTED_SHARED"
        varchar canonical_url_mode "PATH|SUBDOMAIN|CUSTOM_DOMAIN"
        jsonb theme_tokens_jsonb
        jsonb seo_settings_jsonb
        int version
    }
    portfolio_section_configs {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid portfolio_id FK
        varchar section_slot_key
        boolean is_visible
        int sort_order
    }
    portfolio_item_selections {
        uuid id PK
        uuid workspace_id FK
        uuid portfolio_id FK
        uuid section_config_id FK
        varchar source_entity_type
        uuid source_entity_id
        int sort_order
    }
    portfolio_copy_overrides {
        uuid id PK
        uuid workspace_id FK
        uuid portfolio_id FK
        varchar target_entity_type
        uuid target_entity_id "nullable for root fields"
        varchar field_key
        jsonb override_payload_jsonb
        int version
    }
    published_versions {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid portfolio_id FK
        int version_number "UK(portfolio_id,version_number)"
        uuid template_version_id FK
        smallint snapshot_schema_version
        jsonb snapshot_payload_jsonb "IMMUTABLE"
        varchar content_checksum_sha256
        timestamptz published_at
    }
    slug_reservations {
        uuid id PK
        uuid workspace_id FK
        uuid portfolio_id FK
        varchar slug_normalized "Partial UK on active/cooldown"
        varchar status "ACTIVE|COOLDOWN_REDIRECT|RELEASED"
        timestamptz cooldown_until
    }
    custom_domains {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid portfolio_id FK
        varchar hostname_normalized "Partial UK when not REVOKED/EXPIRED"
        varchar tls_tier "TIER1_CLOUDFRONT_ACM|TIER2_NLB_ACME"
        varchar status "PENDING_DNS|VERIFYING|PROVISIONING_TLS|ACTIVE|DEGRADED|REVOKED"
        varchar txt_challenge_name
        varchar txt_challenge_value
        varchar acm_certificate_arn
        int version
    }
```

---

### 4.4 Domain ERD 4: Role-Targeted `Resume`, `ResumeVersion` History & Exports (`ADR-004`)

`Resume` maintains its own layout schema (`template_kind = 'RESUME'`), curated item and bullet selections (`selected_highlight_ids_jsonb`), role-specific overrides, immutable `resume_versions` (`FR-RES-03`, `OQ-RES-03`), and private S3 export artifacts (`PDF` and `DOCX` seam per `OQ-RES-01`).

```mermaid
erDiagram
    professional_profiles ||--o{ resumes : "projects into role-specific docs"
    templates ||--o{ resumes : "applies ATS layout"
    resumes ||--o{ resume_section_configs : "orders ATS sections"
    resume_section_configs ||--o{ resume_item_selections : "curates items & bullet IDs"
    resumes ||--o{ resume_copy_overrides : "layers role phrasing"
    resumes ||--o{ resume_versions : "saves immutable snapshots"
    resume_versions ||--o{ resume_export_artifacts : "renders PDF/DOCX to S3"

    resumes {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid profile_id FK
        varchar title
        varchar target_role_title
        uuid template_id FK
        uuid pinned_template_version_id FK
        jsonb formatting_tokens_jsonb
        int latest_version_number
        int version
    }
    resume_section_configs {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid resume_id FK
        varchar section_slot_key
        boolean is_visible
        int sort_order
    }
    resume_item_selections {
        uuid id PK
        uuid workspace_id FK
        uuid resume_id FK
        uuid section_config_id FK
        varchar source_entity_type
        uuid source_entity_id
        jsonb selected_highlight_ids_jsonb "ordered bullet UUIDs"
        int sort_order
    }
    resume_copy_overrides {
        uuid id PK
        uuid workspace_id FK
        uuid resume_id FK
        varchar target_entity_type
        uuid target_entity_id
        varchar field_key
        jsonb override_payload_jsonb
    }
    resume_versions {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        uuid resume_id FK
        int version_number "UK(resume_id,version_number)"
        varchar version_label
        uuid template_version_id FK
        jsonb snapshot_payload_jsonb "IMMUTABLE"
        timestamptz created_at
    }
    resume_export_artifacts {
        uuid id PK
        uuid workspace_id FK
        uuid resume_version_id FK
        varchar export_format "PDF|DOCX"
        varchar status "QUEUED|RENDERING|READY|FAILED|EXPIRED"
        text s3_key
        bigint file_size_bytes
    }
```

---

### 4.5 Domain ERD 5: `AI`, `Media`, Dual-Gateway `Billing`, `Analytics`, `Admin` & `Audit` (`ADR-005`, `ADR-010`, `ADR-011`)

```mermaid
erDiagram
    workspaces ||--o{ ai_suggestions : "gates AI outputs (PENDING_REVIEW)"
    ai_prompt_templates ||--o{ ai_suggestions : "versions closed-world prompt"
    workspaces ||--o{ ai_usage_ledger : "meters tokens & cost"

    workspaces ||--o{ media_assets : "owns S3 uploads"
    media_assets ||--o{ published_media_pins : "promotes public copy"

    billing_plans ||--o{ plan_entitlements : "configures capability caps"
    billing_plans ||--o{ subscriptions : "governs"
    workspaces ||--o{ subscriptions : "subscribes B2C"
    organizations ||--o{ subscriptions : "subscribes B2B"
    workspaces ||--o{ workspace_entitlement_overrides : "grants overrides"
    subscriptions ||--o{ billing_invoices : "records GST/VAT invoices"

    portfolios ||--o{ analytics_events : "buffers cookieless hits"
    portfolios ||--o{ portfolio_analytics_daily : "aggregates daily metrics"

    workspaces ||--o{ moderation_cases : "tracks abuse takedowns"
    workspaces ||--o{ cms_review_comments : "stores mentor feedback"

    ai_suggestions {
        uuid id PK
        uuid workspace_id FK
        varchar capability_key
        varchar target_domain "PROFILE|PORTFOLIO_OVERRIDE|RESUME_OVERRIDE"
        varchar target_entity_type
        uuid target_entity_id
        varchar status "REQUESTED|PENDING_REVIEW|APPROVED|EDITED_AND_APPROVED|REJECTED|SUPERSEDED|EXPIRED|FAILED"
        jsonb source_facts_snapshot_jsonb
        jsonb suggested_payload_jsonb
        jsonb approved_final_payload_jsonb
        int version
    }
    ai_usage_ledger {
        uuid id PK "Partitioned PK(created_at,id)"
        timestamptz created_at PK
        uuid workspace_id
        varchar provider_key "OPENAI|ANTHROPIC"
        int input_tokens
        int output_tokens
        bigint estimated_cost_micros_usd
    }
    media_assets {
        uuid id PK "UK(workspace_id,id)"
        uuid workspace_id FK
        varchar purpose "AVATAR|PROJECT_VISUAL|CERT_BADGE|OG_IMAGE|RESUME_IMPORT_DOC"
        varchar verified_mime_type
        bigint size_bytes
        varchar status "PENDING_UPLOAD|VALIDATING|READY_PRIVATE|REJECTED_SECURITY|DELETED"
        text private_s3_key
    }
    billing_plans {
        uuid id PK
        varchar plan_code UK
        varchar plan_scope "B2C_WORKSPACE|B2B_ORGANIZATION"
        boolean is_default_fallback
    }
    plan_entitlements {
        uuid id PK
        uuid plan_id FK
        varchar capability_key "UK(plan_id,capability_key)"
        varchar limit_type "BOOLEAN|INTEGER_CAP|UNLIMITED"
        bigint integer_value
    }
    subscriptions {
        uuid id PK
        varchar billing_scope "WORKSPACE|ORGANIZATION"
        uuid workspace_id FK "nullable"
        uuid organization_id FK "nullable"
        uuid plan_id FK
        varchar payment_provider "RAZORPAY|STRIPE|INTERNAL_DEFAULT"
        varchar status "TRIALING|ACTIVE|PAST_DUE|GRACE_PERIOD|CANCELED"
        int version
    }
    payment_webhook_events {
        uuid id PK
        varchar payment_provider "UK(payment_provider,provider_event_id)"
        varchar provider_event_id
        varchar processing_status "RECEIVED|PROCESSED|IGNORED_STALE|FAILED_DEAD_LETTER"
        jsonb payload_jsonb
    }
    moderation_cases {
        uuid id PK
        uuid target_workspace_id FK
        uuid target_portfolio_id FK
        varchar reason_category
        varchar status "OPEN|UNDER_REVIEW|ACTIONED_SUSPENDED|DISMISSED|RESTORED"
    }
    audit_logs {
        uuid id PK "Partitioned PK(occurred_at,id)"
        timestamptz occurred_at PK
        varchar actor_type
        uuid actor_user_id
        uuid workspace_id
        varchar action_key
        jsonb metadata_jsonb "APPEND-ONLY"
    }
```

---

## 5. Configurable Schema Seams for `Open` Questions (Zero Silent Closures)

In strict compliance with `AGENTS.md` Section 2, **all 40 `Open` questions in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) remain `Open`** (`50` registered items total: `40` `Open`, `6` `Confirmed`, `4` `Superseded by ADR-002`). The schema isolates each Phase-4-adjacent `Open` question behind a non-destructive physical seam so future Engineering Lead decisions require **policy/seed updates rather than table rewrites**:

| Open Question ID | Decision Pending | Physical Schema Seam Preserved in Phase 4 |
|---|---|---|
| `OQ-WS-01` | MVP OAuth / magic-link / SSO factor list | `users` decoupled from `user_credentials` (`0..1`) and `oauth_accounts` (`0..N`) + `verification_tokens`. Enabling or disabling Google, GitHub, LinkedIn, or OIDC requires zero table alterations. |
| `OQ-WS-02` | `1:1` vs `1:N` personal workspaces per B2C user | `workspaces.owner_user_id` is indexed `1:N` without a rigid `UNIQUE(owner_user_id)` wall; single-personal-workspace restriction is enforced cleanly in `WorkspaceFacade` + `EntitlementServicePort` until `OQ-WS-02` is finalized. |
| `OQ-WS-03` | `1:1` vs `1:N` `Workspace -> ProfessionalProfile` | `professional_profiles` enforces `UNIQUE (workspace_id) WHERE is_primary = TRUE` (`1` default primary profile per workspace) while keying child tables by `(workspace_id, profile_id)`, supporting either `1:1` or `1:N` profiles without FK migration. |
| `OQ-WS-04` | Personal workspace `WS_EDITOR` / `WS_REVIEWER` roles | `workspace_memberships.role` and `cms_review_comments` support `WS_OWNER`, `WS_EDITOR`, and `WS_REVIEWER`; invitation creation is gated by policy flag. |
| `OQ-TPL-04` | Minor bugfix auto-upgrade vs strict version pin | `portfolios` and `published_versions` store both `template_id` and `template_version_id` (`semver`), allowing `Publishing` to resolve either exact `semver` or latest compatible patch within a major version per policy. |
| `OQ-PROF-01..04` | Field rules, resume import, override promotion, rich-text AST | Full normalized cross-industry career tables + `profile_import_stagings` (`PENDING_USER_REVIEW`) + non-destructive `*_copy_overrides` + versioned `RichTextDocV1` `JSONB` contract (`DOC-P4-04`). |
| `OQ-RES-01,03,04` | Export formats (`PDF`/`DOCX`), snapshot immutability, AI JD tailoring | `resume_export_artifacts.export_format` accepts `PDF` and `DOCX`; `resume_versions` stores immutable snapshots; `resumes.target_job_description_text` + `AI_TAILOR_RESUME_TO_ROLE` capability key preserved. |
| `OQ-PUB-01..05` | Multi-portfolio caps, slug cooldowns, snapshot pinning, apex custom domains, unlisted links | `1:N` `portfolios` gated via `plan_entitlements`; `slug_reservations` tracks `COOLDOWN_REDIRECT`; `custom_domains.domain_role` models `PRIMARY_WWW` and `APEX_REDIRECT`; `shared_access_links` models server-verified token/passphrase sharing. |
| `OQ-B2B-01..04` | Alumni personal ownership, org admin review, institutional domains | `cohort_placements` attaches to `affiliated_workspace_id` with `detached_at` so offboarding never destroys personal `workspaces` or `professional_profiles`; `templates.org_owner_id` preserves co-branded template seam. |
| `OQ-BILL-01..02` | Commercial B2C/B2B tiers, quotas, and pricing | `billing_plans` and `plan_entitlements` store limits (`BOOLEAN`, `INTEGER_CAP`, `UNLIMITED`) entirely as rows rather than hardcoded column constants (`ADR-011`). |
| `OQ-AI-03..04`, `OQ-OPS-01..03` | AI quotas, suggestion retention TTL, erasure SLAs, moderation | Configurable TTL `expires_at` on `ai_suggestions`, partitioned `ai_usage_ledger` / `audit_logs`, two-phase `workspaces.deletion_requested_at` purge workflow, and `moderation_cases` suspension tracking. |
