# Phase 7: Epics and User Stories Backlog

**Document ID:** `DOC-P7-03`  
**Phase:** Phase 7 - Development and Implementation Planning  
**Status:** `Proposed` (Submitted for Phase 7 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`01-Implementation-Roadmap-and-Milestones.md`](01-Implementation-Roadmap-and-Milestones.md), [`01-Product-Requirements-Document.md`](../02-product-requirements/01-Product-Requirements-Document.md), [`07-Screen-to-Endpoint-Traceability.md`](../06-ui-ux/07-Screen-to-Endpoint-Traceability.md), [`04-Working-Model-and-Definition-of-Done.md`](../00-project-management/04-Working-Model-and-Definition-of-Done.md)

---

## 1. How to Read a Story

Each story is one Phase 9 pull request, or one Phase 8 pull request when the id starts with `STY-M0`. A story is done only when its acceptance criteria pass and the Definition of Done in `docs/00-project-management/04-Working-Model-and-Definition-of-Done.md` is met, including the test row named in the story.

Relative size is scope, not a calendar estimate:

| Size | Meaning |
|---|---|
| `S` | One module layer or one screen cluster, few endpoints |
| `M` | A cohesive command set plus its screens and tests |
| `L` | A milestone-sized slice that must still be one PR only if the reviewer can read it; otherwise the story splits on the acceptance-criteria boundary |

Stories do not close `OQ-*` items. Where a criterion says "flag off" or "policy denial", the implementation keeps the question `Open`.

---

## 2. Epic Index

| Epic | Milestone | Owns | Governing requirements |
|---|---|---|---|
| `E0` Foundation | `M0` | Tooling, empty modules, Compose, CI | `ADR-007`, `ADR-008`, `NFR-OBS-02` |
| `E1` Tenancy kernel | `M1` | `audit`, `identity`, `authorization`, `workspace`, organization seam, entitlement seam | `FR-IDN-*`, `FR-AUTHZ-01`, `FR-AUTHZ-02`, `FR-WS-*`, `FR-ORG-01`, `FR-BILL-01`, `FR-AUD-01` |
| `E2` Profile and media | `M2` | `profile`, `media`, rich-text sanitizer | `FR-PROF-01`..`05`, `FR-MED-01`, `FR-MED-02`, `FR-CMS-02` |
| `E3` Drafts and templates | `M3` | `templates`, `portfolio`, `cms` dashboard and preview | `FR-TPL-*`, `FR-PORT-01`..`04`, `FR-CMS-01`, `FR-CMS-03` |
| `E4` Publishing | `M4` | `publishing` Mode A/B, public renderer | `FR-PUB-01`..`03`, `INV-05`, `NFR-SEO-01`, `NFR-PERF-01` |
| `E5` Resume | `M5` | `resume`, PDF worker | `FR-RES-01`..`04`, `UJ-06` |
| `E6` AI review | `M6` | `ai`, review UI | `FR-AI-01`..`03`, `FR-AI-05`, `INV-06`, `INV-07`, `UJ-03` |
| `E7` Admin and audit read | `M7` | `admin`, audit queries | `FR-ADM-01`..`03`, `FR-AUD-01`, `UJ-10` |
| `E8` Billing checkout | `M8` | Gateway adapters and checkout UI | `FR-BILL-02`, `ADR-011`. Entry: `OQ-BILL-01`, `OQ-BILL-02` `Confirmed` |
| `E9` Custom domains | `M9` | DNS wizard and ACM jobs | `FR-PUB-04`, `ADR-006`, `ADR-009`. Entry: `OQ-PROD-02` sequences Mode C |
| `E10` Analytics | `M10` | Beacon and daily rollup | `FR-ANL-01`. Entry: MVP `M7` complete |
| `E11` Organization portal | `M11` | Cohort product flows | `FR-ORG-02`..`04`. Entry: `OQ-B2B-04` sequences the portal |

---

## 3. Milestone M0 Stories (Phase 8)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M0-01` | `M` | Scaffold the backend tree in `DOC-P7-02` with empty 16-module packages and `import-linter` contracts. | 1. Each module imports. 2. A forbidden cross-tier import fails lint. 3. No product router is mounted except health. | Boundary lint | `DOC-P3-02` Sec. 5, `ADR-001` |
| `STY-M0-02` | `M` | Add Compose `postgres:16` and `redis:7`, roles `pb_migrator`, `pb_app_rw`, `pb_support_ro`, and `.env.example`. | 1. Both services become healthy. 2. App role cannot create tables. 3. Example env contains no live secrets. | Compose health | `DOC-P4-03`, `ADR-008` |
| `STY-M0-03` | `S` | Add Alembic env with advisory lock, `lock_timeout` `5s`, `statement_timeout` `60s`, and a single empty head. | 1. `alembic upgrade head` succeeds on Compose Postgres. 2. `alembic heads` prints one head. 3. No product table is created. | `alembic check` | `DOC-P4-06` Sec. 1 |
| `STY-M0-04` | `M` | Boot `uvicorn` and `arq` from the same package. Implement `GET /health/live` and `GET /health/ready`. | 1. Live returns 200 without dependencies. 2. Ready checks `SELECT 1` and Redis `PING`. 3. Worker executes a no-op task. | Integration health | `DOC-P5-06` health row, `NFR-REL-02` |
| `STY-M0-05` | `M` | Scaffold the `Next.js` route groups from `DOC-P6-01`, `proxy.ts` host classes, and the generated OpenAPI client. | 1. APP and public host classes are unit-tested. 2. Public fetcher attaches no cookie. 3. `FE-BOUNDARY-01` denylist passes. 4. No component library is added. | `UI-ROUTE-01` skeleton, `FE-BOUNDARY-01` | `ADR-007`, `DOC-P6-01`, `OQ-UX-02` |
| `STY-M0-06` | `M` | Add the PR CI workflow in `DOC-P7-05` Sec. 3 stages 1 and 2. | 1. Lint, types, boundary, OpenAPI drift, secret scan, unit, and integration jobs run on pull requests. 2. No deploy job exists. | CI on the Phase 8 PR | `DOC-P3-06` Sec. 2 |

---

## 4. Milestone M1 Stories (Tenancy Kernel)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M1-01` | `L` | `audit` append-only log, RLS mode helpers, and `FORCE ROW LEVEL SECURITY` on the first tenant tables. | 1. `pb_app_rw` cannot `UPDATE` or `DELETE` `audit_logs`. 2. A session with no workspace context sees zero tenant rows. 3. Audit insert rolls back with the domain change. | `DB-ISO-01`, `DB-ISO-06` | `FR-AUD-01`, `DOC-P4-03`, `ADR-003` |
| `STY-M1-02` | `L` | Identity register, verify, login, logout, logout-all, session list, password reset, step-up, and account deletion request. | 1. Duplicate email responses do not reveal whether the account exists. 2. Password reset revokes other sessions. 3. Tokens are single-use. 4. Email goes through `EmailDeliveryPort` (log adapter). 5. OAuth routes exist and return "unavailable" while the provider list is empty. | `API-AUTH-01`, `API-CSRF-01` | `FR-IDN-01`..`04`, `UJ-01`, `SCR-AUTH-*`, `OQ-WS-01`, `OQ-TECH-05` |
| `STY-M1-03` | `M` | Workspace provisioning inside the register transaction: workspace, owner membership, primary profile shell. Settings read and patch. Export and deletion requests. Invitation routes that deny while collaborator roles are undecided. | 1. The three provisioned rows commit or roll back together. 2. `POST /api/v1/workspaces` is policy-gated for a second personal workspace. 3. Owner can patch workspace settings (`SCR-STU-04`). 4. Export job and deletion request endpoints exist and honor step-up. 5. Member invite and accept endpoints return policy denial and are absent from navigation (`OQ-WS-04`). | Integration + `API-ISO-01` | `FR-WS-01`, `FR-WS-02`, `FR-WS-03`, `OQ-WS-02`, `OQ-WS-03`, `OQ-WS-04`, `SCR-STU-01`, `SCR-STU-04`, `SCR-STU-05`, `SCR-STU-09`, `SCR-AUTH-07` |
| `STY-M1-04` | `M` | Authorization facade and `GET .../my-permissions`. | 1. Client-supplied role claims are ignored. 2. Missing membership is `404 WORKSPACE_NOT_FOUND`. 3. Platform admin routes reject a workspace owner. | `API-RBAC-01` subset | `FR-AUTHZ-01`, `FR-AUTHZ-02`, `DOC-P2-03` |
| `STY-M1-05` | `M` | Billing tables, seed plans, and `EntitlementServicePort` with permissive configured rows. | 1. No Python constant names a price or a free-tier cap. 2. `GET /api/v1/billing/plans` returns seed rows. 3. Checkout routes are not mounted. | Unit on the port | `FR-BILL-01`, `ADR-011`, `OQ-BILL-01`, `OQ-BILL-02`, `SCR-MKT-02` |
| `STY-M1-06` | `M` | Organization tables and facade. Create and invite return policy denial. | 1. A personal workspace has no organization row. 2. `POST /api/v1/organizations` does not create a row while `OQ-B2B-04` is `Open`. 3. Detach columns exist and are unused. | Integration policy denial | `FR-ORG-01`, `DOC-P6-01` Sec. 3.4, `OQ-B2B-04` |
| `STY-M1-07` | `M` | Studio and auth screens for `M1` endpoints. | 1. Deep links without a session redirect to `/login?return=` and reject off-site returns. 2. Register lands in the new workspace. 3. Disabled OAuth providers render the unavailable state. | `UI-AUTH-01` | `SCR-AUTH-01`..`06`, `SCR-STU-01`, `SCR-STU-03`, `SCR-STU-10`, `UJ-01` |

`STY-M1-03` includes the profile shell row only. Section CRUD is `M2`.

---

## 5. Milestone M2 Stories (Profile and Media)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M2-01` | `M` | Media upload intent, complete, quarantine, magic-byte allowlist, size cap, and private download URL. | 1. A disallowed MIME or mismatched magic bytes stays `QUARANTINED` and is not publicly readable. 2. Assets are workspace-scoped. 3. `validate_and_finalize_media` runs in `ARQ` after commit. | `API-PUB-01` media clause, `API-ISO-02` | `FR-MED-01`, `FR-MED-02`, `SCR-STU-07` |
| `STY-M2-02` | `L` | Profile root and all 18 collections: CRUD, reorder, highlights, skill joins, project media. | 1. Stable ids survive edits. 2. `start` after `end` is `422`. 3. A student with zero experiences can still save education, projects, and skills. 4. Cross-workspace media ids fail the composite FK. | `API-ISO-02`, `DB-ISO-04` | `FR-PROF-01`, `FR-PROF-02`, `SCR-PRF-01`..`13`, `OQ-PROF-01` |
| `STY-M2-03` | `S` | `RichTextDocV1` sanitizer used by narrative fields. | 1. Script, event handlers, and `javascript:` URLs are rejected. 2. Stored JSON matches the AST in `DOC-P4-04`. | Unit | `FR-CMS-02`, `OQ-PROF-04` |
| `STY-M2-04` | `S` | Completeness score and onboarding panels. | 1. Score uses section presence only. 2. It never invents a suggested employer. | Unit | `FR-PROF-03`, `SCR-ONB-01`..`04`, `UJ-01` |
| `STY-M2-05` | `M` | Import staging endpoints behind a flag that defaults off. | 1. While the flag is off, `POST .../imports` returns policy denial and writes no profile rows. 2. Tests with the flag forced on prove `PENDING_USER_REVIEW` does not change profile counts until commit, and discard changes nothing. | `UI-IMP-01` at API level | `FR-PROF-04`, `UJ-02`, `OQ-PROF-02`, `SCR-IMP-01`, `SCR-IMP-02` |

---

## 6. Milestone M3 Stories (Drafts and Templates)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M3-01` | `M` | Template and template-version catalog seeded from `DOC-P4-06` Sec. 4, served read-only. | 1. Seed is idempotent. 2. Response is schema and tokens, not HTML. 3. Docs and UI copy do not claim the seed count closes `OQ-TPL-01` or `OQ-RES-02`. | Contract | `FR-TPL-01`..`03`, `SCR-MKT-03`, `SCR-MKT-04`, `OQ-TPL-01` |
| `STY-M3-02` | `M` | Portfolio create, section visibility, item selection, reorder. | 1. Hiding an item leaves the profile row intact. 2. Create checks `EntitlementServicePort` for concurrent portfolios. 3. The seed entitlement allows the action without a hardcoded cap in the portfolio module. | Integration | `FR-PORT-01`, `FR-PORT-02`, `OQ-PUB-01`, `SCR-PRT-01`, `SCR-PRT-04` |
| `STY-M3-03` | `M` | Lossless template switch. | 1. Profile item selections remain. 2. Unknown slots return `unmapped_slot_warnings` and keep stored config. 3. No published URL exists yet; the draft response is the assertion target. | `UI-TPL-01` API half | `FR-PORT-03`, `INV-04`, `SCR-PRT-07`, `OQ-TPL-04` |
| `STY-M3-04` | `M` | Copy overrides and explicit promote-to-profile. | 1. Saving an override does not change the profile field. 2. Promote is a separate call and requires `profile:write`. 3. Clearing the override shows the canonical value again. | Integration | `FR-PROF-05`, `OQ-PROF-03`, `SCR-PRT-06` |
| `STY-M3-05` | `M` | Dashboard summary and authenticated draft preview, plus the studio canvas. | 1. Preview requires `portfolio:read_draft`. 2. Unauthenticated preview is `401`. 3. Dashboard counts only this workspace. | `API-ISO-01` | `FR-CMS-01`, `FR-CMS-03`, `SCR-STU-02`, `SCR-PRT-03`, `UJ-04` |
| `STY-M3-06` | `S` | Theme token editor bound to `ThemeTokensPayloadV1` fields present on the schema. | 1. Unknown token keys are `422`. 2. Contrast failures from the template schema are shown and not saved. | Contract | `FR-TPL-02`, `SCR-PRT-05`, `OQ-TPL-03`, `OQ-UX-01` |

---

## 7. Milestone M4 Stories (Publishing)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M4-01` | `L` | Publish, unpublish, list versions, rollback. | 1. Publish writes `published_versions` and pins referenced media. 2. A later profile edit does not change the resolve payload. 3. `PENDING_REVIEW` AI text cannot be published (`M6` adds the suggestion; this story asserts the snapshot builder ignores unknown suggestion rows if present, and `M6` adds the full gate). 4. Rollback restores a prior snapshot id. | `API-PUB-01` | `FR-PUB-01`, `INV-05`, `UJ-05`, `SCR-PUB-01`, `OQ-PUB-03` |
| `STY-M4-02` | `M` | Slug claim, reserved handles, cooldown redirect. | 1. Reserved handles from `DOC-P4-06` Sec. 4 cannot be claimed. 2. Rename keeps a `COOLDOWN_REDIRECT` row. 3. Resolve returns `308` for the old slug. | Integration | `FR-PUB-02`, `FR-PUB-03`, `SCR-PUB-02`, `OQ-PUB-02`, `OQ-PROD-01` |
| `STY-M4-03` | `L` | Public resolver for `PATH` and `SUBDOMAIN`, and the `(public)` renderer. | 1. Resolve fetches send no cookie. 2. `DRAFT_PRIVATE`, unpublished, and `SUSPENDED_MODERATION` return `404`. 3. HTML matches the snapshot, including `noindex` when `robots_index` is false. | `API-PUB-01`, `UI-PUB-01`, `UI-ROUTE-01`, `DB-ISO-05` | `FR-PUB-01`, `NFR-SEO-01`, `SCR-SITE-01`, `SCR-SITE-02`, `OQ-PROD-03` |
| `STY-M4-04` | `S` | Post-commit `invalidate_edge_caches` job and `ETag` / cache tags. | 1. The job is enqueued only after commit. 2. A failed enqueue does not roll back the snapshot (outbox or retry row as in `DOC-P3-02` Sec. 6.1). | Integration | `DOC-P5-04`, `NFR-PERF-01` |
| `STY-M4-05` | `M` | Custom-domain table and fail-closed resolver branch, without the self-serve wizard. | 1. Inserting `www.example.com` as `PENDING_DNS` yields `404` on resolve. 2. No ACM client is called. 3. `GET /internal/v1/domains/tls-allow` returns `403` for that host. 4. Wizard UI is absent. | `API-DOM-01` | `FR-PUB-04`, `ADR-006`, `OQ-PUB-04`, `OQ-PROD-02` |

Shared-link routes stay unmounted (`OQ-PUB-05`). SEO settings on the draft are included in `STY-M4-03` via `SCR-PUB-04`.

---

## 8. Milestone M5 Stories (Resume)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M5-01` | `M` | Resume CRUD, section items, highlight curation, layout switch. | 1. Switching layout keeps selected items (`INV-04`). 2. Resume edits do not change the profile or any portfolio. | Integration | `FR-RES-01`, `FR-RES-02`, `SCR-RES-01`..`04`, `OQ-RES-02` |
| `STY-M5-02` | `M` | Immutable `ResumeVersion` create, list, and restore-to-draft. | 1. Creating a version freezes `ResumeSnapshotV1`. 2. Later profile edits do not change the stored snapshot. 3. Restore copies into the draft and leaves the historical version intact. | Integration | `FR-RES-03`, `SCR-RES-05`, `OQ-RES-03` |
| `STY-M5-03` | `M` | `ARQ` PDF export from a saved version. | 1. Export of a draft with no version returns `422`. 2. The artifact download is a private presigned GET. 3. `DOCX` is rejected while the enabled-format list is `PDF` only. 4. The public renderer never receives the download URL. | `UI-RES-01` | `FR-RES-04`, `SCR-RES-06`, `OQ-RES-01` |

`SCR-RES-07` is not built (`OQ-RES-04`).

---

## 9. Milestone M6 Stories (AI)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M6-01` | `M` | Create suggestion for the four flag-on capabilities: headline, summary, experience bullets, project description. | 1. Target field is unchanged when status is `PENDING_REVIEW`. 2. Disabled capability keys, including `AI_TAILOR_RESUME_TO_ROLE`, return policy denial. 3. Provider calls go through `AIGatewayPort` with a fake adapter in tests. 4. Prompts contain only the authorized source fields. | `API-AI-01` | `FR-AI-01`, `ADR-010`, `UJ-03`, `SCR-AI-01`, `OQ-AI-02`, `OQ-RES-04` |
| `STY-M6-02` | `M` | Approve, edit-and-approve, and reject. | 1. Reject leaves the target unchanged. 2. Approve writes the target and an audit row in one transaction. 3. Edit-and-approve persists the user-edited text, not the original model text. 4. Publish snapshots exclude `PENDING_REVIEW` text. | `API-AI-01` | `FR-AI-02`, `INV-06`, `SCR-AI-02`, `ADR-005` |
| `STY-M6-03` | `M` | Anti-fabrication validator. | 1. Source notes under 15 characters return `422 AI_INSUFFICIENT_SOURCE_FACTS`. 2. A mocked model string that introduces a number or employer absent from the source returns `422 AI_FABRICATION_BLOCKED` and no `PENDING_REVIEW` row. 3. Coaching notes are not part of the approve body. | `API-AI-02`, `UI-AI-02` | `FR-AI-03`, `INV-07`, `SCR-AI-02` |
| `STY-M6-04` | `S` | Usage ledger, expiry job, and entitlement check. | 1. Ledger rows record tokens without prompt bodies beyond the minimization rule in `DOC-P3-05`. 2. Caps and `expires_at` are read from configuration. 3. The PR does not set a commercial quota number. | Unit | `FR-AI-05`, `OQ-AI-03`, `OQ-AI-04`, `SCR-AI-03`, `SCR-AI-04` |
| `STY-M6-05` | `M` | Side-by-side review UI. | 1. Existing and suggested text are both visible. 2. Reject and navigation away keep the saved value. 3. Focus moves to the status message after approve. | `UI-AI-01` | `DOC-P6-04`, `UJ-03` |

---

## 10. Milestone M7 Stories (Admin and Audit Read)

| ID | Size | Story | Acceptance criteria | Tests | Trace |
|---|---|---|---|---|---|
| `STY-M7-01` | `M` | Public abuse report and moderation actions that suspend a published URL. | 1. Suspend sets the portfolio unreachable on resolve within the request, and the public URL is gone on the next resolve. 2. The action requires step-up and admin ticket headers. 3. An audit row records the actor and reason. | `API-RBAC-01`, `API-PUB-01` | `FR-ADM-02`, `UJ-10`, `SCR-MKT-06`, `SCR-ADM-01`, `OQ-OPS-03` |
| `STY-M7-02` | `S` | Reserved-handle admin and template publish/deprecate. | 1. Adding a reserved handle blocks a later slug claim. 2. Deprecating a template does not change an existing `PublishedVersion` pin. | Integration | `FR-ADM-01`, `FR-TPL-03`, `SCR-ADM-02`, `SCR-ADM-03`, `OQ-TPL-04` |
| `STY-M7-03` | `M` | Support diagnostics are a read-only transaction. | 1. Missing step-up or ticket headers fail. 2. The handler has no update statement. 3. A workspace owner receives `403`. | `API-RBAC-01` | `FR-ADM-03`, `SCR-ADM-04` |
| `STY-M7-04` | `S` | Workspace audit log query for `audit:read_workspace`. | 1. Results are keyset paginated. 2. Another workspace's ids return `404`. | `API-ISO-01` | `FR-AUD-01`, `SCR-STU-08` |

---

## 11. Deferred Epic Stories

These stories are specified so the backlog is complete. They are not scheduled inside `M1`..`M7`. The entry condition is on the epic.

### 11.1 `E8` Billing checkout (`M8`)

| ID | Size | Story | Acceptance criteria | Tests |
|---|---|---|---|---|
| `STY-M8-01` | `M` | `Razorpay` and `Stripe` checkout-session and portal endpoints. | 1. Amount and currency come from `billing_plans` rows. 2. The UI shows no price that was absent from the payload. 3. Success return does not show an active plan until `GET` subscription says so. | `UI-BILL-01` |
| `STY-M8-02` | `M` | Raw-body HMAC webhooks and `process_billing_webhook`. | 1. Bad signatures return `400 WEBHOOK_SIGNATURE_INVALID`. 2. Replays return `200` with `duplicate: true` and do not double-apply. | `API-BILL-01` |

### 11.2 `E9` Custom domains (`M9`)

| ID | Size | Story | Acceptance criteria | Tests |
|---|---|---|---|---|
| `STY-M9-01` | `L` | DNS TXT and CNAME verification job, then certificate polling, using the two-tier design in `DOC-P3-04`. | 1. Verification failure leaves the host unpublished. 2. Tier 2 allow-list admits only `ACTIVE` hosts. 3. The wizard shows TXT and CNAME values and does not list the host as live while `PENDING_DNS`. | `API-DOM-01`, `UI-DOM-01` |

`STY-M9-01` does not choose a TLS design other than `DOC-P3-04`. `OQ-PUB-04` stays `Open` until the Engineering Lead confirms that design. If the question is still `Open` when `OQ-PROD-02` sequences Mode C in, the story stops and asks. It does not guess.

### 11.3 `E10` Analytics (`M10`)

| ID | Size | Story | Acceptance criteria | Tests |
|---|---|---|---|---|
| `STY-M10-01` | `M` | Cookieless beacon, daily rollup job, workspace summary. | 1. Events store no profile prose and no session cookie. 2. Summary for workspace B is `404` to a member of A. | `API-ISO-01` |

### 11.4 `E11` Organization portal (`M11`)

| ID | Size | Story | Acceptance criteria | Tests |
|---|---|---|---|---|
| `STY-M11-01` | `L` | Organization create, members, cohorts, invitations, and bulk invite job. | 1. Invite acceptance stores consent. 2. Duplicate invites are idempotent. 3. The story's invite rules follow whatever `OQ-B2B-02` confirmed; if that question is still `Open`, the story does not ship bulk invite. | `API-RBAC-01` |
| `STY-M11-02` | `M` | Readiness summary, review comments, alumni detach. | 1. `ORG_ADMIN` has no control and no successful call for `PATCH .../profile`. 2. Detach leaves the personal workspace and profile in place. | `UI-B2B-01` |

---

## 12. Definition of Done Hook on Every Story

Every story PR description includes:

1. The story id and milestone.
2. The `FR-*`, `UJ-*`, `SCR-*`, and `ADR-*` ids from this file.
3. Any `OQ-*` id the story touches, and the sentence "status unchanged".
4. The test ids that ran.
5. A migration note: `none`, `expand`, or `contract`, per `DOC-P7-05` Sec. 4.

A reviewer rejects a PR that mixes two story ids, that mounts a deferred route, or that changes an `OQ-*` status.
