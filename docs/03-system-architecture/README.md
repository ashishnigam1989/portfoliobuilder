# Phase 3: System Architecture Design

**Status:** `In Review (Pending Phase 3 Engineering Lead Gate Approval)`  
**Prerequisites:** Phase 0 & Phase 2 merged on `main`; Phase 1 closed (`ADR-002` Greenfield Baseline); Phase 3 Technology Stack Confirmed (`ADR-007`..`ADR-011`, 2026-12-19 IST)  
**Last Updated:** 2026-12-19

---

## 1. Purpose

Phase 3 translates the Portfolio Builder Product Requirements (`DOC-P2-01` through `DOC-P2-05`), foundational invariants (`ADR-001` through `ADR-006`), and Engineering Lead **Ashish Nigam's** confirmed 2026-12-19 technology stack selections (`ADR-007` through `ADR-011`) into a complete, implementation-guiding **System Architecture Specification Suite** covering:

- **Unified Application Stack (`ADR-007`):** `Next.js` (TypeScript, App Router) serving the Workspace Studio and SSR/ISR SEO-optimized public portfolios, communicating **exclusively** with the **`Python FastAPI`** modular monolith over typed OpenAPI 3.1 contracts (zero direct database or Redis access from Next.js).
- **Unified Python Persistence & Async Queue (`ADR-008`):** `PostgreSQL 16+` + `SQLAlchemy 2.0` async + `Alembic` migrations + `Redis 7+` + Python **`ARQ`** `asyncio` background workers sharing one backend codebase.
- **16-Module Monolith Blueprint (`ADR-001`):** Acyclic internal dependency DAG, public module facade contracts, Unit-of-Work boundaries, and Phase 8 folder topology across `Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, and `Audit`.
- **Defense-in-Depth `Workspace` Isolation (`ADR-003`):** Stateful revocable session architecture, end-to-end request context propagation, and four concentric backend isolation layers (`FastAPI` guard -> service FK check -> `WorkspaceScopedRepository` -> `PostgreSQL` composite constraints).
- **AWS Native Cloud & 3-Mode Custom-Domain TLS (`ADR-006`, `ADR-009`):** `ECS Fargate` (`web`, `api`, `worker`), `RDS PostgreSQL`, `ElastiCache Redis`, `S3` presigned URLs, `CloudFront` + `ALB` + `ACM`, and a two-tier custom-domain TLS termination strategy explicitly addressing AWS `ACM` certificate quotas.
- **Provider-Agnostic AI & Dual-Billing Gateways (`ADR-005`, `ADR-010`, `ADR-011`):** `OpenAI` primary + `Anthropic` circuit-breaker fallback with deterministic anti-fabrication validators (`Suggest -> Review -> Reject / Edit / Approve`), plus `Razorpay` (India) + `Stripe` (Global) signed idempotent webhooks decoupled behind `EntitlementServicePort`.

---

## 2. Phase 3 Deliverable Index

| Document | ID | Scope Summary | Status |
|---|---|---|---|
| [`01-System-Context-and-Container-Architecture.md`](01-System-Context-and-Container-Architecture.md) | `DOC-P3-01` | Approved stack matrix (`ADR-007`..`ADR-011`), `ARQ` vs `Celery` rationale, C4 Context/Container/Component Mermaid diagrams, OpenAPI typegen boundary, and sequence flows for authoring, public SSR/ISR serving, presigned S3 media, and PDF resume exports. | `Proposed` (In Gate Review) |
| [`02-Modular-Monolith-Internal-Architecture.md`](02-Modular-Monolith-Internal-Architecture.md) | `DOC-P3-02` | Internal design of all 16 Python FastAPI domain modules, acyclic tier DAG, Phase 8 repository/package layout blueprint, `SqlAlchemyUnitOfWork` transaction & audit co-commit rules, and structured AST/template/export seams. | `Proposed` (In Gate Review) |
| [`03-Auth-RBAC-and-Workspace-Isolation-Architecture.md`](03-Auth-RBAC-and-Workspace-Isolation-Architecture.md) | `DOC-P3-03` | Revocable `HttpOnly` session cookies (`Argon2id` + OAuth/SSO seam), CSRF defense, `Next.js -> FastAPI -> SQLAlchemy` principal propagation, 4-layer `Workspace` isolation, `ARQ` tenant job envelopes, and audited `Platform`/`Support Admin` guards. | `Proposed` (In Gate Review) |
| [`04-Publishing-Routing-and-Custom-Domain-TLS.md`](04-Publishing-Routing-and-Custom-Domain-TLS.md) | `DOC-P3-04` | Unified 3-mode routing (`platform.com/username`, `username.platform.com`, `www.username.com`), two-tier AWS custom-domain TLS termination addressing `ACM`/`ALB` quota limits, DNS challenge state machine, snapshot media isolation, and 3-tier cache invalidation. | `Proposed` (In Gate Review) |
| [`05-AI-Gateway-and-Dual-Billing-Architecture.md`](05-AI-Gateway-and-Dual-Billing-Architecture.md) | `DOC-P3-05` | `AIGatewayPort` (`OpenAI` primary + `Anthropic` fallback), 3-layer anti-fabrication & prompt-injection defense, `AISuggestion` approval lifecycle, `AIUsage` ledger, and `PaymentGatewayPort` (`Razorpay` + `Stripe`) idempotent webhook pipeline + `EntitlementServicePort`. | `Proposed` (In Gate Review) |
| [`06-AWS-Cloud-Security-and-Observability.md`](06-AWS-Cloud-Security-and-Observability.md) | `DOC-P3-06` | AWS Multi-AZ VPC & Security Group matrix, `ECS Fargate` autoscaling, GitHub Actions OIDC CI/CD quality gates, `AWS Secrets Manager` & `KMS`, `RDS` PITR / DR posture, and `OpenTelemetry` + redacted structured JSON logging + CloudWatch alarms. | `Proposed` (In Gate Review) |

---

## 3. Open Questions Resolution Summary & Preserved Guardrails

1. **Zero Application Code (`Verified`):** No files were added or modified in `src/`, `tests/`, `infrastructure/`, or `scripts/` (scaffolding occurs strictly in Phase 8 after Phases 4-7 gates).
2. **Confirmed Stack Open Questions Recorded (`Confirmed` on 2026-12-19 IST):**
   - `OQ-TECH-01` -> `Confirmed` via `ADR-007` (`Next.js` TypeScript App Router + `Python FastAPI` modular monolith).
   - `OQ-TECH-02` -> `Confirmed` via `ADR-008` (`PostgreSQL` + `SQLAlchemy 2.0` async + `Alembic`).
   - `OQ-TECH-03` -> `Confirmed` via `ADR-008` (`Redis` + Python `ARQ` async worker).
   - `OQ-TECH-04` -> `Confirmed` via `ADR-009` (`AWS` native: `ECS Fargate`, `RDS`, `ElastiCache`, `S3`, `CloudFront` + `ALB` + `ACM`).
   - `OQ-AI-01` -> `Confirmed` via `ADR-010` (`OpenAI` primary + `Anthropic` fallback behind provider-agnostic `AIGatewayPort`).
   - `OQ-BILL-03` -> `Confirmed` via `ADR-011` (`Razorpay` for India + `Stripe` for global behind provider-agnostic `PaymentGatewayPort`).
3. **All Remaining Product, Commercial, Legal & UX Questions Preserved `Open` (`Verified`):** Commercial tiers/pricing (`OQ-BILL-01`, `OQ-BILL-02`), workspace/profile cardinality (`OQ-WS-01..04`), template/AST/export policies (`OQ-TPL-01..04`, `OQ-PROF-01..04`, `OQ-RES-01..04`), apex/custom-domain rollout nuances (`OQ-PUB-01..05`), transactional email vendor (`OQ-TECH-05`), third-party APM add-ons (`OQ-TECH-06`), B2B org policies (`OQ-B2B-01..04`), and compliance/SLO thresholds (`OQ-OPS-01..04`) remain explicitly `Open` in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md).

---

## 4. Phase 3 Gate Exit Checklist (Engineering Lead Sign-Off)

Before advancing to **Phase 4: Database Design** (`docs/04-database-design/`):

- [ ] Review and approve `ADR-007` through `ADR-011` in [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md).
- [ ] Review and approve Phase 3 architecture specifications (`01` through `06`) in this directory.
- [ ] Confirm Phase-4-blocking cardinality and storage questions (`OQ-WS-02`, `OQ-WS-03`, `OQ-PROF-01..04`, `OQ-TPL-04`, `OQ-RES-03`, `OQ-PUB-03`, `OQ-AI-04`, `OQ-B2B-01`, `OQ-OPS-02`) ahead of physical schema finalization.
- [ ] Merge approved Phase 3 Pull Request to `main`.
