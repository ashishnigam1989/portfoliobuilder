# Phase 4: Database Design

**Status:** `In Review (Pending Phase 4 Engineering Lead Gate Approval)`  
**Prerequisites:** Phase 0, Phase 2, and Phase 3 merged on `main`; Phase 1 closed (`ADR-002` Greenfield Baseline); Persistence & Cloud Stack Confirmed (`ADR-007`..`ADR-011`)  
**Last Updated:** 2026-12-19

---

## 1. Purpose

Phase 4 translates the approved Portfolio Builder Product Requirements (`DOC-P2-01`..`DOC-P2-05`), System Architecture (`DOC-P3-01`..`DOC-P3-06`), and Architecture Decision Records (`ADR-001`..`ADR-011`) into an implementation-grade **Database & Cache Design Specification Suite** for **`PostgreSQL 16+` (`Amazon RDS`)**, **`SQLAlchemy 2.0` async (`asyncpg`)**, **`Alembic`**, and **`Redis 7+` (`Amazon ElastiCache` / `ARQ`)**:

- **16-Module Relational Ownership (`ADR-001`, `ADR-008`):** `67` normalized PostgreSQL tables mapped with strict single-module write authority across `Identity`, `Workspace`, `Organization`, `Profile`, `CMS`, `Templates`, `Portfolio`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, and `Audit` (`Authorization` remains stateless).
- **4-Layer Multi-Tenant `Workspace` Isolation (`ADR-003`):** Mandatory `workspace_id` denormalization on every tenant table, composite `(workspace_id, <parent_id>)` foreign keys physically blocking cross-workspace references, and PostgreSQL `FORCE ROW LEVEL SECURITY` (`SET LOCAL app.current_workspace_id`) defense-in-depth policies.
- **Canonical Data vs Presentation Separation (`ADR-004`):** Normalized `ProfessionalProfile` and `18` cross-industry career child/staging tables cleanly separated from lossless `Portfolio` and `Resume` presentation selections, copy overrides (`INV-03`, `INV-04`), and immutable `PublishedVersion` / `ResumeVersion` snapshots (`INV-05`).
- **AI Safety, 3-Mode Domains & Data-Driven Billing (`ADR-005`, `ADR-006`, `ADR-009`..`ADR-011`):** Persisted `AISuggestion` human-approval state machine (`PENDING_REVIEW -> APPROVED / EDITED_AND_APPROVED / REJECTED`), partitioned `AIUsage` ledger, cryptographic DNS/ACM `CustomDomain` tracking, S3 `MediaAsset` + `PublishedMediaPin` isolation, and row-driven `PlanEntitlement` limits keeping `OQ-BILL-01..02` commercial policies configurable without DDL changes.
- **Performance, Redis/`ARQ` Keyspaces & Operational Lifecycle:** `UUIDv7` monotonic primary keys, partial covering `INCLUDE` indexes for `< 15 ms` DB resolution on cache misses, Redis 7 keyspaces/TTLs, zero-downtime `Alembic` expand/contract rules on `ECS Fargate`, monthly range partitioning (`audit_logs`, `ai_usage_ledger`, `analytics_events`), and GDPR / India DPDP two-phase erasure cascades.

---

## 2. Phase 4 Deliverable Index

| Document | ID | Scope Summary | Status |
|---|---|---|---|
| [`01-Domain-ERD-and-Schema-Architecture.md`](01-Domain-ERD-and-Schema-Architecture.md) | `DOC-P4-01` | Physical PostgreSQL & `SQLAlchemy 2.0` standards (`UUIDv7`, `TIMESTAMPTZ`, `CHECK` enums, optimistic concurrency `version`, 5 lifecycle archetypes), 16-module ownership matrix across all `67` tables, modular Mermaid ERDs, and `OQ-*` configurable schema seams. | `Proposed` (In Gate Review) |
| [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md) | `DOC-P4-02` | Complete table-by-table column dictionary (`types`, `NULL`/`DEFAULT`, `PK`/`UNIQUE`, `CHECK` constraints, composite `FOREIGN KEY` + `ON DELETE` rules) across Identity, Workspace/B2B Org, Profile, Templates, Portfolio/Publishing, Resume, AI, Media, Billing, Analytics, Admin, and Audit. | `Proposed` (In Gate Review) |
| [`03-Multi-Tenant-Workspace-Isolation-and-RLS.md`](03-Multi-Tenant-Workspace-Isolation-and-RLS.md) | `DOC-P4-03` | `workspace_id` denormalization classification, composite `(workspace_id, id)` FK DDL (`ON DELETE SET NULL (<col>)`), least-privilege DB roles (`pb_migrator`, `pb_app_rw`, `pb_support_ro`), `FORCE ROW LEVEL SECURITY` policies, `asyncpg` pool-safe `SET LOCAL` protocol, and Phase 8-10 negative isolation tests (`DB-ISO-01..07`). | `Proposed` (In Gate Review) |
| [`04-JSONB-Contracts-and-Schema-Evolution.md`](04-JSONB-Contracts-and-Schema-Evolution.md) | `DOC-P4-04` | Relational vs `JSONB` boundaries, byte-size `CHECK` caps, `Pydantic v2` <-> `JSONB` schemas (`RichTextDocV1`, theme tokens, copy overrides, `PublishedPortfolioSnapshotV1`, `ResumeSnapshotV1`, `AISuggestion` anti-fabrication payloads), and lazy read-upcaster evolution rules. | `Proposed` (In Gate Review) |
| [`05-Indexing-Query-Plans-and-Redis-Keyspace.md`](05-Indexing-Query-Plans-and-Redis-Keyspace.md) | `DOC-P4-05` | Complete secondary, partial, covering `INCLUDE`, and `GIN` index catalog; SQL + expected `EXPLAIN` plans for 3-mode portfolio resolution, Tier 2 TLS allow checks, RBAC, and `(timestamp, id)` keyset cursor pagination; complete Redis 7 cache, rate-limit, circuit-breaker, lock, and `ARQ` queue keyspace design. | `Proposed` (In Gate Review) |
| [`06-Migrations-Partitioning-Retention-and-Compliance.md`](06-Migrations-Partitioning-Retention-and-Compliance.md) | `DOC-P4-06` | Zero-downtime `Alembic` expand/backfill/contract rules on `ECS Fargate` (`lock_timeout`, `CONCURRENTLY`, `NOT VALID`), monthly range partitioning & `S3 Glacier` archival, configurable retention schedules, seed data catalog, and GDPR/DPDP portability export & two-phase erasure workflows. | `Proposed` (In Gate Review) |

---

## 3. Epistemic & Phase Gate Guardrails Observed

1. **Zero Application Code or Premature Migrations (`Verified`):** No files were added or modified in `src/`, `tests/`, `infrastructure/`, or `scripts/`. Physical `SQLAlchemy` models and `Alembic` migration scripts remain strictly gated until Phase 8 (`Engineering Foundation & Setup`) after Phases 4-7 approvals.
2. **Zero Silent Open-Question Closures (`Verified`):** All `40` unresolved `Open` questions in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) (`50` total items: `40` `Open`, `6` `Confirmed`, `4` `Superseded`) remain strictly `Open` and are isolated behind non-destructive schema seams (`DOC-P4-01` Sec. 5).
3. **Zero Commercial Paywall Hardcoding (`Confirmed` via `ADR-011`):** `billing_plans` and `plan_entitlements` model limits (`BOOLEAN`, `INTEGER_CAP`, `UNLIMITED`) purely as configurable rows so resolving `OQ-BILL-01` and `OQ-BILL-02` requires zero schema migrations.

---

## 4. Phase 4 Gate Exit Checklist (Engineering Lead Sign-Off)

Before advancing to **Phase 5: API & Integration Design** (`docs/05-api-design/`) and prior to any Phase 8 `Alembic` migration scaffolding:

- [ ] Review and approve Phase 4 database specifications (`01` through `06`) in this directory.
- [ ] Review configurable schema seams for Phase-4-linked `Open` questions (`OQ-WS-02..03`, `OQ-TPL-04`, `OQ-PROF-01..04`, `OQ-RES-01,03`, `OQ-PUB-02..03`, `OQ-AI-04`, `OQ-B2B-01`, `OQ-BILL-01..02`, `OQ-OPS-02`) in [`01-Domain-ERD-and-Schema-Architecture.md`](01-Domain-ERD-and-Schema-Architecture.md#5-configurable-schema-seams-for-open-questions-zero-silent-closures).
- [ ] Merge approved Phase 4 Pull Request to `main`.
