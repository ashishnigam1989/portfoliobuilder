# Phase 7: Test Strategy and Verification Plan

**Document ID:** `DOC-P7-04`  
**Phase:** Phase 7 - Development and Implementation Planning  
**Status:** `Proposed` (Submitted for Phase 7 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`06-Endpoint-Catalog-and-Traceability-Matrix.md`](../05-api-design/06-Endpoint-Catalog-and-Traceability-Matrix.md) Sec. 5, [`03-Multi-Tenant-Workspace-Isolation-and-RLS.md`](../04-database-design/03-Multi-Tenant-Workspace-Isolation-and-RLS.md), [`07-Screen-to-Endpoint-Traceability.md`](../06-ui-ux/07-Screen-to-Endpoint-Traceability.md) Sec. 7, [`04-Working-Model-and-Definition-of-Done.md`](../00-project-management/04-Working-Model-and-Definition-of-Done.md) Sec. 2.3

---

## 1. Purpose

Phase 9 proves each story on the pull request that introduces it. Phase 10 proves the system: full journeys, hostile cross-tenant abuse, accessibility, and load. Phase 10 does not replace the per-PR suites. A module PR that omits its required row is not mergeable, even if a later Phase 10 plan promises to cover it.

Tests run against ephemeral `PostgreSQL 16` and `Redis 7` in CI (`DOC-P3-06` Sec. 2). External vendors are fakes: `AIGatewayPort`, `PaymentGatewayPort`, and `EmailDeliveryPort`. No test calls live OpenAI, Anthropic, Razorpay, Stripe, or a mailbox.

---

## 2. Test Layers

| Layer | Location | What it proves | Database |
|---|---|---|---|
| Unit | `tests/backend/unit/`, `tests/frontend/unit/` | Pure domain rules: state transitions, sanitizer, anti-fabrication, entitlement evaluation, host classification, token contrast | None |
| Integration | `tests/backend/integration/` | Module service plus PostgreSQL and Redis: happy path, validation `422`, optimistic concurrency `409`, idempotency replay | Yes |
| Contract | `tests/backend/contract/` | Live app schema matches committed `openapi.json` and `schema.d.ts`. Undeclared fields return `422 VALIDATION_ERROR` (`extra="forbid"`). | App boot; Postgres for routes that need it |
| Workspace isolation and RLS | `tests/backend/security_isolation/` | `DB-ISO-*` at the SQL role, and `API-ISO-*` / `API-AUTH-*` / `API-CSRF-*` / `API-RBAC-*` at HTTP | Yes, two workspaces |
| AI guardrails | `tests/backend/ai_guardrails/` plus `UI-AI-*` | `API-AI-01`, `API-AI-02`, review UI | Yes, fake gateway |
| Publishing visibility | `tests/backend/publishing_visibility/` plus `UI-PUB-*` and `UI-DOM-*` | Draft versus snapshot, media quarantine, unverified domains | Yes |
| Frontend unit | `tests/frontend/unit/` | Route guards, CSRF header presence, public fetcher cookie strip, component states that do not need a browser | None |
| End-to-end smoke | `tests/frontend/e2e/` | One happy-path Playwright script per milestone once its screens exist | Yes |
| Phase 10 system | `docs/10-testing/` plus expanded `e2e/`, load, and a11y projects | Full `UJ-01`..`10`, penetration, WCAG audit, performance | Staging-like |

Contract tests import the FastAPI ASGI app. They do not parse markdown endpoint tables as a substitute for the schema.

---

## 3. Suites Required by Milestone

A milestone PR runs the rows for its story plus every row inherited from earlier milestones that its code can break. CI runs the whole backend suite on every PR once `M1` exists, so inheritance is automatic. The table names the suite that must be **added or extended** in that milestone.

| Milestone | Suites the milestone adds or extends | Existing ids |
|---|---|---|
| `M0` | Health integration, OpenAPI drift on the health document, frontend denylist, import-linter, `alembic heads` | `FE-BOUNDARY-01`, `API-CONTRACT-01` (empty surface) |
| `M1` | RLS default-deny, audit immutability, auth and CSRF, first cross-workspace `404`, register transaction | `DB-ISO-01`, `DB-ISO-06`, `API-AUTH-01`, `API-CSRF-01`, `API-ISO-01`, `API-RBAC-01` (admin denial), `UI-AUTH-01` |
| `M2` | Composite FK isolation, media quarantine, rich-text unit tests, import flag | `DB-ISO-02`, `DB-ISO-03`, `DB-ISO-04`, `DB-ISO-07`, `API-ISO-02`, `UI-IMP-01` |
| `M3` | Draft authorization, template switch, override non-mutation, preview `401` | `API-ISO-01` extended to portfolio routes, `UI-TPL-01` |
| `M4` | Snapshot isolation, public resolver, reserved slugs, unverified domain | `API-PUB-01`, `DB-ISO-05`, `API-DOM-01`, `UI-ROUTE-01`, `UI-PUB-01` |
| `M5` | Version immutability, PDF job, DOCX rejection | `UI-RES-01` |
| `M6` | Approval state machine, fabrication block, publish excludes pending text | `API-AI-01`, `API-AI-02`, `UI-AI-01`, `UI-AI-02` |
| `M7` | Moderation suspend, support read-only, audit query isolation | `API-RBAC-01` extended, `API-PUB-01` extended |
| `M8` | Webhook signature and replay | `API-BILL-01`, `UI-BILL-01` |
| `M9` | DNS fail-closed and wizard copy | `API-DOM-01` extended, `UI-DOM-01` |
| `M10` | Beacon has no cookie; summary isolation | `API-ISO-01` extended |
| `M11` | Org admin cannot patch profile; detach keeps personal workspace | `UI-B2B-01`, `API-RBAC-01` extended |

`API-CONC-01` (stale `If-Match` and idempotency replay) is required on every mutating story that the API spec marks with `If-Match` or `Idempotency-Key`, starting with the story that introduces that route. It is not delayed until Phase 10.

---

## 4. What Each Module PR Must Include

The PR touches one story. It includes the following, or the review rejects it.

| If the PR... | It must add or extend |
|---|---|
| Changes any Python under `modules/` or `core/` | Unit tests for the branch touched, and `import-linter` still green |
| Adds or changes a persisted command | Integration tests: happy path, one validation error, and the workspace-negative case (`401` unauthenticated, and `404` for a foreign `workspace_id`) |
| Adds a table or policy | The `DB-ISO-*` cases that apply to that table, run as `pb_app_rw` |
| Adds or changes an HTTP schema | `API-CONTRACT-01`: regenerated OpenAPI committed, one `extra="forbid"` request, frontend `schema.d.ts` updated in the same PR |
| Adds a cookie-authenticated mutation | `API-CSRF-01` for that route |
| Touches `ai` | `API-AI-01` and `API-AI-02`, even for a one-line prompt change |
| Touches publish, resolve, slugs, or media visibility | `API-PUB-01`. If the PR touches `custom_domains`, also `API-DOM-01` |
| Touches `billing` webhooks | `API-BILL-01` |
| Touches `Next.js` routes or the public fetcher | The `UI-*` row for that screen, at unit level. A Playwright smoke is required when the story's acceptance criteria name a screen. |
| Adds a frontend dependency | `FE-BOUNDARY-01` denylist job |
| Adds an Alembic revision | `alembic heads` is a single head, `alembic upgrade` then `downgrade` one step then `upgrade` on ephemeral Postgres, and the expand/contract label in `DOC-P7-05` Sec. 4 |

Negative tests use two fixtures, Workspace A and Workspace B, each with its own owner. Assertions check the response code and that Workspace B's row counts are unchanged. Error bodies must not contain B's ids, emails, or profile text (`DOC-P5-01` problem+json rules).

Frontend tests do not seed the database through a Next.js import. They either mock the generated client (unit) or hit `FastAPI` (Playwright). A test that opens `asyncpg` from `tests/frontend/` fails review.

---

## 5. What Phase 10 Owns

Phase 10 starts after `M7` is merged (the MVP critical path). Deferred milestones `M8`..`M11` get their own Phase 10 pass when they ship, using the same ownership split.

| Phase 10 deliverable (`docs/10-testing/`) | Scope that is **not** required on each module PR |
|---|---|
| `01-System-QA-Test-Matrix-and-Results.md` | Full `UJ-01`..`10` Playwright journeys across modules, including empty, error, and reload states. Module PRs carry one smoke for their story, not the cross-journey matrix. |
| `02-Workspace-Isolation-and-Security-Audit.md` | Adversarial pass beyond the automated negatives: IDOR parameter sweeps, media URL guessing, cookie scope on custom hosts, support-admin escalation, and a recorded execution of `DB-ISO-01`..`07` plus `API-ISO-01`..`02` against a staging-like dataset. |
| Custom-domain takeover section inside that audit | Hostile DNS and certificate attempts against the `DOC-P3-04` design once `M9` exists. `M4` only automates `API-DOM-01`. |
| `03-AI-Safety-and-Approval-Verification.md` | A prompt-injection and fabrication corpus larger than the two `API-AI-02` fixtures, plus a check that logs and traces contain no full prompt from another workspace. |
| `04-Performance-and-Accessibility-Report.md` | Load against public resolve (`NFR-PERF-*`), export timing, and the WCAG 2.1 AA audit `UI-A11Y-01` at `320px` and `1280px` for studio, AI dialog, DNS wizard, and each starter template. Module PRs keep keyboard names on new controls; they do not substitute for the audit. |
| Exit criterion | Zero open critical or high defects, as already stated in the Phase 10 README. |

Phase 10 may add tests under `tests/`. It does not relax a per-PR suite to "cover it later".

---

## 6. Fixture and Fake Rules

| Fake | Contract |
|---|---|
| `AIGatewayPort` fake | Returns a scripted string. Tests that expect fabrication pass a string containing a number absent from the source. Tests that expect success pass a paraphrase of the source. |
| `PaymentGatewayPort` fake | Used only in `M8`. Returns a deterministic `checkout_url`. Webhook tests sign the raw body with the test secret. |
| `EmailDeliveryPort` fake | Records the last message in memory. Tests assert the recipient and that the raw token matches the hash prefix stored, not a real inbox. |
| Clock | Domain code takes a clock port so expiry tests do not sleep. |
| Ids | Fixtures use `UUIDv7` helpers. Tests do not depend on insertion order except where keyset pagination is the assertion. |

Seed data in tests is inserted through module facades or factory helpers in `tests/backend`, not by importing another module's ORM model. That keeps the DAG intact inside tests (`DOC-P3-02` Sec. 1).

---

## 7. Coverage Expectations

There is no global line-coverage gate in Phase 8, because empty modules would make a percentage meaningless. Each story names the behaviors that must be asserted. Phase 10 may add a coverage floor after `M7` if the Engineering Lead wants one; this plan does not invent a percentage.

The non-negotiable floor is behavioral:

- Every new command has a happy path and a validation failure.
- Every new tenant route has an unauthenticated denial and a cross-workspace denial.
- AI and publishing changes run the mandatory suites in Section 4 even when the diff looks small.
