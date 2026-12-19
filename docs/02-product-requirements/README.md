# Phase 2: Product Discovery and Detailed Requirements

**Status:** `In Review (Pending Phase 2 Engineering Lead Gate Approval)`  
**Prerequisites:** Phase 0 approved on `main` and Phase 1 closed (`ADR-002` Greenfield Baseline)  
**Last Updated:** 2026-12-19

---

## 1. Purpose

Phase 2 translates the Portfolio Builder baseline vision (`DOC-P0-00`) and foundational Architecture Decision Records (`ADR-001` through `ADR-006`) into a complete, decision-grade, technology-stack-neutral **Product Discovery & Requirements** specification suite covering:

- Dual **B2C** (students, freshers, working professionals, developers, designers, freelancers, consultants, business owners) and **B2B** (universities, bootcamps, companies, agencies, reviewers) positioning and value propositions.
- Strict domain separation across `User -> Workspace -> ProfessionalProfile` (canonical career source of truth), `Portfolio` (versioned `Templates`, draft vs `PublishedVersion` snapshots, 3 URL modes), and `Resume` (role-targeted layouts, `ResumeVersion` history, ATS exports).
- Functional requirements (`FR-*`) across all 16 modular monolith domain modules.
- Day-one provider-agnostic `AI` workflows enforcing `Suggest -> Review -> Reject / Edit / Approve` and strict anti-fabrication rules.
- Server-enforced RBAC and tenant isolation (`NFR-SEC-*`), privacy/portability/erasure (`NFR-PRIV-*`), performance/SEO/accessibility targets, release phasing, and end-to-end Requirements Traceability (`RTM`).

---

## 2. Phase 2 Deliverable Index

| Document | ID | Scope Summary | Status |
|---|---|---|---|
| [`01-Product-Requirements-Document.md`](01-Product-Requirements-Document.md) | `DOC-P2-01` | Product vision, market positioning, strategic business objectives (`BO-01..08`), core domain invariants (`INV-01..07`), and complete module-by-module functional requirements (`FR-*`) across all 16 modular monolith domains. | `Proposed` (In Gate Review) |
| [`02-Personas-and-User-Journeys.md`](02-Personas-and-User-Journeys.md) | `DOC-P2-02` | B2C (`P-B2C-01..08`), B2B (`P-B2B-01..03`), operations (`P-OPS-01`), and visitor (`P-EXT-01`) personas plus 10 end-to-end user journeys (`UJ-01..10`) covering onboarding, profile authoring/import, AI review, template switching, 3-mode publishing, resume tailoring, B2B cohorts, and moderation. | `Proposed` (In Gate Review) |
| [`03-Roles-and-Permissions-Matrix.md`](03-Roles-and-Permissions-Matrix.md) | `DOC-P2-03` | Server-side authorization invariants (`ADR-003`), tenant `Workspace` vs B2B `Organization` vs `Platform/Support Admin` role taxonomy, complete resource-action permission matrix, B2B personal-ownership boundaries, and mandatory negative test rules. | `Proposed` (In Gate Review) |
| [`04-Domain-Content-and-AI-Workflows.md`](04-Domain-Content-and-AI-Workflows.md) | `DOC-P2-04` | Canonical `ProfessionalProfile` entity/field taxonomy and validation rules, presentation override precedence, `Portfolio`/`Templates` schema contract, 3-mode URL & DNS reservation rules (`ADR-006`), `Resume` versioning, and formal `AISuggestion` state machine & anti-fabrication validators (`ADR-005`). | `Proposed` (In Gate Review) |
| [`05-Non-Functional-Requirements-and-Traceability.md`](05-Non-Functional-Requirements-and-Traceability.md) | `DOC-P2-05` | Non-functional requirements (`NFR-SEC`, `NFR-PRIV`, `NFR-PERF`, `NFR-REL`, `NFR-SEO`, `NFR-A11Y`, `NFR-OBS`), `MVP` vs `Phase-Next` vs `Conditional` scope matrix, Open Questions (`OQ-*`) decision guide, and full Requirements Traceability Matrix (`RTM`). | `Proposed` (In Gate Review) |

---

## 3. Epistemic & Phase Gate Guardrails Observed

1. **Zero Application Code (`Verified`):** No files were added or modified in `src/`, `tests/`, `infrastructure/`, or `scripts/`.
2. **Technology Stack Kept `Open` (`Confirmed` via `ADR-002`):** Zero unapproved assumptions were made regarding frontend/backend frameworks, databases, cloud hosts, AI vendors, or payment gateways (`OQ-TECH-01..06`, `OQ-AI-01`, `OQ-BILL-03`).
3. **Zero Silent Open-Question Closures (`Verified`):** Every unresolved `OQ-*` item in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) remains explicitly `Open` and is mapped to clean configurable seams in [`05-Non-Functional-Requirements-and-Traceability.md`](05-Non-Functional-Requirements-and-Traceability.md#3-open-questions-impact-analysis-and-phase-gate-decision-guide).

---

## 4. Phase 2 Gate Exit Checklist (Engineering Lead Sign-Off)

Before advancing to **Phase 3: System Architecture Design** (`docs/03-system-architecture/`):

- [ ] Review and approve Phase 2 specifications (`01` through `05`) in this directory.
- [ ] Confirm or refine Phase-2-targeted decisions in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) (`OQ-PROD-01..04`, `OQ-WS-01..04`, `OQ-PROF-01..03`, `OQ-RES-01..04`, `OQ-PUB-01..03,05`, `OQ-B2B-01..04`, `OQ-BILL-01..02`).
- [ ] Merge approved Phase 2 Pull Request to `main`.
