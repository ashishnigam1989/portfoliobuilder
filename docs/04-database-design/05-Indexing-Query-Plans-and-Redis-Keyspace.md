# Phase 4: PostgreSQL Indexing, Hot Query Plans, and Redis Keyspace Design

**Document ID:** `DOC-P4-05`  
**Phase:** Phase 4 - Database Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-006`, `ADR-008`, `ADR-009`; Submitted for Phase 4 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md), [`03-Multi-Tenant-Workspace-Isolation-and-RLS.md`](03-Multi-Tenant-Workspace-Isolation-and-RLS.md), [`04-Publishing-Routing-and-Custom-Domain-TLS.md`](../03-system-architecture/04-Publishing-Routing-and-Custom-Domain-TLS.md), [`05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md)

---

## 1. PostgreSQL 16 Indexing Principles (`NFR-PERF-01..02`)

To sustain `< 300 ms` `p95` public portfolio TTFB (`< 15 ms` on PostgreSQL cache misses) and `< 400 ms` `p95` Studio CRUD latency without over-indexing write paths:

1. **`UUIDv7` Monotonic Append Locality:** Primary key B-tree indexes (`pk_*`) receive strictly time-ordered inserts on the rightmost leaf page, keeping B-tree fillfactor high (`~90%`) and eliminating random I/O churn on `audit_logs`, `ai_usage_ledger`, `analytics_events`, and `published_versions`.
2. **Leading `workspace_id` Rule on Tenant Indexes:** Every tenant query filters on `workspace_id = :ws_id` (both via `WorkspaceScopedRepository` and PostgreSQL `RLS`). Placing `workspace_id` first in composite indexes (`(workspace_id, profile_id, sort_order)`) co-locates each tenant's rows contiguously in RDS shared buffers.
3. **Partial Indexes for Sparse Active States:** Lifecycle tables (`custom_domains`, `slug_reservations`, `ai_suggestions`, `auth_sessions`, `verification_tokens`) index **only active/non-terminal states** where hot lookups occur, shrinking index RAM footprint by `70-95%`.
4. **Covering `INCLUDE (...)` Indexes on Hot Read Paths:** High-RPS lookups (session check, RBAC membership check, slug/domain resolution, Tier 2 TLS SNI check) attach small payload columns via `INCLUDE (...)` to enable **PostgreSQL Index-Only Scans** (`0` heap fetches when visibility map is all-visible).
5. **Restrained `GIN` Indexing:** PostgreSQL does **not** auto-index foreign keys (every FK column used in joins/deletes is indexed explicitly below), and **zero `GIN` indexes** are placed on large immutable `published_versions.snapshot_payload_jsonb` or `resume_versions.snapshot_payload_jsonb` blobs since public serving always looks up snapshots by primary/foreign key, never by interior JSON attribute search.

---

## 2. Complete PostgreSQL Secondary & Partial Index Catalog

*(Primary keys `pk_*` and standard `UNIQUE (workspace_id, id)` parent anchors from `DOC-P4-02` automatically create unique B-tree indexes and are omitted below for brevity.)*

### 2.1 `identity`, `workspace`, & `organization` Indexes

| Index Name | Table | Definition (`Columns`, `INCLUDE`, `WHERE`) | Query / Constraint Served |
|---|---|---|---|
| `uq_users_email_normalized` | `users` | `UNIQUE (email_normalized)` | Login lookup & duplicate registration prevention (`FR-IDN-01`). |
| `ix_auth_sessions_active_token` | `auth_sessions` | `UNIQUE (token_sha256) INCLUDE (user_id, session_epoch_snapshot, csrf_secret_hmac, expires_at, step_up_verified_at) WHERE revoked_at IS NULL` | Index-Only Scan on Redis session-cache miss (`< 1.5 ms`). |
| `ix_auth_sessions_user_active` | `auth_sessions` | `(user_id, created_at DESC) WHERE revoked_at IS NULL` | Active device listing & global sign-out (`FR-IDN-03`). |
| `ix_verification_tokens_active` | `verification_tokens` | `UNIQUE (token_sha256) INCLUDE (user_id, purpose, expires_at) WHERE consumed_at IS NULL` | Single-use token redemption. |
| `ix_workspaces_owner_user_id` | `workspaces` | `(owner_user_id, created_at)` | User workspace switcher & `OQ-WS-02` count check. |
| `ix_workspaces_pending_purge` | `workspaces` | `(deletion_requested_at) WHERE status = 'PENDING_DELETION'` | `ARQ` governed privacy erasure sweep (`OQ-OPS-02`). |
| `ix_ws_memberships_authz_cover` | `workspace_memberships` | `UNIQUE (workspace_id, user_id) INCLUDE (role, status)` | Layer 1 FastAPI `WorkspaceAccessDependency` Index-Only Scan! |
| `ix_ws_memberships_user_list` | `workspace_memberships` | `(user_id, workspace_id) WHERE status = 'ACTIVE'` | "List my workspaces" Studio query. |
| `ix_org_memberships_authz` | `organization_memberships` | `UNIQUE (organization_id, user_id) INCLUDE (org_role, status)` | B2B `ORG_ADMIN` / `ORG_REVIEWER` authorization check. |
| `ix_cohort_placements_cohort_status` | `cohort_placements` | `(organization_id, cohort_id, readiness_status, id) WHERE detached_at IS NULL` | B2B placement readiness dashboard & cursor pagination (`FR-ORG-04`). |
| `ix_cohort_placements_workspace` | `cohort_placements` | `(affiliated_workspace_id) WHERE detached_at IS NULL` | Verifies active `ORG_REVIEWER` preview access (`UJ-09`). |

### 2.2 `profile` & `media` Indexes

| Index Name | Table | Definition (`Columns`, `INCLUDE`, `WHERE`) | Query / Constraint Served |
|---|---|---|---|
| `uq_profiles_one_primary_per_ws` | `professional_profiles` | `UNIQUE (workspace_id) WHERE is_primary = TRUE` | Enforces 1 primary profile per workspace while keeping `1:N` open (`OQ-WS-03`). |
| `ix_profile_children_ordered` *(template across all 11 ordered section tables)* | `profile_experiences`, `profile_educations`, `profile_skills`, `profile_projects`, `profile_certifications`, `profile_publications`, `profile_achievements`, `profile_services`, `profile_testimonials`, `profile_custom_sections`, `profile_social_links` | `(workspace_id, profile_id, sort_order ASC, id ASC)` | Zero-filesort ordered retrieval of full `ProfessionalProfile` (`< 10 ms`). |
| `ix_exp_highlights_ordered` | `profile_experience_highlights` | `(workspace_id, experience_id, sort_order ASC, id ASC)` | Ordered bullet hydration for `Experience` & `Resume`. |
| `ix_proj_highlights_ordered` | `profile_project_highlights` | `(workspace_id, project_id, sort_order ASC, id ASC)` | Ordered bullet hydration for `Project`. |
| `ix_custom_items_ordered` | `profile_custom_section_items` | `(workspace_id, custom_section_id, sort_order ASC, id ASC)` | Ordered custom section items. |
| `ix_import_stagings_active` | `profile_import_stagings` | `(workspace_id, profile_id, created_at DESC) WHERE status = 'PENDING_USER_REVIEW'` | Active staged resume import lookup (`OQ-PROF-02`). |
| `ix_media_assets_ws_status` | `media_assets` | `(workspace_id, created_at DESC, id DESC) WHERE status = 'READY_PRIVATE'` | Studio Media Library cursor pagination & quota sum. |
| `ix_published_media_pins_ver` | `published_media_pins` | `(workspace_id, published_version_id)` | Snapshot media lifecycle & unpublish cleanup (`FR-MED-02`). |

### 2.3 `templates`, `portfolio`, `publishing`, & `resume` Indexes

| Index Name | Table | Definition (`Columns`, `INCLUDE`, `WHERE`) | Query / Constraint Served |
|---|---|---|---|
| `ix_templates_catalog` | `templates` | `(template_kind, status, persona_category) WHERE status = 'ACTIVE'` | Public & Studio template catalog filtering (`FR-TPL-01`). |
| `ix_portfolios_ws_list` | `portfolios` | `(workspace_id, updated_at DESC, id DESC)` | Studio portfolio list & entitlement count (`OQ-PUB-01`). |
| `ix_portfolio_sections_order` | `portfolio_section_configs` | `(workspace_id, portfolio_id, sort_order ASC)` | Ordered section configuration read. |
| `ix_portfolio_items_order` | `portfolio_item_selections` | `(workspace_id, portfolio_id, section_config_id, sort_order ASC)` | Curated item projection assembly. |
| `ix_published_versions_history` | `published_versions` | `(workspace_id, portfolio_id, version_number DESC)` | Snapshot version history & instant rollback (`FR-PUB-01`). |
| `uq_slug_reservations_active` | `slug_reservations` | `UNIQUE (slug_normalized) INCLUDE (workspace_id, portfolio_id, status, enable_path_mode, enable_subdomain_mode, redirect_to_slug) WHERE status IN ('ACTIVE', 'COOLDOWN_REDIRECT')` | **Hot Path 1 (Mode A & Mode B):** Single Index-Only Scan resolving `/slug` & `slug.platform.com`! |
| `uq_custom_domains_active_host` | `custom_domains` | `UNIQUE (hostname_normalized) INCLUDE (workspace_id, portfolio_id, status, domain_role, tls_tier) WHERE status NOT IN ('REVOKED', 'EXPIRED')` | **Hot Path 2 (Mode C & Tier 2 TLS SNI):** Single Index-Only Scan + anti-hijack uniqueness! |
| `ix_custom_domains_poll_queue` | `custom_domains` | `(next_check_at ASC) WHERE status IN ('PENDING_DNS', 'VERIFYING', 'PROVISIONING_TLS', 'DEGRADED')` | `ARQ` DNS/ACM verification scheduler (`DOC-P3-04` Sec. 4). |
| `ix_resumes_ws_list` | `resumes` | `(workspace_id, updated_at DESC, id DESC)` | Resume Studio dashboard list (`FR-RES-01`). |
| `ix_resume_versions_history` | `resume_versions` | `(workspace_id, resume_id, version_number DESC)` | Version history list (`FR-RES-03`). |

### 2.4 `ai`, `billing`, `analytics`, `admin`, & `audit` Indexes

| Index Name | Table | Definition (`Columns`, `INCLUDE`, `WHERE`) | Query / Constraint Served |
|---|---|---|---|
| `uq_ai_suggestions_one_pending` | `ai_suggestions` | `UNIQUE (workspace_id, target_domain, target_parent_id, target_entity_id, target_field_key) WHERE status = 'PENDING_REVIEW'` | Enforces max `1` pending suggestion per field; speeds up `SUPERSEDED` transition (`INV-06`). |
| `ix_ai_suggestions_expiry` | `ai_suggestions` | `(expires_at ASC) WHERE status = 'PENDING_REVIEW'` | `ARQ` TTL cleanup (`OQ-AI-04`). |
| `ix_ai_usage_ws_monthly_cover` | `ai_usage_ledger` *(per partition)* | `(workspace_id, created_at DESC, id DESC) INCLUDE (input_tokens, output_tokens, estimated_cost_micros_usd)` | Monthly token/cost quota check & cursor history (`FR-AI-05`). |
| `ix_subscriptions_ws_active` | `subscriptions` | `(workspace_id, status) INCLUDE (plan_id, current_period_end, grace_period_ends_at) WHERE workspace_id IS NOT NULL` | Fast `EntitlementServicePort` workspace plan lookup. |
| `ix_subscriptions_org_active` | `subscriptions` | `(organization_id, status) INCLUDE (plan_id, seat_quantity, current_period_end) WHERE organization_id IS NOT NULL` | Fast B2B org entitlement lookup. |
| `ix_webhook_events_pending` | `payment_webhook_events` | `(received_at ASC) WHERE processing_status IN ('RECEIVED', 'FAILED_DEAD_LETTER')` | Webhook retry & dead-letter reconciliation (`ADR-011`). |
| `ix_analytics_events_rollup` | `analytics_events` *(per partition)* | `(occurred_at, workspace_id, portfolio_id)` | Incremental `ARQ` rollup into `portfolio_analytics_daily`. |
| `ix_moderation_cases_queue` | `moderation_cases` | `(status, created_at DESC, id DESC)` | `PLATFORM_ADMIN` abuse triage queue (`FR-ADM-02`). |
| `ix_audit_logs_ws_cursor` | `audit_logs` *(per partition)* | `(workspace_id, occurred_at DESC, id DESC) WHERE workspace_id IS NOT NULL` | Tenant security activity log cursor pagination (`FR-AUD-01`). |
| `ix_audit_logs_actor_cursor` | `audit_logs` *(per partition)* | `(actor_user_id, occurred_at DESC, id DESC) WHERE actor_user_id IS NOT NULL` | Admin/Support audit review by staff actor (`FR-ADM-03`). |
| `ix_audit_logs_metadata_gin` | `audit_logs` *(per partition)* | `USING GIN (metadata_jsonb jsonb_path_ops)` | Compact `GIN` containment search (`@>`) for incident forensics (`ticket_id`, `ip`). |

---

## 3. Hot Query SQL & Expected PostgreSQL Execution Plans

### 3.1 Hot Query 1: Mode A (`/slug`) & Mode B (`slug.platform.com`) Public Snapshot Resolution

Executed **only** on CloudFront + Next.js ISR + Redis cache miss (`SET LOCAL app.rls_mode = 'PUBLIC_RESOLVER'`):

```sql
SELECT
    sr.status AS slug_status,
    sr.redirect_to_slug,
    p.id AS portfolio_id,
    p.canonical_url_mode,
    pv.id AS published_version_id,
    pv.renderer_key,
    pv.semver_string,
    pv.snapshot_schema_version,
    pv.content_checksum_sha256,
    pv.snapshot_payload_jsonb
FROM slug_reservations sr
LEFT JOIN portfolios p
    ON p.workspace_id = sr.workspace_id
   AND p.id = sr.portfolio_id
   AND p.visibility_mode = 'PUBLISHED_PUBLIC'
   AND p.suspended_at IS NULL
LEFT JOIN published_versions pv
    ON pv.workspace_id = p.workspace_id
   AND pv.id = p.active_published_version_id
WHERE sr.slug_normalized = :slug
  AND sr.status IN ('ACTIVE', 'COOLDOWN_REDIRECT')
  AND (
      (:mode = 'PATH' AND sr.enable_path_mode = TRUE)
      OR (:mode = 'SUBDOMAIN' AND sr.enable_subdomain_mode = TRUE)
  );
```

- **Expected PostgreSQL Plan (`< 4 ms` cold, `< 0.8 ms` warm):**
  1. `Index Only Scan` on `uq_slug_reservations_active` (`1` row).
  2. `Index Scan` on `uq_portfolios_workspace_id_id` (`1` row).
  3. `Index Scan` on `uq_published_versions_workspace_id_id` + single TOAST read of `snapshot_payload_jsonb` (`1` row).

### 3.2 Hot Query 2: Mode C Custom Domain Resolution & Tier 2 TLS Allow Check

```sql
-- FastAPI internal /internal/v1/domains/tls-allow?domain=www.vikramstudio.com
SELECT 1
FROM custom_domains
WHERE hostname_normalized = :hostname
  AND status IN ('ACTIVE', 'DEGRADED')
  AND tls_tier = 'TIER2_NLB_ACME';
```

- **Expected PostgreSQL Plan (`< 0.5 ms`):** Single `Index Only Scan` on `uq_custom_domains_active_host` (`Heap Fetches: 0`).

### 3.3 Hot Query 3: Deterministic Keyset Cursor Pagination Standard

`OFFSET N` scans and discards `N` rows, degrading linearly on `audit_logs` and `ai_usage_ledger`. Every paginated collection in Portfolio Builder uses **opaque base64url-encoded `(sort_ts, id)` tuple cursors**:

```sql
SELECT occurred_at, id, actor_type, actor_role, action_key, target_entity_type, target_entity_id, metadata_jsonb
FROM audit_logs
WHERE workspace_id = :ws_id
  AND (occurred_at, id) < (:cursor_occurred_at, :cursor_id)
ORDER BY occurred_at DESC, id DESC
LIMIT 51; -- Fetch page_size + 1 to compute has_next_page without COUNT(*)
```

- **Expected PostgreSQL Plan (`O(page_size)` constant time at any depth):** Backward `Index Scan` on `ix_audit_logs_ws_cursor` with partition pruning when `occurred_at` window bounds are supplied.

---

## 4. Redis 7 (`Amazon ElastiCache`) Keyspace, TTL, and `ARQ` Design (`ADR-008`)

### 4.1 ElastiCache Topology & Memory Safety Rules

1. **Logical Isolation Protecting `ARQ` Queues:** On `Amazon ElastiCache for Redis 7` (TLS + AUTH enabled), cache eviction must **never** drop enqueued `ARQ` jobs (`process_billing_webhook`, `render_resume_export_pdf`, `invalidate_edge_caches`).
   - **Database Index Separation (Single Cluster):** `DB 0` = Ephemeral Caches & Rate Limits; `DB 1` = `ARQ` Queue, Cron Locks, & Distributed Coordination (or dedicated ElastiCache Serverless / Replication Group in high-scale production with `maxmemory-policy = noeviction` on the queue endpoint and `volatile-lru` on the cache endpoint).
2. **Environment & Version Prefixing:** All application cache keys carry prefix `pb:{env}:v1:` so schema bumps can cut over cleanly without flushing `ARQ` queues.

### 4.2 Complete Redis Keyspace Catalog

| Key Pattern (`pb:{env}:v1:` omitted) | Redis Type | Value Format | TTL | Invalidation / Lifecycle Trigger |
|---|---|---|---|---|
| `sess:{token_sha256}` | `HASH` | `user_id`, `epoch`, `csrf_hmac`, `platform_role`, `step_up_ts`, `exp_ts` | `10 min` (sliding refresh from PG) | Immediate `DEL` on logout/revoke (`FR-IDN-03`). |
| `user_epoch:{user_id}` | `STRING` | Integer `users.session_epoch` | `24 h` | `INCR` / set on password reset or account suspension -> instantly invalidates all cached `sess:*` for that user! |
| `authz:ws:{ws_id}:u:{user_id}` | `STRING` | `'WS_OWNER' \| 'WS_EDITOR' \| 'WS_REVIEWER' \| 'DENY'` | `60 s` (`15 s` for `'DENY'`) | `DEL` on `workspace_memberships` role update/revocation or workspace suspension. |
| `ent:ws:{ws_id}` | `STRING` (JSON) | Serialized `ResolvedEntitlementsDTO` (`plan_code`, capability map) | `5 min` | `DEL` on `process_billing_webhook` or `workspace_entitlement_overrides` write (`DOC-P3-05`). |
| `pub:slug:{slug_normalized}` | `STRING` (Compressed JSON) | `PublishedSnapshotEnvelope` (or `'__404__'` negative cache sentinel) | `15 min` (`30 s` for `'__404__'`) | Immediate `DEL` via reverse set `pub:idx:{portfolio_id}` on `Publish`, `Republish`, `Rollback`, `Unpublish`, `Delete`, `Suspend`. |
| `pub:host:{hostname_normalized}` | `STRING` (Compressed JSON) | `PublishedSnapshotEnvelope` (or `'__404__'`) | `15 min` (`30 s` for `'__404__'`) | Immediate `DEL` via reverse set `pub:idx:{portfolio_id}` or domain change. |
| `pub:idx:{portfolio_id}` | `SET` | Members: `pub:slug:aarav`, `pub:host:www.aarav.dev`, ... | `20 min` | `SMEMBERS` -> atomic `UNLINK` of all bound cache keys + `DEL pub:idx:{portfolio_id}` (`< 5 ms`). |
| `rl:auth:ip:{ip_hmac}` | `ZSET` | Sliding-window request timestamps (Lua atomic script) | `15 min` | Auto-expires (`e.g., 10 attempts / 15m`). |
| `rl:ai:ws:{ws_id}` | `ZSET` | Sliding-window AI generation timestamps | `60 s` | Burst protection (`e.g., 10 req / min`) ahead of monthly DB ledger check. |
| `rl:domain_verify:ws:{ws_id}` | `ZSET` | Manual DNS "Verify Now" click timestamps | `5 min` | Prevents DNS resolver amplification (`e.g., 5 checks / 5m`). |
| `oauth:state:{state_nonce}` | `HASH` | `pkce_verifier`, `provider`, `redirect_path` | `10 min` | Atomic `GETDEL` single-use consumption on OAuth callback (`OQ-WS-01`). |
| `ai:cb:{provider}:window` | `HASH` | Rolling `total_calls`, `error_calls` per `60s` bucket | `120 s` | Drives `OpenAI -> Anthropic` failover (`DOC-P3-05` Sec. 1.3). |
| `ai:cb:{provider}:open` | `STRING` | `'1'` when circuit is open | `60 s` | Half-open probe after TTL expires. |
| `lock:publish:{portfolio_id}` | `STRING` | Lock owner UUID (`SET NX PX 15000`) | `15 s` | Serializes concurrent `Publish`/`Unpublish` clicks on the same portfolio. |
| `lock:acme:{hostname_normalized}` | `STRING` | Fargate task ID (`SET NX PX 60000`) | `60 s` | Tier 2 On-Demand ACME certificate issuance lock (`DOC-P3-04` Sec. 3.2). |

### 4.3 `ARQ` Queue Namespaces & Deterministic `_job_id` Deduplication (`DB 1`)

| `ARQ` Queue Name | Priority / Worker Pool | Assigned Background Tasks & Deterministic `_job_id` Pattern | Retry & Backoff Policy |
|---|---|---|---|
| `arq:queue:critical` | High-priority coroutine pool (fast `< 5s` tasks) | `invalidate_edge_caches` (`inv:{portfolio_id}:{epoch_s}`), `process_billing_webhook` (`wh:{provider}:{provider_event_id}`) | `max_tries = 6`, exponential `2s -> 4s -> 8s -> 30s -> 120s`; dead-letter marks `FAILED_DEAD_LETTER` in PostgreSQL + CloudWatch P1 alarm. |
| `arq:queue:default` | Standard async pool | `validate_and_finalize_media` (`med:{media_id}`), `verify_custom_domain_dns` (`dns:{domain_id}:{attempt_bucket}`), `poll_acm_certificate_status` (`acm:{domain_id}`) | `max_tries = 4`, jittered exponential backoff. |
| `arq:queue:heavy_doc` | CPU/Memory-bounded pool (`max_jobs = 4` per Fargate task) | `render_resume_export_pdf` (`exp:{resume_version_id}:{format}`), `parse_staged_resume_import` (`imp:{staging_id}`), `generate_workspace_export` (`wsexp:{job_id}`) | `max_tries = 3`, `job_timeout = 45s` (`WeasyPrint` / PDF sandbox). |
| `arq:cron:*` | Singleton Redis-locked cron tasks | `cron_poll_pending_domains` (every `5m`), `cron_publish_acm_quota_metrics` (hourly), `cron_rollup_analytics` (every `15m`), `cron_maintain_partitions` (daily), `cron_execute_erasure_purges` (hourly) | `unique = True` enforced natively by `ARQ` Redis cron lock across Multi-AZ worker tasks. |
