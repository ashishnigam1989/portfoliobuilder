# Phase 7: Development and Implementation Planning

**Status:** `In Review (Pending Phase 7 Engineering Lead Gate Approval)`  
**Prerequisites:** Phases 0-4 merged on `main`; Phase 1 closed (`ADR-002` Greenfield Baseline); Phase 5 API contracts and Phase 6 UI/UX specifications present on `main` at `afc11589` (both still `In Review` on the delivery roadmap); stack confirmed (`ADR-007`..`ADR-011`)  
**Last Updated:** 2026-12-20  
**Baseline Commit:** `afc11589cc068d978e0a639e460bbf930ebed0c1` (merge of PR #6)

---

## 1. Purpose

Phase 7 is the last planning gate before application code. It turns the approved product, architecture, database, API, and UI specifications into a dependency-ordered implementation plan for:

- All **16** `Python FastAPI` modules (`audit`, `identity`, `workspace`, `organization`, `authorization`, `billing`, `media`, `templates`, `profile`, `cms`, `portfolio`, `publishing`, `resume`, `ai`, `analytics`, `admin`) plus shared `core`.
- The `Next.js` (TypeScript, App Router) Workspace Studio and public portfolio renderer, which calls `FastAPI` only through a generated OpenAPI 3.1 SDK.
- The `ARQ` worker process built from the same backend package.

Phase 8 executes the scaffolding checklist in [`05-Engineering-Workflow-and-Phase-8-Checklist.md`](05-Engineering-Workflow-and-Phase-8-Checklist.md). Phase 9 executes milestones `M1` through `M7`. Later milestones stay gated on still-`Open` questions. This phase adds no files under `src/`, `tests/`, `infrastructure/`, or `scripts/`.

The Phase 0 placeholder names in this directory are replaced as follows: the implementation sequence is `DOC-P7-01`; the monorepo layout is `DOC-P7-02`; the epic and story backlog is `DOC-P7-03`; the verification plan (including what each module PR must prove, and what Phase 10 owns) is `DOC-P7-04`; branch, CI, migration, and Phase 8 checklist rules are `DOC-P7-05`; the traceability matrix is `DOC-P7-06`.

---

## 2. Phase 7 Deliverable Index

| Document | ID | Scope Summary | Status |
|---|---|---|---|
| [`01-Implementation-Roadmap-and-Milestones.md`](01-Implementation-Roadmap-and-Milestones.md) | `DOC-P7-01` | Milestone sequence `M0`..`M11` across the 16 modules, `Next.js`, and `ARQ`, with the dependency graph and the work that stays deferred. | `Proposed` (In Gate Review) |
| [`02-Monorepo-and-Package-Layout.md`](02-Monorepo-and-Package-Layout.md) | `DOC-P7-02` | Package layout for `Next.js` and `FastAPI`, the generated OpenAPI boundary, module-internal layers, and Docker Compose for local `PostgreSQL 16` and `Redis 7`. | `Proposed` (In Gate Review) |
| [`03-Epics-and-User-Stories-Backlog.md`](03-Epics-and-User-Stories-Backlog.md) | `DOC-P7-03` | Epics and vertical-slice stories with acceptance criteria, Definition of Done hooks, and links to `FR-*`, `UJ-*`, `SCR-*`, and `operationId` families. | `Proposed` (In Gate Review) |
| [`04-Test-Strategy-and-Verification-Plan.md`](04-Test-Strategy-and-Verification-Plan.md) | `DOC-P7-04` | Unit, integration, workspace isolation / RLS, and OpenAPI contract tests; the suite each module PR must include; the suite Phase 10 owns. | `Proposed` (In Gate Review) |
| [`05-Engineering-Workflow-and-Phase-8-Checklist.md`](05-Engineering-Workflow-and-Phase-8-Checklist.md) | `DOC-P7-05` | Branch and PR conventions, CI gates, expand/contract migration rules, and the Phase 8 scaffolding checklist. | `Proposed` (In Gate Review) |
| [`06-Traceability-Matrix.md`](06-Traceability-Matrix.md) | `DOC-P7-06` | Plan items traced to Phase 2-6 documents, `ADR-001`..`ADR-011`, and every still-`Open` `OQ-*` question. | `Proposed` (In Gate Review) |

---

## 3. Epistemic and Phase Gate Guardrails Observed

1. **Zero Application Code (`Verified`):** This phase changes documentation only. `src/`, `tests/`, `infrastructure/`, and `scripts/` stay at their `.gitkeep` placeholders. `Next.js` routes, `FastAPI` routers, `Alembic` revisions, Dockerfiles, and CI workflows are Phase 8 and Phase 9 work.
2. **Zero Silent Open-Question Closures (`Verified`):** All **44** items marked `Open` in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) stay `Open`, including `OQ-UX-01`..`OQ-UX-04`. The six `Confirmed` items (`OQ-TECH-01`..`OQ-TECH-04`, `OQ-AI-01`, `OQ-BILL-03`) and the four `Superseded by ADR-002` items are unchanged. Phase 7 adds no `OQ-*` id and confirms none.
3. **Upstream Gates Stay As Recorded (`Verified`):** The delivery roadmap still lists Phase 5 and Phase 6 as `In Review`. Phase 8 does not start when this pull request merges. It starts only after the Engineering Lead approves the Phase 5, Phase 6, and Phase 7 checklists.
4. **Zero Commercial Paywall Hardcoding (`Confirmed` via `ADR-011`):** Milestone `M1` introduces `EntitlementServicePort` and data-driven `plan_entitlements` rows. Checkout prices, free-versus-paid caps, and B2B packaging stay behind `OQ-BILL-01` and `OQ-BILL-02`.
5. **Release Phasing Follows `DOC-P2-05` (`Proposed`):** The MVP critical path is the B2C loop: account, workspace, canonical profile, portfolio draft, Mode A and Mode B publish, resume PDF, grounded AI review, and platform admin takedown. Organization portal, analytics product UI, commercial checkout, and self-serve custom-domain onboarding stay on later milestones because `OQ-PROD-02` is `Open`.

---

## 4. How Later Phases Use This Plan

| Phase | What it executes from this directory | What it must not do |
|---|---|---|
| **Phase 8** | `DOC-P7-05` Sec. 5 checklist and `DOC-P7-02` layout. Produces a booting `web`, `api`, and `worker`, Compose data services, CI, and an empty OpenAPI client. | Implement product behavior from `M1` onward. Choose answers for `Open` questions. |
| **Phase 9** | Stories in `DOC-P7-03` for `M1`..`M7`, in the order in `DOC-P7-01`. Each PR meets `DOC-P7-04` Sec. 4 and `DOC-P7-05` workflow rules. | Start `M8`..`M11` while their entry questions are `Open`. Collapse two milestones into one PR. |
| **Phase 10** | The system, penetration, accessibility, and load suites in `DOC-P7-04` Sec. 5. | Replace the per-PR isolation, AI, and publishing tests. Those stay mandatory on the PR that introduces the behavior. |

---

## 5. Phase 7 Gate Exit Checklist (Engineering Lead Sign-Off)

Before any Phase 8 scaffolding pull request:

- [ ] Review and approve Phase 7 specifications (`01` through `06`) in this directory.
- [ ] Confirm milestone order `M0`..`M7` as the implementation sequence, and confirm that `M8`..`M11` stay deferred while their `OQ-*` entry conditions in [`01-Implementation-Roadmap-and-Milestones.md`](01-Implementation-Roadmap-and-Milestones.md#4-intentionally-deferred-work) remain `Open`.
- [ ] Confirm the `Proposed` toolchain pins in [`02-Monorepo-and-Package-Layout.md`](02-Monorepo-and-Package-Layout.md#2-toolchain-pins) (`uv`, `npm`, Compose images) or replace them before Phase 8.
- [ ] Confirm no `Open` question in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) changed status in this phase ([`06-Traceability-Matrix.md`](06-Traceability-Matrix.md#4-open-questions-carried-forward)).
- [ ] Approve Phase 5 (`DOC-P5-01`..`DOC-P5-06`) and Phase 6 (`DOC-P6-01`..`DOC-P6-07`) if those gates are still open. Phase 8 waits on all three.
- [ ] Merge the approved Phase 7 pull request to `main`.
