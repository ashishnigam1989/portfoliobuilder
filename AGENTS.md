# AGENTS.md - Portfolio Builder Governance and AI Agent Instructions

**Repository:** `ashishnigam1989/portfoliobuilder`  
**Baseline Status:** Phase 9 `M7` admin, audit read, and moderation in review | Greenfield Baseline Confirmed (`ADR-002`) | Tech Stack Confirmed (`ADR-007`..`ADR-011`)  
**Last Updated:** 2026-12-21

This file defines mandatory operating instructions for Cursor, AI coding agents, and human contributors working in `ashishnigam1989/portfoliobuilder`. Every task in this repository must comply with these rules.

---

## 1. Mandatory Reading Order Before Any Task

Before proposing designs, authoring documentation, or writing code, read the following files in order:

1. `AGENTS.md` (this file)
2. `docs/00-project-management/00-Project-Handoff-Baseline.md`
3. `docs/00-project-management/01-Architecture-Decision-Log.md`
4. `docs/00-project-management/03-Open-Questions-Register.md`
5. `docs/00-project-management/02-Delivery-Roadmap-and-Gates.md`
6. `docs/00-project-management/04-Working-Model-and-Definition-of-Done.md`
7. Relevant phase documentation in `docs/01-existing-system-analysis/` through `docs/14-handover/`

---

## 2. Epistemic Discipline and Decision Classification

All technical, product, architectural, and operational statements in this repository must distinguish clearly among six epistemic states:

| Classification | Definition | Agent Action Rule |
|---|---|---|
| `Confirmed` | Explicitly agreed and approved by the Engineering Lead and recorded in Git/ADRs. | Treat as authoritative baseline constraint. |
| `Proposed` | Recommended direction in baseline/design docs awaiting formal phase approval. | Do not implement in code until approved at the relevant phase gate. |
| `Verified` | Directly inspected and proven from repository files, tests, schemas, or runtime configuration. | Cite concrete file paths, schemas, or test outputs when referencing. |
| `Inferred` | Logically derived from confirmed decisions or verified artifacts, but not explicitly stated. | Label explicitly as `Inferred` and validate before making irreversible commitments. |
| `Open` | Unresolved product, architecture, security, billing, or infrastructure question tracked in `03-Open-Questions-Register.md`. | **STOP and request Engineering Lead decision** before implementing or assuming an answer. |
| `Future` | Post-MVP or roadmap capability intentionally deferred beyond initial delivery scope. | Preserve extension seams where cost-free, but do not build prematurely. |

### Zero Silent Assumptions Rule
Never silently decide, hardcode, or assume an answer to any item marked `Open` in `docs/00-project-management/03-Open-Questions-Register.md`. While the core technology stack, cloud topology, AI providers, and dual payment gateways are now `Confirmed` (`ADR-007`..`ADR-011`), remaining `Open` items include OAuth/SSO provider scope, workspace/profile cardinality, commercial billing plan tiers and quotas, transactional email vendor, resume export format set, and B2B organization ownership nuances. When a task depends on an `Open` item, surface the dependency clearly and pause for Engineering Lead sign-off.

---

## 3. Non-Negotiable Baseline Rules (18 Core Guardrails)

These 18 baseline rules govern all product, architecture, data, security, and AI decisions across the lifecycle of Portfolio Builder (reflecting the confirmed greenfield baseline in `ADR-002`):

1. **Platform Positioning:** Build an AI-powered career development and professional identity platform, not merely a static portfolio website builder.
2. **Inclusive Target Audience:** Support a broad audience including students, freshers, working professionals, software developers, designers, freelancers, consultants, business owners, and other professionals across domains.
3. **Dual Business Model:** Support both B2C (self-serve individual accounts) and B2B (colleges, universities, training institutions, and company workspaces) models without hardcoding B2C-only assumptions.
4. **Confirmed Greenfield Baseline (`ADR-002`):** Develop cleanly from the greenfield baseline in `ashishnigam1989/portfoliobuilder` (the legacy intern CMS was explicitly skipped by Engineering Lead decision on 2026-12-19).
5. **Evidence-Based Changes:** Inspect existing repository contracts, approved ADRs, and phase documentation before proposing or modifying any component; never make speculative rewrites without documented evidence.
6. **Three Publishing URL Modes (`ADR-006`):** Support path-based URLs (`platform.com/username`), platform subdomains (`username.platform.com`), and custom domains (`www.username.com`).
7. **Day-One AI Capability (`ADR-005`):** Treat AI assistance as a first-class capability from day one behind a provider-agnostic service abstraction.
8. **Mandatory User Approval for AI Output (`ADR-005`):** Present every AI-generated or AI-improved output strictly as a suggestion (`Reject`, `Edit`, or `Approve`). Never silently overwrite user content or auto-publish unapproved AI output.
9. **Zero Fabricated Professional Claims (`ADR-005`):** AI prompts, pipelines, and validators must never invent or fabricate qualifications, work experience, employers, job titles, degrees, certifications, projects, metrics, or achievements.
10. **Modular Monolith Starting Architecture (`ADR-001`):** Build and deploy initially as a modular monolith with strict internal module boundaries rather than premature microservices.
11. **Workspace Ownership Boundary (`ADR-003`):** Model `Workspace` as the foundational ownership, scoping, and authorization boundary for profiles, portfolios, resumes, media, domains, and settings.
12. **Server-Side Tenant Isolation (`ADR-003`):** Enforce authentication, workspace membership, role permissions, and cross-workspace data isolation strictly on the server for every API, query, background job, and AI call.
13. **Distinct Core Domain Concepts (`ADR-004`):** Keep `Professional Profile`, `Portfolio`, and `Resume` as separate domain models and bounded responsibilities.
14. **Single Source of Truth (`ADR-004`):** Treat `Professional Profile` as the canonical structured record of a user's career and identity data.
15. **Derived Presentations (`ADR-004`):** Treat `Portfolio` and `Resume` as independent, configurable, versioned presentations of `Professional Profile` data rather than master records or static exports of each other.
16. **Gated Technical Finalization:** Finalize technology stack, database schema, API contracts, and cloud infrastructure only through approved design phases (Phases 2-5) backed by Engineering Lead sign-off.
17. **Phased Delivery Discipline:** Execute strictly in order through Phases 0-14 and stop at every designated Engineering Lead review gate.
18. **Git as Shared Source of Truth:** Treat approved documentation in this Git repository (`AGENTS.md`, `.cursor/rules/*.mdc`, and `docs/00..14/`) as the authoritative synchronization layer between ChatGPT, Cursor, and human engineers.

---

## 4. Phased Delivery and Gate Enforcement (Phases 0-14)

Agents must respect the active project phase and never jump ahead to unapproved phases:

| Phase | Name | Primary Location | Gate Rule |
|---|---|---|---|
| Phase 0 | Project Initiation | Root, `.cursor/rules/`, `docs/00-project-management/` | Establish governance, rules, ADRs, roadmap, open questions. **Zero application source code.** |
| Phase 1 | Existing System Analysis | `docs/01-existing-system-analysis/` | Closed via `ADR-002` (Greenfield Baseline Record). |
| Phase 2 | Product Discovery & Requirements | `docs/02-product-requirements/` | Requires approved PRD, roles/permissions, and MVP scope before Phase 3. |
| Phase 3 | System Architecture Design | `docs/03-system-architecture/` | Selects tech stack, module contracts, AI/publishing/routing architecture. Required before scaffolding `src/`. |
| Phase 4 | Database Design | `docs/04-database-design/` | Approves logical/physical schema, workspace keys, indexing, versioning before migrations. |
| Phase 5 | API & Integration Design | `docs/05-api-design/` | Approves endpoint contracts, auth scopes, error envelopes, AI/domain flows before API coding. |
| Phase 6 | UI/UX & Wireframe Specification | `docs/06-ui-ux/` | Approves user journeys, editor UX, AI suggestion review UX, and responsive states. |
| Phase 7 | Development Planning & Backlog | `docs/07-development-planning/` | Breaks approved designs into sequenced epics, stories, and test plans. |
| Phase 8 | Engineering Foundation & Setup | `docs/08-development-setup/` | Scaffolds approved stack in `src/`, `tests/`, `infrastructure/`, `scripts/`, CI/CD, linting. |
| Phase 9 | Feature Implementation | `docs/09-implementation/` | Iterative module implementation strictly against approved Phase 2-7 specs. |
| Phase 10 | QA, Security & Isolation Testing | `docs/10-testing/` | Full unit, integration, E2E, tenant-isolation, AI-guardrail, and domain-security verification. |
| Phase 11 | User Acceptance Testing (UAT) | `docs/11-uat/` | Stakeholder/lead UAT validation and defect resolution. |
| Phase 12 | Production Readiness & Deployment | `docs/12-deployment/` | Production infra, TLS/DNS routing, secrets, backups, monitoring, release checklist. |
| Phase 13 | Post-Launch Stabilization | `docs/13-operations/` | SLO monitoring, incident runbooks, cost/AI quota tuning, support operations. |
| Phase 14 | Documentation & Handover | `docs/14-handover/` | Complete architecture, operational, and contributor handover package. |

**Prohibited Premature Actions:**
- Do NOT scaffold application code in `src/`, `tests/`, `infrastructure/`, or `scripts/` prior to **Phase 8 (`Engineering Foundation & Setup`)** after Phases 3-7 design gates are formally approved.
- Do NOT write database migrations (`Alembic`) prior to Phase 4 schema approval and Phase 8 setup.
- Do NOT hardcode commercial billing plans, subscription paywalls, or tier limits while `OQ-BILL-01` and `OQ-BILL-02` remain `Open` (keep feature gates behind declarative `EntitlementServicePort` checks per `ADR-011`).

---

## 5. Approved Stack & Module Boundaries (`ADR-001`, `ADR-007`..`ADR-011`)

### 5.1 Approved Technology Stack Baseline (`Confirmed`)
- **Frontend (`ADR-007`):** `Next.js` (TypeScript, App Router) serving the Workspace Studio and SSR/ISR SEO-optimized public portfolios, communicating **exclusively** with `FastAPI` via generated typed OpenAPI 3.1 contracts (**zero direct PostgreSQL, Redis, AI SDK, or payment secret access in Next.js**).
- **Backend Modular Monolith (`ADR-007`):** `Python 3.12+` with `FastAPI` and `Pydantic v2` owning all 16 bounded domain modules, server-side `Workspace` RBAC/isolation (`ADR-003`), AI orchestration, and billing webhooks.
- **Persistence & Async Workers (`ADR-008`):** `PostgreSQL 16+` + `SQLAlchemy 2.0` async (`asyncpg`, `SqlAlchemyUnitOfWork`, `WorkspaceScopedRepository`) + `Alembic` migrations + `Redis 7+` + Python **`ARQ`** `asyncio` workers/cron sharing the monolith codebase.
- **Cloud & 3-Mode Custom Domains (`ADR-009`):** `AWS` native (`ECS Fargate` for `web`/`api`/`worker`, `RDS PostgreSQL`, `ElastiCache Redis`, `S3` presigned URLs + CloudFront OAC, `AWS Secrets Manager`/`KMS`, `CloudFront` + `ALB` + `ACM` with two-tier custom-domain TLS quota management).
- **AI & Dual-Billing Gateways (`ADR-010`, `ADR-011`):** Provider-agnostic `AIGatewayPort` (`OpenAI` primary + `Anthropic` fallback) and provider-agnostic `PaymentGatewayPort` (`Razorpay` for India + `Stripe` for global) decoupled from domain logic via `EntitlementServicePort`.

### 5.2 Module Boundaries (Modular Monolith Mandate)

When designing or implementing system components (Phases 3+), preserve explicit boundaries across these logical modules:

- `Identity` (authentication, sessions/tokens, account lifecycle)
- `Authorization` (server-side policy evaluation, role/permission checks, workspace access enforcement)
- `Workspace` (workspace lifecycle, membership, ownership boundaries)
- `Organization` (B2B organizations, org admins, cohort/member provisioning)
- `Profile` (`Professional Profile` source-of-truth entities: bio, experience, education, skills, projects, certifications, achievements, links)
- `Portfolio` (portfolio configurations, section selection/ordering, overrides, draft state)
- `CMS` (structured editing workflows, rich content blocks, preview orchestration)
- `Templates` (versioned visual templates, category metadata, theme tokens, layout schemas)
- `Publishing` (immutable published snapshots, visibility controls, path/subdomain/custom-domain routing, DNS/SSL verification)
- `Resume` (role-targeted resume configurations, section selection, version history, export pipelines)
- `AI` (provider-agnostic adapter, prompt/version registry, input sanitization, output validation, suggestion lifecycle, usage metering)
- `Media` (upload validation, malware/MIME/size checks, scoped storage, public vs private asset delivery)
- `Billing` (plans, subscriptions, entitlements, usage quotas - gated on Open Questions resolution)
- `Analytics` (privacy-safe portfolio/profile engagement metrics)
- `Admin` (platform administration, moderation, tenant support tooling)
- `Audit` (immutable security and administrative audit logs)

Cross-module communication must go through well-defined application/service interfaces rather than ad-hoc cross-module table mutations or presentation-layer coupling.

---

## 6. Definition of Done (Mandatory Completion Checklist)

No feature, endpoint, UI workflow, or architectural deliverable is considered `Done` unless every applicable item below is satisfied:

1. **Traceable Requirement:** Linked to an approved requirement, user story, or phase deliverable in `docs/`.
2. **Acceptance Criteria Met:** All functional and non-functional acceptance criteria are demonstrably fulfilled.
3. **Server-Side Workspace Authorization:** Every read/write path validates authenticated identity and workspace authorization on the server; automated negative tests prove cross-workspace access is rejected.
4. **Input Validation & Error Handling:** Strict server-side schema/type validation, safe failure states, and consistent, non-leaky error responses are in place.
5. **AI Safety & Approval Verification (if AI-related):** Automated tests verify the `Existing -> AI Request -> Suggestion -> Reject / Edit / Approve -> Save` state transitions, ensuring unapproved suggestions never overwrite profile/portfolio/resume records and fabricated claims are blocked.
6. **Publishing & Visibility Verification (if publishing-related):** Automated tests verify draft vs published snapshot isolation, private/unpublished access denial, and domain/slug ownership rules.
7. **Automated Test Suite Passing:** Unit, integration, and relevant end-to-end tests are written and passing in CI.
8. **Documentation Synchronized:** Relevant specs, API/DB docs, ADRs (`01-Architecture-Decision-Log.md`), and open questions (`03-Open-Questions-Register.md`) are updated in the same Pull Request.
9. **Code & Security Review:** Changes pass peer/lead code review and comply with `.cursor/rules/03-security-rules.mdc`.
