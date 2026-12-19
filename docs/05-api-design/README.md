# Phase 5: API and Integration Design

**Status:** `In Review (Pending Phase 5 Engineering Lead Gate Approval)`  
**Prerequisites:** Phase 0, Phase 2, Phase 3, and Phase 4 merged on `main`; Phase 1 closed (`ADR-002` Greenfield Baseline); Application, Persistence, Cloud, AI, and Dual-Billing Stack Confirmed (`ADR-007`..`ADR-011`)  
**Last Updated:** 2026-12-19

---

## 1. Purpose

Phase 5 translates the approved Portfolio Builder Product Requirements (`DOC-P2-01`..`DOC-P2-05`), System Architecture (`DOC-P3-01`..`DOC-P3-06`), Database & Redis Design (`DOC-P4-01`..`DOC-P4-06`), and Architecture Decision Records (`ADR-001`..`ADR-011`) into an implementation-grade **API Design & OpenAPI 3.1 Specification Suite** governing all contracts between the **`Next.js` (TypeScript, App Router)** web tier and the **`Python 3.12+ FastAPI` (`Pydantic v2`)** 16-module monolith backend:

- **Strict OpenAPI 3.1 Contract Pipeline (`ADR-007`):** `FastAPI` `Pydantic v2` (`ConfigDict(extra="forbid")`) -> deterministic offline `openapi.json` export -> generated `Next.js` TypeScript SDK (`openapi-typescript` + `openapi-fetch`) with CI drift enforcement and **zero direct PostgreSQL, Redis, AI SDK, or payment secret access in `Next.js`**.
- **Server-Side `Workspace` Tenancy & Security Transport (`ADR-003`):** Explicit `/api/v1/workspaces/{workspace_id}/...` tenant scoping bound to `SqlAlchemyUnitOfWork` (`SET LOCAL app.current_workspace_id`), revocable `__Host-pb_session` `HttpOnly` cookies, `X-CSRF-Token` + `Origin` protection, 30-minute step-up elevation, `If-Match` / `version` optimistic concurrency (`409 Conflict`), `Idempotency-Key` replay safety, `(timestamp, id)` keyset cursor pagination, RFC 9457 `application/problem+json` error catalog, and Redis sliding-window `RateLimit-*` headers.
- **Canonical Career Profile vs Presentation Contracts (`ADR-004`):** Complete CRUD, bulk reorder, and staged reviewed-import (`INV-01`, `INV-02`) contracts across `ProfessionalProfile` and all `18` career section/join/staging tables, decoupled from versioned `Templates`, lossless `Portfolio` template switching (`INV-03`, `INV-04`), presentation copy overrides, immutable `PublishedVersion` snapshots (`INV-05`), and role-targeted `Resumes` + async `ARQ` PDF/DOCX exports.
- **3-Mode Public SSR/ISR Resolution, Custom-Domain TLS & Privacy-Safe Analytics (`ADR-006`, `ADR-009`):** Unified read-only snapshot resolution for `platform.com/username`, `username.platform.com`, and `www.username.com` with `ETag` / `X-Cache-Tags` and internal `Next.js` tag revalidation, cryptographic DNS `TXT`/`CNAME` verification, private VPC Tier 2 SNI allowlist (`/internal/v1/domains/tls-allow`), and cookieless analytics beacons.
- **Grounded AI Review Gate, Presigned S3 Media, Dual Billing Webhooks & Platform Ops (`ADR-005`, `ADR-010`, `ADR-011`):** `AISuggestion` generation (`OpenAI` primary + `Anthropic` fallback) and mandatory `approve` / `edit-and-approve` / `reject` state transitions with dual optimistic concurrency and anti-fabrication guards (`INV-06`, `INV-07`), S3 presigned media upload/quarantine flows, row-driven `PlanEntitlement` inspection + `Razorpay`/`Stripe` checkout & raw-body HMAC webhooks (`/api/v1/webhooks/razorpay`, `/api/v1/webhooks/stripe`), audited moderation/support consoles, append-only `AuditLog` queries, and `/health/live` + `/health/ready` probes.

---

## 2. Phase 5 Deliverable Index

| Document | ID | Scope Summary | Status |
|---|---|---|---|
| [`01-API-Architecture-and-OpenAPI-Standards.md`](01-API-Architecture-and-OpenAPI-Standards.md) | `DOC-P5-01` | `FastAPI` `Pydantic v2` (`extra="forbid"`) -> OpenAPI 3.1 -> `Next.js` SDK pipeline, `/api/v1` URI & RLS context mapping, `__Host-pb_session` cookies, `X-CSRF-Token`, SSR forwarding, 30m step-up elevation, `If-Match`/`version` concurrency, `Idempotency-Key`, keyset cursor pagination, RFC 9457 `error_code` registry, and Redis `RateLimit-*` tiers. | `Proposed` (In Gate Review) |
| [`02-Auth-Workspace-and-Organization-APIs.md`](02-Auth-Workspace-and-Organization-APIs.md) | `DOC-P5-02` | Canonical server-side RBAC permission keys (`DOC-P2-03`), `Identity` auth lifecycle (`register`, `login`, `logout`, `sessions`, password reset, step-up, pluggable OAuth/SSO `OQ-WS-01`), GDPR/DPDP portable export & two-phase erasure, `Workspace` CRUD/invitations/review comments, and B2B `Organization` cohorts, readiness reviews, and alumni career portability (`OQ-B2B-01`). | `Proposed` (In Gate Review) |
| [`03-Profile-Template-Portfolio-and-Resume-APIs.md`](03-Profile-Template-Portfolio-and-Resume-APIs.md) | `DOC-P5-03` | `ProfessionalProfile` root + all `18` career section/join/staging CRUD, atomic bulk reorder, and user-reviewed import staging (`OQ-PROF-02`); `Template` & immutable `TemplateVersion` catalog; `Portfolio` authoring, lossless template switching (`INV-04`), overrides, draft preview, and `PublishedVersion` publish/unpublish/rollback; `Resume` per-bullet curation, `ResumeVersion` history, and async `ARQ` PDF/DOCX exports. | `Proposed` (In Gate Review) |
| [`04-Public-Resolver-Custom-Domain-and-Analytics-APIs.md`](04-Public-Resolver-Custom-Domain-and-Analytics-APIs.md) | `DOC-P5-04` | Public 3-mode SSR/ISR portfolio resolver (`PATH`, `SUBDOMAIN`, `CUSTOM_DOMAIN`), `308` cooldown/apex redirects, `ETag` & `Next.js` internal cache-tag revalidation, restricted shared links (`OQ-PUB-05`), `SlugReservation` claim/check, `CustomDomain` cryptographic DNS verification & ACM lifecycle, Tier 2 `/internal/v1/domains/tls-allow`, and cookieless analytics beacons & rollups. | `Proposed` (In Gate Review) |
| [`05-AI-Media-Billing-and-Admin-APIs.md`](05-AI-Media-Billing-and-Admin-APIs.md) | `DOC-P5-05` | `AISuggestion` generation/SSE progress & mandatory `approve` / `edit-and-approve` / `reject` transitions (`ADR-005`, `ADR-010`) + `AIUsage` quotas; S3 presigned `MediaAsset` upload intents, magic-byte validation & quarantine status; row-driven `BillingPlan`/`PlanEntitlement` APIs, `Razorpay` + `Stripe` checkout, and raw-body HMAC webhooks (`ADR-011`); abuse moderation, `SystemReservedHandle` admin, `SUPPORT_ADMIN` read-only diagnostics, `AuditLog` queries, and `/health/live` + `/health/ready`. | `Proposed` (In Gate Review) |
| [`06-Endpoint-Catalog-and-Traceability-Matrix.md`](06-Endpoint-Catalog-and-Traceability-Matrix.md) | `DOC-P5-06` | Master endpoint catalog mapping every route to owning `FastAPI` module (`1..16`), RBAC permission (`DOC-P2-03`), PRD `FR-*`, and `PostgreSQL` tables (`67/67` verified); `Open` question API seam map; and mandatory Phase 8-10 automated API security/isolation/AI/publishing test suite (`API-CONTRACT-01`..`API-BILL-01`). | `Proposed` (In Gate Review) |

---

## 3. Epistemic & Phase Gate Guardrails Observed

1. **Zero Application Code (`Verified`):** No files were added or modified in `src/`, `tests/`, `infrastructure/`, or `scripts/`. Scaffolding of `FastAPI` routers, `Pydantic` models, and `Next.js` OpenAPI clients remains gated until **Phase 8 (`Engineering Foundation & Setup`)** after Phases 5-7 design gates are approved.
2. **Zero Silent Open-Question Closures (`Verified`):** All `40` unresolved `Open` questions in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) (`50` registered items: `40` `Open`, `6` `Confirmed`, `4` `Superseded by ADR-002`) remain strictly `Open` and are isolated behind configurable runtime/data seams (`DOC-P5-06` Sec. 4).
3. **Zero Commercial Paywall Hardcoding (`Confirmed` via `ADR-011`):** Feature quota checks delegate strictly to `EntitlementServicePort` backed by row-driven `plan_entitlements` while `OQ-BILL-01` and `OQ-BILL-02` remain `Open`.

---

## 4. Phase 5 Gate Exit Checklist (Engineering Lead Sign-Off)

Before advancing to **Phase 6: UI/UX & Wireframe Specification** (`docs/06-ui-ux/`) and prior to Phase 8 API scaffolding:

- [ ] Review and approve Phase 5 API & Integration specifications (`01` through `06`) in this directory.
- [ ] Review configurable API contract seams for `Open` questions (`OQ-WS-01..04`, `OQ-PROF-02..04`, `OQ-RES-01,04`, `OQ-AI-02..04`, `OQ-PUB-01..05`, `OQ-B2B-01..04`, `OQ-BILL-01..02`, `OQ-OPS-02..03`) in [`06-Endpoint-Catalog-and-Traceability-Matrix.md`](06-Endpoint-Catalog-and-Traceability-Matrix.md#4-configurable-api-seams-for-unresolved-open-questions-zero-silent-closures).
- [ ] Merge approved Phase 5 Pull Request to `main`.
