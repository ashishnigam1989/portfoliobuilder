# Phase 7: Implementation Roadmap and Milestones

**Document ID:** `DOC-P7-01`  
**Phase:** Phase 7 - Development and Implementation Planning  
**Status:** `Proposed` (Submitted for Phase 7 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Baseline:** `main` at `afc11589cc068d978e0a639e460bbf930ebed0c1`  
**Related Specs:** [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md), [`05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md), [`02-Delivery-Roadmap-and-Gates.md`](../00-project-management/02-Delivery-Roadmap-and-Gates.md)

---

## 1. Sequencing Rules

Implementation follows the acyclic module DAG in `DOC-P3-02` Sec. 3 and the Phase 9 order already recorded in the delivery roadmap: Identity and Workspace, then Professional Profile, then Templates and Portfolio drafts, then multi-mode publishing, then Resume Studio, then AI suggestion workflows, then Admin and Audit.

Five rules keep that order from drifting:

1. **A milestone is a vertical slice.** Each of `M1`..`M7` lands the owning `FastAPI` module behavior, the `ARQ` jobs that module owns, and the `Next.js` screens that call those endpoints. A backend-only milestone that leaves the studio unable to exercise the behavior is not done.
2. **Lower tiers land before higher tiers.** `audit` and `core` precede tenancy. Tenancy precedes profile and media. Profile and templates precede portfolio, resume, publishing, and AI. `EntitlementServicePort` exists before any module checks a limit (`DOC-P3-02` Sec. 6.2).
3. **Schema seams land with the module that owns the tables.** `organization`, `billing`, `analytics`, and custom-domain tables are created by the milestone that owns them, even when the product UI for that capability is deferred. `FR-ORG-01` requires the B2B seam in the MVP data model so a later portal does not rewrite tables.
4. **Open questions stay configurable.** A milestone may create the endpoint, table, and feature flag specified in `DOC-P5-06` Sec. 4. It may not hardcode the undecided policy. Entry conditions for deferred milestones are in Section 4.
5. **One milestone is many pull requests.** Story identifiers in `DOC-P7-03` are the PR slices. A milestone is complete when every story in it is merged and its verification row in `DOC-P7-04` Sec. 3 is green.

`M0` is Phase 8. `M1`..`M7` are the Phase 9 MVP critical path (`Proposed`, pending `OQ-PROD-02`). `M8`..`M11` are specified now so Phase 9 does not invent a different sequence later, and they do not start while their entry questions are `Open`.

---

## 2. Milestone Catalog

| ID | Name | Executed in | Modules and surfaces | Depends on | Done when |
|---|---|---|---|---|---|
| `M0` | Engineering foundation | Phase 8 | Empty packages for all 16 modules and `core`; `ARQ` process boots; `Next.js` App Router shells; Compose `PostgreSQL 16` + `Redis 7`; CI stages 1-2 | Phase 5, 6, and 7 gates approved | `DOC-P7-05` Sec. 5 checklist is checked. `GET /health/live` and `GET /health/ready` pass. No product endpoint exists beyond health. |
| `M1` | Tenancy kernel | Phase 9 | `audit`, `identity`, `authorization`, `workspace`, `organization` (tables, facade, policy-denied create), `billing` (`EntitlementServicePort` + seed rows only) | `M0` | Register creates a user, a personal workspace, owner membership, and an empty primary profile shell in one transaction with an `audit_logs` row. Cross-workspace reads return `404`. |
| `M2` | Canonical profile and media | Phase 9 | `profile` (19 tables), `media`, `cms` rich-text sanitizer | `M1` | All 18 career collections support CRUD and reorder. Media upload stays quarantined until magic-byte validation. Import staging never auto-commits (`OQ-PROF-02`). |
| `M3` | Templates, drafts, studio chrome | Phase 9 | `templates`, `portfolio`, `cms` dashboard and preview; studio shell screens | `M2` | A workspace can build a draft portfolio, switch templates without losing items (`INV-04`), and preview the draft while logged in. Public hosts still 404. |
| `M4` | Publish Mode A and Mode B | Phase 9 | `publishing`; public `Next.js` renderer; `ARQ` cache invalidation | `M3` | Publish writes an immutable `PublishedVersion`. Later profile edits do not change `GET /api/v1/public/portfolios/resolve` until republish (`INV-05`, `OQ-PUB-03` seam). Unverified custom hosts stay unpublished. |
| `M5` | Resume Studio and PDF export | Phase 9 | `resume`; `ARQ` `render_resume_export_pdf` | `M2` for data; `M3` studio shell for UI | Role-targeted resumes, immutable `ResumeVersion` snapshots, and a PDF artifact download exist. DOCX stays flag-off (`OQ-RES-01`). |
| `M6` | AI suggestion gate | Phase 9 | `ai`; `ARQ` expiry and usage rollup; review UI | `M2`; portfolio and resume targets after `M3` and `M5` | Suggestion create does not write the target field. Only approve and edit-and-approve do. Fabricated metrics never reach `PENDING_REVIEW` (`INV-06`, `INV-07`). |
| `M7` | Admin, audit read, moderation | Phase 9 | `admin`, `audit` query API; admin screens | `M4` so takedown can unpublish a live URL | Platform admin can suspend a public URL with an audit row. Support diagnostics are read-only. Workspace members can read their own audit trail. |
| `M8` | Billing checkout and webhooks | After `OQ-BILL-01` and `OQ-BILL-02` are `Confirmed` | `billing` gateway adapters; `ARQ` `process_billing_webhook`; checkout screens | `M1` | HMAC-verified `Razorpay` and `Stripe` webhooks are idempotent (`API-BILL-01`). Prices come from `billing_plans` rows, not from source constants. |
| `M9` | Custom-domain self-serve | After `OQ-PROD-02` sequences Mode C into the release, with the TLS design in `DOC-P3-04` still governing `OQ-PUB-04` | `publishing` DNS and ACM jobs; Tier 2 allow endpoint; domain wizard UI | `M4` | A domain in `PENDING_DNS` is not routable and triggers no certificate request (`API-DOM-01`). Activation follows the two-tier TLS design. |
| `M10` | Privacy-safe analytics | `Phase-Next` (`FR-ANL-01`) | `analytics`; `ARQ` `aggregate_portfolio_views`; summary screen | `M4` | Cookieless beacons aggregate without profile prose. The studio summary is workspace-scoped. |
| `M11` | B2B organization portal | After `OQ-B2B-04` sequences the portal in, and `OQ-B2B-01`..`OQ-B2B-03` are decided for the behaviors that PR touches | `organization` product flows; `ARQ` `process_bulk_cohort_invites`; `(org)` screens | `M1` | Cohort invite, readiness, and alumni detach preserve the personal workspace. `ORG_ADMIN` cannot patch a student profile. |

`M5` may proceed in parallel with `M3` and `M4` once `M2` and the studio shell route group from the first `M3` story are merged. `M6` profile-targeted suggestions may start after `M2`; suggestion targets that write portfolio or resume overrides wait for `M3` and `M5`. No other pair is a safe parallel: `M4` needs drafts, and `M7` needs a published URL to suspend.

---

## 3. Module, Frontend, and Worker Delivery Map

The worker is not a seventeenth domain. `src/backend/app/worker/tasks.py` holds thin `ARQ` entrypoints that call the owning module facade after the job envelope re-binds `workspace_id` (`DOC-P3-03`). Jobs marked `Deferred` have a named function slot in the Phase 8 registry and no product implementation until the milestone in the last column.

| # | Module | First milestone that creates the package behavior | `ARQ` jobs (`DOC-P3-02` Sec. 2) | `Next.js` screens (`DOC-P6-07`) | Tables (`DOC-P5-06` Sec. 3) |
|---|---|---|---|---|---|
| 1 | `audit` | `M1` write path; `M7` query API | Archive compaction stays `Future` (retention cron is `M7` only as a scheduled no-op hook) | `SCR-STU-08`; org audit route in `M11` | `audit_logs` (1) |
| 2 | `identity` | `M1` | Expired session and token cleanup (`M1`) | `SCR-AUTH-01`..`06`, `SCR-STU-03`, `SCR-STU-10`, `SCR-ADM-05` | 5 |
| 3 | `workspace` | `M1` | `generate_workspace_export`, `execute_workspace_purge` (`M1`) | `SCR-STU-01`, `SCR-STU-04`, `SCR-STU-09` in `M1`. `SCR-STU-05` and `SCR-AUTH-07` stay unlinked while `OQ-WS-04` is `Open` (endpoints return policy denial). | 4 |
| 4 | `organization` | `M1` tables and facade; `M11` portal | `process_bulk_cohort_invites` (`M11`) | `SCR-ORG-01`..`06`, `SCR-AUTH-08` in `M11` | 5 |
| 5 | `authorization` | `M1` | None | Nav uses `GET .../my-permissions` from `M1` | 0 |
| 6 | `billing` | `M1` port and seed rows; `M8` checkout | `process_billing_webhook`, `reconcile_subscriptions` (`M8`) | `SCR-MKT-02` reads plans in `M1`; `SCR-BIL-*` checkout in `M8` | 6 |
| 7 | `media` | `M2` | `validate_and_finalize_media`, `purge_deleted_media` (`M2`) | `SCR-STU-07` | 2 |
| 8 | `templates` | `M3` catalog read; admin publish in `M7` | None | `SCR-MKT-03`, `SCR-MKT-04`, `SCR-PRT-02`, `SCR-ADM-03` | 2 |
| 9 | `profile` | `M2` | `parse_staged_resume_import` behind the `OQ-PROF-02` flag (`M2` staging only) | `SCR-ONB-*`, `SCR-PRF-01`..`13`, `SCR-IMP-01`, `SCR-IMP-02` | 19 |
| 10 | `cms` | `M2` sanitizer; `M3` dashboard and preview | None | `SCR-STU-02`, `SCR-PRT-03`; review comments UI waits for `OQ-WS-04` / `M11` | 1 |
| 11 | `portfolio` | `M3` | None | `SCR-PRT-01`..`07` | 4 |
| 12 | `publishing` | `M4` Mode A/B and anti-hijack guard; `M9` self-serve Mode C | `verify_custom_domain_dns`, `poll_acm_certificate_status` (`M9`); `invalidate_edge_caches` (`M4`) | `SCR-PUB-01`, `SCR-PUB-02`, `SCR-PUB-04`, `SCR-SITE-01`, `SCR-SITE-02` in `M4`; `SCR-PUB-03` and `SCR-PUB-06` in `M9` / when `OQ-PUB-05` is decided | 5 |
| 13 | `resume` | `M5` | `render_resume_export_pdf` (`M5`); DOCX branch stays flag-off | `SCR-RES-01`..`06`; `SCR-RES-07` waits on `OQ-RES-04` | 6 |
| 14 | `ai` | `M6` | `expire_stale_ai_suggestions`, `rollup_ai_usage_metrics` (`M6`) | `SCR-AI-01`..`04` | 3 |
| 15 | `analytics` | `M10` | `aggregate_portfolio_views` (`M10`) | `SCR-PUB-05` | 2 |
| 16 | `admin` | `M7` | None | `SCR-ADM-01`..`04`, `SCR-MKT-06` | 2 |

Table counts sum to **67**. `authorization` owns no table. Health probes stay in `core` (`DOC-P5-06`).

### 3.1 Next.js route groups by milestone

Route groups follow `DOC-P6-01`. Phase 8 creates the folders and a placeholder page in each group. Phase 9 fills them.

| Route group | First screens that become real | Milestone |
|---|---|---|
| `(marketing)` | Landing shell in `M0`; `/pricing` and `/templates` bound to live APIs | `M0` shell; `M1` plans; `M3` template gallery |
| `(auth)` | Register, login, verify, password reset | `M1` |
| `(studio)` | Workspace list, account, then profile, portfolio, publish, resume, media, AI, audit | `M1` then `M2`..`M7` |
| `(public)` | `/_sites/[siteKey]` snapshot renderer | `M4` |
| `(admin)` | Moderation, reserved handles, template admin, support diagnostics | `M7` |
| `(org)` | Folder exists in `M0`; product pages | `M11` |

`proxy.ts` host classification (`APP`, `PATH`, `SUBDOMAIN`, `CUSTOM`, `APEX_REDIRECT`) is scaffolded in `M0` and enforced in `M4`. Until `M4`, public hosts render an explicit unpublished state and do not call workspace APIs.

### 3.2 MVP critical path

```mermaid
flowchart LR
    M0[M0 Foundation] --> M1[M1 Tenancy kernel]
    M1 --> M2[M2 Profile and media]
    M2 --> M3[M3 Drafts and templates]
    M3 --> M4[M4 Publish Mode A and B]
    M2 --> M5[M5 Resume PDF]
    M3 --> M5
    M2 --> M6[M6 AI review gate]
    M3 --> M6
    M5 --> M6
    M4 --> M7[M7 Admin and audit read]
    M1 --> M8[M8 Checkout deferred]
    M4 --> M9[M9 Custom domain deferred]
    M4 --> M10[M10 Analytics deferred]
    M1 --> M11[M11 B2B portal deferred]
```

The MVP launch candidate is `M0` through `M7`. `M5` sits on that path because `DOC-P2-05` Sec. 2 lists deterministic PDF export as MVP. `M8` through `M11` are drawn so their dependency is visible; they are not part of the launch candidate while Section 4 entry conditions are unmet.

---

## 4. Intentionally Deferred Work

Deferred does not mean "schema omitted". It means the product behavior stays behind the existing flag, policy, or empty facade until the named question is `Confirmed`.

| Deferred capability | Why it waits | Seam that lands earlier | Entry condition to start |
|---|---|---|---|
| Commercial checkout, plan caps, watermarks, AI credit prices | `OQ-BILL-01`, `OQ-BILL-02` | `M1` `EntitlementServicePort` and seed `plan_entitlements` rows (`ADR-011`) | Both questions `Confirmed`. Then `M8`. |
| Self-serve custom-domain wizard and ACM issuance | `OQ-PROD-02` release cut; TLS operations detail remains `OQ-PUB-04` with the `DOC-P3-04` design as the governing proposal | `M4` stores `custom_domains` and fails closed for unverified hosts (`API-DOM-01`) | `OQ-PROD-02` sequences Mode C in. Implement `DOC-P3-04`; do not invent a third TLS design inside `M9`. |
| B2B cohort portal, bulk invite, readiness, alumni UX | `OQ-B2B-04` (`FR-ORG-01` is the MVP seam, `FR-ORG-02`..`04` are `Phase-Next`) | `M1` organization tables and a create path that returns policy denial (`DOC-P6-01` Sec. 3.4) | `OQ-B2B-04` sequences the portal in. Each story still stops where `OQ-B2B-01`, `OQ-B2B-02`, or `OQ-B2B-03` is undecided. |
| Portfolio analytics UI and beacon rollup | `FR-ANL-01` is `Phase-Next` in `DOC-P2-05` | None in MVP. Partitioned tables arrive with `M10`, not as empty MVP tables, so retention jobs are not half-built. | Phase 9 MVP complete, then `M10`. |
| Extra OAuth and SAML/SSO providers | `OQ-WS-01` | `M1` email + password and the `/api/v1/auth/oauth/{provider}` adapter slot, provider list empty | Engineering Lead confirms the provider set. |
| Multiple personal workspaces | `OQ-WS-02` | `POST /api/v1/workspaces` exists and is policy-gated | Question `Confirmed`. |
| Multiple profiles per workspace | `OQ-WS-03` | Partial unique primary profile; `/profiles` route gated | Question `Confirmed`. |
| Collaborators, reviewers, review-comment UI | `OQ-WS-04` | Tables and endpoints exist; personal workspaces stay single-owner | Question `Confirmed`. Coach review with B2B also waits on `OQ-B2B-02`. |
| Reviewed PDF/DOCX profile import as a shipped onboarding step | `OQ-PROF-02` | `M2` staging rows and commit endpoint, flag off, tests prove no auto-commit | Question `Confirmed`, then enable the flag. The endpoint ships dark. |
| DOCX resume export and hosted web resume | `OQ-RES-01` | `export_format` enum accepts `DOCX` only when the enabled-format list includes it. Default list is `PDF`. | Question `Confirmed`. |
| Resume layout count and template count | `OQ-RES-02`, `OQ-TPL-01` | Seed catalog from `DOC-P4-06` Sec. 4 is data, not a decision that the count is final | Questions `Confirmed` before any PR describes the seed set as the launch set. |
| AI JD tailoring | `OQ-RES-04` | Capability key `AI_TAILOR_RESUME_TO_ROLE` stays disabled (`DOC-P4-06` Sec. 4) | Question `Confirmed`. |
| AI capability list, numeric quotas, suggestion TTL | `OQ-AI-02`, `OQ-AI-03`, `OQ-AI-04` | `M6` implements the four proposed capabilities as the flag-on set and reads caps and TTL from configuration | Each question `Confirmed` before changing the default set, cap, or TTL. |
| Shared or password links | `OQ-PUB-05` | Tables exist in the publishing migration; routes return policy denial | Question `Confirmed`. |
| Public directory search | `OQ-PROD-03` | Per-portfolio `robots_index` only | Question `Confirmed`. Default remains direct-link plus the per-portfolio toggle. |
| Locales beyond an English UI shell | `OQ-PROD-04` | UTF-8 fields and ISO `YYYY-MM` dates | Question `Confirmed`. |
| Transactional email vendor | `OQ-TECH-05` | `EmailDeliveryPort`. Local dev writes the message to the worker log and does not call a provider. | Question `Confirmed` before any cloud email adapter. |
| Third-party APM | `OQ-TECH-06` | `M0` wires OpenTelemetry and redacted JSON logs as specified in `DOC-P3-06` | Question `Confirmed` before adding a vendor exporter other than OTLP. |
| Brand domain and visual brand | `OQ-PROD-01`, `OQ-UX-01` | `{platform-domain}` and semantic token names | Questions `Confirmed` before production DNS or a locked color palette. |
| Component library, default density, decorative motion | `OQ-UX-02`, `OQ-UX-03`, `OQ-UX-04` | Behavior contracts in `DOC-P6-02` | Questions `Confirmed` before adding the library, a forced default, or decorative motion. |
| Institutional co-branded domains | `OQ-B2B-03` | No route | Question `Confirmed`. |
| Privacy regime text, erasure grace days, abuse automation, SLO numbers | `OQ-OPS-01`..`OQ-OPS-04` | Export, two-phase deletion, and manual moderation ship with configurable grace (`DOC-P4-06` Sec. 3) | Questions `Confirmed` before legal copy, a fixed grace, automated scanners, or a contractual SLO. |

Work that is `Future` in `DOC-P2-05` and has no milestone here stays out of Phase 8 and Phase 9: platform-wide directory, HRIS/LMS integrations, and multi-currency enterprise PO automation.

---

## 5. What Phase 8 Must Not Pull Forward

Phase 8 (`M0`) creates the skeleton in `DOC-P7-02` and the checklist in `DOC-P7-05` Sec. 5. It does not:

- Add `Alembic` revisions that create the 67 product tables. Those revisions start in `M1` and follow the module order, so each migration PR matches the module that owns the tables (`DOC-P4-01`).
- Register product `ARQ` cron jobs that mutate data. The worker process must boot and execute a no-op health task.
- Render career data, call a live LLM, or call `Razorpay` or `Stripe`.
- Add a component library (`OQ-UX-02`) or a production email provider (`OQ-TECH-05`).
