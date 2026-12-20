# Delivery Roadmap and Phase Review Gates (Phases 0-14)

**Project:** Portfolio Builder (`ashishnigam1989/portfoliobuilder`)  
**Last Updated:** 2026-12-20

Portfolio Builder follows a structured 15-phase lifecycle (`Phase 0` through `Phase 14`). No contributor or AI coding agent may skip a phase or begin downstream implementation before the upstream Engineering Lead review gate is formally approved in Git.

---

## Phase Summary Matrix

| Phase | Name | Target Directory | Current Status | Review Gate Owner |
|---|---|---|---|---|
| **Phase 0** | Project Initiation | Root, `.cursor/rules/`, `docs/00-project-management/` | **Approved & Merged** | Engineering Lead (Merged 2026-12-19) |
| **Phase 1** | Existing System Analysis | `docs/01-existing-system-analysis/` | **Closed via `ADR-002` (Greenfield)** | Engineering Lead (Approved 2026-12-19) |
| **Phase 2** | Product Discovery & Requirements | `docs/02-product-requirements/` | **Approved & Merged** | Engineering Lead (Merged 2026-12-19) |
| **Phase 3** | System Architecture Design | `docs/03-system-architecture/` | **Approved & Merged** | Engineering Lead (Merged 2026-12-19) |
| **Phase 4** | Database Design | `docs/04-database-design/` | **Approved & Merged** | Engineering Lead (Merged 2026-12-19) |
| **Phase 5** | API & Integration Design | `docs/05-api-design/` | **In Review (Pending Phase 5 Gate Approval)** | Engineering Lead |
| **Phase 6** | UI/UX Design & Wireframes | `docs/06-ui-ux/` | **In Review (Pending Phase 6 Gate Approval)** | Engineering Lead |
| **Phase 7** | Development Planning & Backlog | `docs/07-development-planning/` | **In Review (Pending Phase 7 Gate Approval)** | Engineering Lead |
| **Phase 8** | Engineering Foundation & Setup | `docs/08-development-setup/` | **In Review (Pending Phase 8 Gate Approval)** | Engineering Lead |
| **Phase 9** | Feature Implementation | `docs/09-implementation/` | `Pending Phase Gate` | Engineering Lead |
| **Phase 10** | QA, Security & Isolation Testing | `docs/10-testing/` | `Pending Phase Gate` | Engineering Lead |
| **Phase 11** | User Acceptance Testing (UAT) | `docs/11-uat/` | `Pending Phase Gate` | Engineering Lead |
| **Phase 12** | Production Readiness & Deployment | `docs/12-deployment/` | `Pending Phase Gate` | Engineering Lead |
| **Phase 13** | Post-Launch Stabilization | `docs/13-operations/` | `Pending Phase Gate` | Engineering Lead |
| **Phase 14** | Documentation & Handover | `docs/14-handover/` | `Pending Phase Gate` | Engineering Lead |

---

## Detailed Phase Specifications and Gate Criteria

### Phase 0: Project Initiation
- **Purpose:** Establish repository governance, AI agent guardrails, foundational ADRs, epistemic rules, open questions tracking, and the `docs/00..14` directory hierarchy with zero premature application code.
- **Expected Outputs:**
  - `README.md`, `AGENTS.md`, `.gitignore`
  - `.cursor/rules/00-project-context.mdc` through `04-documentation-rules.mdc`
  - `docs/00-project-management/00-Project-Handoff-Baseline.md`
  - `docs/00-project-management/01-Architecture-Decision-Log.md` (`ADR-001`..`ADR-006`)
  - `docs/00-project-management/02-Delivery-Roadmap-and-Gates.md`
  - `docs/00-project-management/03-Open-Questions-Register.md`
  - `docs/00-project-management/04-Working-Model-and-Definition-of-Done.md`
  - Phase directory placeholders (`docs/02..14/README.md`, `src/.gitkeep`, `tests/.gitkeep`, `infrastructure/.gitkeep`, `scripts/.gitkeep`)
- **Review Gate Criteria:** PR merged to `main` after Engineering Lead sign-off verifying complete alignment with baseline non-negotiables and zero unapproved tech-stack assumptions.

### Phase 1: Existing System Analysis (Closed as Greenfield Baseline)
- **Purpose:** Historically scoped to audit a legacy intern CMS. Superseded on 2026-12-19 by Engineering Lead confirmation (`ADR-002`) to start greenfield in `ashishnigam1989/portfoliobuilder`.
- **Expected Outputs:** `docs/01-existing-system-analysis/01-Greenfield-Baseline-Record.md`.
- **Review Gate Criteria:** Closed alongside Phase 0 approval; no legacy code migration required.

### Phase 2: Product Discovery & Detailed Requirements
- **Purpose:** Define unambiguous MVP vs post-MVP functional scope, user personas, role-permission matrix, workspace cardinality rules, profile field taxonomy, portfolio/template requirements, resume workflows, and AI user journeys.
- **Expected Outputs (`docs/02-product-requirements/`):**
  - [`README.md`](../02-product-requirements/README.md) - Phase 2 deliverable index and gate checklist
  - [`01-Product-Requirements-Document.md`](../02-product-requirements/01-Product-Requirements-Document.md) - Product vision, domain invariants, and module-by-module functional requirements (`FR-*`)
  - [`02-Personas-and-User-Journeys.md`](../02-product-requirements/02-Personas-and-User-Journeys.md) - B2C/B2B personas (`P-*`) and end-to-end user journeys (`UJ-01..10`)
  - [`03-Roles-and-Permissions-Matrix.md`](../02-product-requirements/03-Roles-and-Permissions-Matrix.md) - Server-enforced RBAC and tenant isolation matrix (`ADR-003`)
  - [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md) - Canonical `ProfessionalProfile` field taxonomy, `Portfolio`/`Resume` presentation contracts, 3-mode publishing rules, and `AISuggestion` state machine
  - [`05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md) - Non-functional requirements (`NFR-*`), release scope phasing, `OQ-*` decision mapping, and Requirements Traceability Matrix (`RTM`)
  - Cross-referenced [`03-Open-Questions-Register.md`](03-Open-Questions-Register.md) preserving all unresolved `Open` decisions for Engineering Lead sign-off
- **Review Gate Criteria:** Engineering Lead approves PRD, role matrix, MVP feature set, and Phase-2-targeted `OQ-*` decisions before Phase 3 begins.

### Phase 3: System Architecture Design
- **Purpose:** Select and record the concrete technology stack via ADRs, define the modular monolith runtime topology, specify module boundaries and contracts, and design multi-mode domain routing, template rendering, media storage, background jobs, dual-billing webhooks, and provider-agnostic AI orchestration.
- **Expected Outputs (`docs/03-system-architecture/`):**
  - [`README.md`](../03-system-architecture/README.md) - Phase 3 deliverable index, stack confirmation summary, and gate checklist
  - [`01-Architecture-Decision-Log.md`](01-Architecture-Decision-Log.md) (`ADR-007`..`ADR-011`) - Confirmed stack ADRs (`Next.js` + `Python FastAPI`, `PostgreSQL` + `SQLAlchemy 2.0` + `Alembic` + `Redis` + `ARQ`, `AWS` native + custom-domain TLS, `OpenAI` + `Anthropic`, `Razorpay` + `Stripe`)
  - [`01-System-Context-and-Container-Architecture.md`](../03-system-architecture/01-System-Context-and-Container-Architecture.md) - C4 Context/Container/Component models, OpenAPI boundary, and sequence flows
  - [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md) - All 16 Python FastAPI domain modules, dependency DAG, Unit-of-Work rules, and Phase 8 folder blueprint
  - [`03-Auth-RBAC-and-Workspace-Isolation-Architecture.md`](../03-system-architecture/03-Auth-RBAC-and-Workspace-Isolation-Architecture.md) - Session lifecycle, CSRF, principal propagation, and 4-layer `Workspace` isolation
  - [`04-Publishing-Routing-and-Custom-Domain-TLS.md`](../03-system-architecture/04-Publishing-Routing-and-Custom-Domain-TLS.md) - 3-mode routing, two-tier AWS custom-domain TLS addressing `ACM` quotas, DNS challenge lifecycle, and edge caching
  - [`05-AI-Gateway-and-Dual-Billing-Architecture.md`](../03-system-architecture/05-AI-Gateway-and-Dual-Billing-Architecture.md) - Provider-agnostic AI gateway (`OpenAI` + `Anthropic`), anti-fabrication pipeline, and dual-billing webhooks (`Razorpay` + `Stripe`) + `EntitlementServicePort`
  - [`06-AWS-Cloud-Security-and-Observability.md`](../03-system-architecture/06-AWS-Cloud-Security-and-Observability.md) - AWS Multi-AZ VPC, ECS Fargate, OIDC CI/CD, Secrets Manager/KMS, DR/PITR, and OpenTelemetry observability
- **Review Gate Criteria:** Engineering Lead approves Phase 3 architecture suite and `ADR-007`..`ADR-011` (`OQ-TECH-01..04`, `OQ-AI-01`, `OQ-BILL-03` resolved) before Phase 4 physical schema design begins.

### Phase 4: Database Design
- **Purpose:** Translate approved product and architecture specifications into normalized logical and physical database schemas enforcing workspace isolation, canonical profile separation, template/portfolio/resume versioning, and auditability.
- **Expected Outputs (`docs/04-database-design/`):**
  - [`README.md`](../04-database-design/README.md) - Phase 4 deliverable index, guardrails summary, and gate checklist
  - [`01-Domain-ERD-and-Schema-Architecture.md`](../04-database-design/01-Domain-ERD-and-Schema-Architecture.md) - Physical PostgreSQL/`SQLAlchemy 2.0` conventions, 16-module table ownership matrix (`67` tables), modular Mermaid ERDs, and `OQ-*` schema seams
  - [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](../04-database-design/02-PostgreSQL-Schema-and-Table-Dictionary.md) - Complete column, type, `CHECK`, composite `FOREIGN KEY`, `ON DELETE`, and lifecycle dictionary across all modules
  - [`03-Multi-Tenant-Workspace-Isolation-and-RLS.md`](../04-database-design/03-Multi-Tenant-Workspace-Isolation-and-RLS.md) - `workspace_id` denormalization, composite `(workspace_id, id)` FKs, PostgreSQL `FORCE ROW LEVEL SECURITY` policies, and negative isolation test suite
  - [`04-JSONB-Contracts-and-Schema-Evolution.md`](../04-database-design/04-JSONB-Contracts-and-Schema-Evolution.md) - `Pydantic v2` <-> `JSONB` payload schemas (`schema_version`), byte caps, immutable snapshot formats, and online upcaster evolution rules
  - [`05-Indexing-Query-Plans-and-Redis-Keyspace.md`](../04-database-design/05-Indexing-Query-Plans-and-Redis-Keyspace.md) - Covering/partial/GIN indexes, hot query execution plans, keyset cursor pagination, and Redis 7 / `ARQ` keyspaces and TTLs
  - [`06-Migrations-Partitioning-Retention-and-Compliance.md`](../04-database-design/06-Migrations-Partitioning-Retention-and-Compliance.md) - Zero-downtime `Alembic` expand/contract rules on `ECS Fargate`, monthly range partitioning, seed data catalog, and GDPR/DPDP export & erasure cascades
- **Review Gate Criteria:** Engineering Lead approves physical schema (`DOC-P4-01`..`DOC-P4-06`) before any `Alembic` migration code is scaffolded in Phase 8 or API payloads are locked in Phase 5.

### Phase 5: API & Integration Design
- **Purpose:** Define explicit internal and HTTP/API contracts, authentication/session mechanisms, workspace authorization middleware behavior, validation schemas, error envelopes, rate limits, webhook contracts, and AI/domain state machines.
- **Expected Outputs (`docs/05-api-design/`):**
  - [`README.md`](../05-api-design/README.md) - Phase 5 deliverable index, guardrails summary, and gate checklist
  - [`01-API-Architecture-and-OpenAPI-Standards.md`](../05-api-design/01-API-Architecture-and-OpenAPI-Standards.md) - `FastAPI` `Pydantic v2` (`extra="forbid"`) -> OpenAPI 3.1 -> `Next.js` SDK pipeline, `/api/v1` URI & RLS binding, `__Host-pb_session` + `X-CSRF-Token`, step-up elevation, `If-Match`/`version`, `Idempotency-Key`, keyset pagination, RFC 9457 `error_code` registry, and Redis `RateLimit-*` tiers
  - [`02-Auth-Workspace-and-Organization-APIs.md`](../05-api-design/02-Auth-Workspace-and-Organization-APIs.md) - RBAC permission keys, `Identity` auth/OAuth/session/step-up/deletion flows, `Workspace` CRUD/invitations/review comments/GDPR export, and B2B `Organization` cohorts, readiness reviews, and alumni portability
  - [`03-Profile-Template-Portfolio-and-Resume-APIs.md`](../05-api-design/03-Profile-Template-Portfolio-and-Resume-APIs.md) - `ProfessionalProfile` + all `18` career section/join/staging CRUD, bulk reorder, and reviewed import staging; `Template`/`TemplateVersion` catalog; `Portfolio` authoring, lossless template switch, overrides, preview, and `PublishedVersion` lifecycle; `Resume` curation, `ResumeVersion` history, and async `ARQ` PDF/DOCX exports
  - [`04-Public-Resolver-Custom-Domain-and-Analytics-APIs.md`](../05-api-design/04-Public-Resolver-Custom-Domain-and-Analytics-APIs.md) - Public 3-mode SSR/ISR portfolio resolver, `ETag` & `Next.js` revalidation hooks, `SlugReservation` & `CustomDomain` DNS/ACM lifecycle, Tier 2 `/internal/v1/domains/tls-allow`, and cookieless analytics beacons & rollups
  - [`05-AI-Media-Billing-and-Admin-APIs.md`](../05-api-design/05-AI-Media-Billing-and-Admin-APIs.md) - `AISuggestion` generation & mandatory `approve`/`edit-and-approve`/`reject` review transitions + `AIUsage` quotas, S3 presigned `MediaAsset` upload/quarantine flows, `Razorpay`/`Stripe` checkout & raw-body HMAC webhooks, moderation/support consoles, `AuditLog` queries, and `/health/*` probes
  - [`06-Endpoint-Catalog-and-Traceability-Matrix.md`](../05-api-design/06-Endpoint-Catalog-and-Traceability-Matrix.md) - Master endpoint catalog (`1..16` modules, RBAC keys, `67/67` PostgreSQL tables), `Open` question API seams, and Phase 8-10 API security/isolation test matrix
- **Review Gate Criteria:** Engineering Lead approves API contracts (`DOC-P5-01`..`DOC-P5-06`) before UI wiring in Phase 6 or backend endpoint scaffolding in Phase 8 starts.

### Phase 6: UI/UX Design & Wireframe Specification
- **Purpose:** Define information architecture, navigation, responsive layouts, profile/portfolio/resume authoring UX, side-by-side AI suggestion review UI (`Reject / Edit / Approve`), publishing/domain setup wizard, and initial starter template specifications.
- **Expected Outputs (`docs/06-ui-ux/`):**
  - [`README.md`](../06-ui-ux/README.md) - Phase 6 deliverable index and gate checklist
  - [`01-Nextjs-Information-Architecture-and-Navigation.md`](../06-ui-ux/01-Nextjs-Information-Architecture-and-Navigation.md) - App Router route groups, host split, studio and org navigation (`DOC-P6-01`)
  - [`02-Design-System-Tokens-and-Accessible-Components.md`](../06-ui-ux/02-Design-System-Tokens-and-Accessible-Components.md) - Semantic tokens, `ThemeTokensPayloadV1` binding, WCAG 2.1 AA checklist, open `OQ-UX-*` seams (`DOC-P6-02`)
  - [`03-Onboarding-Import-and-Profile-Editor.md`](../06-ui-ux/03-Onboarding-Import-and-Profile-Editor.md) - Onboarding, staging-first import, 18-section profile editor (`DOC-P6-03`)
  - [`04-AI-Suggestion-Review-UX.md`](../06-ui-ux/04-AI-Suggestion-Review-UX.md) - Human-approval diff for `Reject` / `Edit + Approve` / `Approve` (`DOC-P6-04`)
  - [`05-Portfolio-Studio-Publishing-and-Public-SEO.md`](../06-ui-ux/05-Portfolio-Studio-Publishing-and-Public-SEO.md) - Lossless template switch, 3-mode DNS wizard, public SEO/OG (`DOC-P6-05`)
  - [`06-Resume-Studio-B2B-Cohort-and-Billing-UX.md`](../06-ui-ux/06-Resume-Studio-B2B-Cohort-and-Billing-UX.md) - Resume Studio, B2B cohort console, Razorpay/Stripe checkout (`DOC-P6-06`)
  - [`07-Screen-to-Endpoint-Traceability.md`](../06-ui-ux/07-Screen-to-Endpoint-Traceability.md) - `SCR-*` to `operationId` matrix (`DOC-P6-07`)
- **Review Gate Criteria:** Engineering Lead approves UX flows, component states, template token slots, and screen-to-endpoint traceability before Phase 7 backlog planning.

### Phase 7: Development Planning & Sequenced Backlog
- **Purpose:** Break approved Phase 2-6 designs into small, dependency-ordered vertical slices, epics, stories, and automated verification tasks. This is the last planning gate before Phase 8 scaffolds application code.
- **Expected Outputs (`docs/07-development-planning/`):**
  - [`README.md`](../07-development-planning/README.md) - Phase 7 deliverable index and gate checklist
  - [`01-Implementation-Roadmap-and-Milestones.md`](../07-development-planning/01-Implementation-Roadmap-and-Milestones.md) - Milestones `M0`..`M11` across 16 modules, `Next.js`, and `ARQ` (`DOC-P7-01`)
  - [`02-Monorepo-and-Package-Layout.md`](../07-development-planning/02-Monorepo-and-Package-Layout.md) - FastAPI and Next.js layout plus local PostgreSQL and Redis Compose (`DOC-P7-02`)
  - [`03-Epics-and-User-Stories-Backlog.md`](../07-development-planning/03-Epics-and-User-Stories-Backlog.md) - Stories, acceptance criteria, and Definition of Done hooks (`DOC-P7-03`)
  - [`04-Test-Strategy-and-Verification-Plan.md`](../07-development-planning/04-Test-Strategy-and-Verification-Plan.md) - Per-PR suites versus Phase 10 ownership (`DOC-P7-04`)
  - [`05-Engineering-Workflow-and-Phase-8-Checklist.md`](../07-development-planning/05-Engineering-Workflow-and-Phase-8-Checklist.md) - Branch, CI, expand/contract, and the Phase 8 checklist (`DOC-P7-05`)
  - [`06-Traceability-Matrix.md`](../07-development-planning/06-Traceability-Matrix.md) - Links to Phase 2-6 docs, ADRs, and still-`Open` `OQ-*` items (`DOC-P7-06`)
- **Review Gate Criteria:** Engineering Lead approves the implementation sequence, package layout, and Phase 8 checklist before any scaffolding in `src/`, `tests/`, `infrastructure/`, or `scripts/`. Phase 5 and Phase 6 gates remain prerequisites for Phase 8.

### Phase 8: Engineering Foundation & Development Setup
- **Purpose:** Scaffold the approved technology stack in `src/`, `tests/`, `infrastructure/`, and `scripts/`, establish local development environments, linting/formatting, static analysis, database migration tooling, test runners, and CI pipelines.
- **Expected Outputs (`docs/08-development-setup/` + Repo Tooling):**
  - Working project skeleton enforcing modular monolith boundaries
  - `.env.example`, local container/dev setup guide, build & test scripts
  - Automated CI workflow running lint, typecheck/build, and test suites on every PR
- **Review Gate Criteria:** Clean CI green build on scaffold PR and reproducible local setup verified.

### Phase 9: Iterative Feature Implementation
- **Purpose:** Deliver vertical feature slices in approved backlog order (`Identity & Workspace` -> `Professional Profile` -> `Templates & Portfolio Drafts` -> `Multi-Mode Publishing` -> `Resume Studio` -> `AI Suggestion Workflows` -> `Admin & Audit`).
- **Expected Outputs (`docs/09-implementation/` + `src/` + `tests/`):**
  - Production-grade modular monolith implementation satisfying Definition of Done on every PR
  - Module implementation notes and updated ADRs where implementation insights arise
- **Review Gate Criteria:** All MVP vertical slices merged with unit/integration/authorization/AI/publishing tests passing.

### Phase 10: QA, Security & Isolation Testing
- **Purpose:** Execute comprehensive end-to-end functional QA, cross-workspace penetration/isolation testing, custom-domain security testing, AI prompt-injection and anti-fabrication verification, accessibility audits, and load/performance testing.
- **Expected Outputs (`docs/10-testing/` + `tests/`):**
  - Comprehensive QA Execution Report & Traceability Matrix
  - Tenant-Isolation, Domain-Takeover & AI-Safety Verification Report
  - Performance & Accessibility Benchmark Results
- **Review Gate Criteria:** Zero open critical/high severity functional or security defects.

### Phase 11: User Acceptance Testing (UAT)
- **Purpose:** Validate end-to-end career journeys with the Engineering Lead and representative pilot cohorts (students, freshers, professionals).
- **Expected Outputs (`docs/11-uat/`):**
  - UAT Scenarios, Pilot Feedback Log, Triage Decisions, and Formal UAT Sign-Off Record
- **Review Gate Criteria:** Engineering Lead UAT sign-off for production launch readiness.

### Phase 12: Production Readiness & Deployment
- **Purpose:** Provision production infrastructure, secrets management, database backups, CDN/edge routing, wildcard subdomain TLS, custom-domain certificate automation, monitoring/alerting, and execute production release.
- **Expected Outputs (`docs/12-deployment/` + `infrastructure/`):**
  - Production Deployment Architecture, Release Checklist, Rollback Plan, and Go-Live Verification Report
- **Review Gate Criteria:** Production release checklist verified and signed off by Engineering Lead.

### Phase 13: Post-Launch Stabilization & Operations
- **Purpose:** Monitor live SLOs, error budgets, AI latency/token costs, domain provisioning reliability, and resolve early production issues.
- **Expected Outputs (`docs/13-operations/`):**
  - Operational Runbooks, Incident Response Playbooks, Quota/Cost Tuning Logs, and Backup Restore Drill Records
- **Review Gate Criteria:** Operational stability targets met over initial post-launch window.

### Phase 14: Final Documentation & Team Handover
- **Purpose:** Consolidate as-built architecture, API/DB references, operational guides, and contributor onboarding materials for ongoing product evolution (including B2B expansion and future modules).
- **Expected Outputs (`docs/14-handover/`):**
  - As-Built Architecture & Maintainer Guide, Support Onboarding Playbook, and Post-MVP Roadmap Handover
- **Review Gate Criteria:** Engineering Lead final handover sign-off.
