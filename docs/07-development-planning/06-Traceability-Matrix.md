# Phase 7: Traceability Matrix

**Document ID:** `DOC-P7-06`  
**Phase:** Phase 7 - Development and Implementation Planning  
**Status:** `Proposed` (Submitted for Phase 7 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** Phase 2 through Phase 6 indexes, [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md)

---

## 1. Purpose

This matrix ties every Phase 7 plan item to the design it implements. It is the checklist a reviewer uses to see that the backlog did not invent scope and did not close an open question.

Plan documents:

| Plan id | File | Implements |
|---|---|---|
| `DOC-P7-01` | `01-Implementation-Roadmap-and-Milestones.md` | Delivery roadmap Phase 9 order; `DOC-P3-02` DAG; `DOC-P2-05` Sec. 2 release phasing |
| `DOC-P7-02` | `02-Monorepo-and-Package-Layout.md` | `DOC-P3-02` Sec. 4-5; `DOC-P6-01` route tree; `ADR-007`, `ADR-008` |
| `DOC-P7-03` | `03-Epics-and-User-Stories-Backlog.md` | `FR-*` in `DOC-P2-01`; `UJ-*` in `DOC-P2-02`; `SCR-*` in `DOC-P6-07`; endpoints in `DOC-P5-06` |
| `DOC-P7-04` | `04-Test-Strategy-and-Verification-Plan.md` | `DOC-P5-06` Sec. 5; `DB-ISO-*` in `DOC-P4-03`; `UI-*` in `DOC-P6-07` Sec. 7; Definition of Done Sec. 2.3 |
| `DOC-P7-05` | `05-Engineering-Workflow-and-Phase-8-Checklist.md` | [`04-Working-Model-and-Definition-of-Done.md`](../00-project-management/04-Working-Model-and-Definition-of-Done.md); `DOC-P3-06` Sec. 2 CI; `DOC-P4-06` Sec. 1 migrations |

---

## 2. Milestone Traceability

| Milestone | Epics and stories | Modules | Primary requirements | Design docs | ADRs | Screens |
|---|---|---|---|---|---|---|
| `M0` | `E0`, `STY-M0-01`..`06` | All packages empty; `core` health | `NFR-OBS-02`, `NFR-REL-02` | `DOC-P3-02`, `DOC-P3-06`, `DOC-P6-01`, `DOC-P4-06` | `ADR-001`, `ADR-007`, `ADR-008` | Shells only |
| `M1` | `E1`, `STY-M1-01`..`07` | `audit`, `identity`, `authorization`, `workspace`, `organization` seam, `billing` seam | `FR-IDN-01`..`04`, `FR-AUTHZ-01`, `FR-AUTHZ-02`, `FR-WS-01`, `FR-WS-03`, `FR-ORG-01`, `FR-BILL-01`, `FR-AUD-01` | `DOC-P5-02`, `DOC-P4-03`, `DOC-P2-03`, `DOC-P6-01` | `ADR-003`, `ADR-011` | `SCR-AUTH-*`, `SCR-STU-01`, `SCR-STU-03`, `SCR-STU-09`, `SCR-STU-10`, `SCR-MKT-02` |
| `M2` | `E2`, `STY-M2-01`..`05` | `profile`, `media`, `cms` sanitizer | `FR-PROF-01`..`05`, `FR-MED-01`, `FR-MED-02`, `FR-CMS-02` | `DOC-P5-03`, `DOC-P5-05`, `DOC-P4-02` Sec. 4, `DOC-P4-04`, `DOC-P6-03` | `ADR-004`, `ADR-005` | `SCR-PRF-*`, `SCR-ONB-*`, `SCR-IMP-*`, `SCR-STU-07` |
| `M3` | `E3`, `STY-M3-01`..`06` | `templates`, `portfolio`, `cms` | `FR-TPL-01`..`03`, `FR-PORT-01`..`04`, `FR-CMS-01`, `FR-CMS-03` | `DOC-P5-03`, `DOC-P6-02`, `DOC-P6-05` | `ADR-004` | `SCR-MKT-03`, `SCR-MKT-04`, `SCR-PRT-*`, `SCR-STU-02` |
| `M4` | `E4`, `STY-M4-01`..`05` | `publishing` | `FR-PUB-01`..`04`, `NFR-SEO-01`, `NFR-PERF-01` | `DOC-P5-04`, `DOC-P3-04`, `DOC-P6-05` | `ADR-006`, `ADR-009` | `SCR-PUB-01`, `SCR-PUB-02`, `SCR-PUB-04`, `SCR-SITE-01`, `SCR-SITE-02` |
| `M5` | `E5`, `STY-M5-01`..`03` | `resume` | `FR-RES-01`..`04` | `DOC-P5-03`, `DOC-P6-06` | `ADR-004`, `ADR-008` | `SCR-RES-01`..`06` |
| `M6` | `E6`, `STY-M6-01`..`05` | `ai` | `FR-AI-01`..`03`, `FR-AI-05` | `DOC-P5-05`, `DOC-P3-05`, `DOC-P6-04` | `ADR-005`, `ADR-010` | `SCR-AI-01`..`04` |
| `M7` | `E7`, `STY-M7-01`..`04` | `admin`, `audit` read | `FR-ADM-01`..`03`, `FR-AUD-01` | `DOC-P5-05`, `DOC-P6-07` | `ADR-003` | `SCR-ADM-01`..`04`, `SCR-MKT-06`, `SCR-STU-08` |
| `M8` | `E8`, `STY-M8-01`..`02` | `billing` | `FR-BILL-02` | `DOC-P5-05`, `DOC-P3-05`, `DOC-P6-06` | `ADR-011` | `SCR-BIL-01`..`05` |
| `M9` | `E9`, `STY-M9-01` | `publishing` | `FR-PUB-04` | `DOC-P3-04`, `DOC-P5-04`, `DOC-P6-05` | `ADR-006`, `ADR-009` | `SCR-PUB-03` |
| `M10` | `E10`, `STY-M10-01` | `analytics` | `FR-ANL-01` | `DOC-P5-04`, `DOC-P4-06` Sec. 2 | `ADR-003` | `SCR-PUB-05` |
| `M11` | `E11`, `STY-M11-01`..`02` | `organization` | `FR-ORG-02`..`04` | `DOC-P5-02`, `DOC-P6-06`, `DOC-P2-03` | `ADR-003` | `SCR-ORG-01`..`06`, `SCR-AUTH-08` |

Journeys on the MVP path: `UJ-01` (`M1`, `M2`), `UJ-02` with import flag off (`M2`), `UJ-03` (`M6`), `UJ-04` (`M3`), `UJ-05` Mode A and Mode B (`M4`), `UJ-06` except JD tailoring (`M5`), `UJ-07` through profile growth, template switch, and Mode A/B (`M2`..`M5`), `UJ-10` manual takedown (`M7`). `UJ-05` custom-domain verification and the `UJ-07` custom-domain step wait for `M9`. `UJ-08` and `UJ-09` wait for `M11` and for `OQ-WS-04` where the journey needs a reviewer role.

---

## 3. ADR Coverage

| ADR | Status in the register's companion log | Where the plan enforces it |
|---|---|---|
| `ADR-001` | `Confirmed` modular monolith | 16 packages, DAG lint, one table owner per module (`DOC-P7-02`) |
| `ADR-002` | `Confirmed` greenfield | No legacy CMS import story exists |
| `ADR-003` | `Confirmed` workspace boundary | `M1` RLS and `API-ISO-*` on every later tenant route |
| `ADR-004` | `Confirmed` profile versus portfolio versus resume | Separate stories `M2`, `M3`, `M5`; overrides do not write the profile unless promote is called |
| `ADR-005` | `Confirmed` AI approval and no fabrication | `M6` only path that writes AI text, and only on approve |
| `ADR-006` | `Confirmed` three URL modes | `M4` implements A and B and fail-closes C; `M9` is the self-serve wizard |
| `ADR-007` | `Confirmed` Next.js + FastAPI | Generated SDK, frontend denylist |
| `ADR-008` | `Confirmed` PostgreSQL, SQLAlchemy, Alembic, Redis, ARQ | Compose images, single migration tree, worker tasks |
| `ADR-009` | `Confirmed` AWS | Dockerfiles in `M0`; ECS, ECR, and Terraform stay Phase 12. Two-tier TLS remains the `M9` design source. |
| `ADR-010` | `Confirmed` OpenAI primary, Anthropic fallback | Adapters exist only inside `modules/ai`; tests use the port |
| `ADR-011` | `Confirmed` Razorpay + Stripe | Adapters exist only inside `modules/billing`; checkout waits for `M8` |

No ADR is added or superseded in Phase 7.

---

## 4. Open Questions Carried Forward

Phase 7 changes **zero** statuses in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md).

Counted at authoring time against that file: **44** `Open`, **6** `Confirmed` (`OQ-TECH-01`..`04`, `OQ-AI-01`, `OQ-BILL-03`), **4** `Superseded by ADR-002` (`OQ-CMS-01`..`04`). Total registered items: **54**. `OQ-UX-01`..`OQ-UX-04` remain `Open`.

| Open ids | Milestone that must not decide them | What the plan does instead |
|---|---|---|
| `OQ-PROD-01` | All | `{platform-domain}` parameter. No production DNS in `M0`..`M7`. |
| `OQ-PROD-02` | `M8`..`M11` scheduling | MVP path is `M0`..`M7`, labeled `Proposed`. Mode C wizard and B2B portal stay deferred. |
| `OQ-PROD-03` | `M4` | `robots_index` per portfolio. No directory. |
| `OQ-PROD-04` | `M0` UI copy | English shell, UTF-8 data, ISO year-month dates. |
| `OQ-WS-01` | `M1` | Email and password ship. OAuth slot returns unavailable. |
| `OQ-WS-02` | `M1` | Second personal workspace is policy-denied. |
| `OQ-WS-03` | `M1`, `M2` | One primary profile shell. Extra profile route stays gated. |
| `OQ-WS-04` | `M1` | Collaborator UI and review comments are not in `M1`..`M7`. |
| `OQ-TPL-01` | `M3` | Seed catalog is data. Copy must not call it the final count. |
| `OQ-TPL-02` | `M3` | First-party RSC seam from `DOC-P3-02` Sec. 7. Question stays `Open`. |
| `OQ-TPL-03` | `M3` | Editor writes only schema-declared tokens. |
| `OQ-TPL-04` | `M4`, `M7` | Published snapshots store `template_version_id`. No auto-upgrade. |
| `OQ-PROF-01` | `M2` | Implement the `DOC-P4-02` columns. Do not mark the field list `Confirmed`. |
| `OQ-PROF-02` | `M2` | Staging flag defaults off. No auto-commit. |
| `OQ-PROF-03` | `M3` | Override and explicit promote are separate calls. |
| `OQ-PROF-04` | `M2` | Store `RichTextDocV1` as specified in `DOC-P4-04`. Question stays `Open`. |
| `OQ-RES-01` | `M5` | Enabled format list defaults to PDF. DOCX rejected. |
| `OQ-RES-02` | `M3`, `M5` | Resume seeds are data. Count stays `Open`. |
| `OQ-RES-03` | `M5` | Versions store `ResumeSnapshotV1`. Question stays `Open`. |
| `OQ-RES-04` | `M6` | `AI_TAILOR_RESUME_TO_ROLE` disabled. `SCR-RES-07` not built. |
| `OQ-AI-02` | `M6` | Four proposed capabilities flag-on. List is configuration. |
| `OQ-AI-03` | `M6` | Caps read from configuration. No commercial number in code. |
| `OQ-AI-04` | `M6` | `expires_at` read from configuration. |
| `OQ-PUB-01` | `M3` | Entitlement port checked. Cap lives in seed rows, not in `portfolio` code. |
| `OQ-PUB-02` | `M4` | Reserved-handle seed from `DOC-P4-06`. Character rules follow that spec and stay configurable. |
| `OQ-PUB-03` | `M4` | Resolve reads `PublishedVersion` only. |
| `OQ-PUB-04` | `M9` | `M4` fail-closes unverified hosts. `M9` follows `DOC-P3-04` or stops if the question is still `Open`. |
| `OQ-PUB-05` | `M4` | Shared-link routes unmounted. |
| `OQ-B2B-01` | `M11` | Personal workspace is not deleted by organization code in `M1`. Detach behavior waits. |
| `OQ-B2B-02` | `M11` | Bulk invite does not ship inside `STY-M11-01` if this is still `Open`. |
| `OQ-B2B-03` | None on the MVP path | No institutional domain story. |
| `OQ-B2B-04` | `M1`, `M11` | Organization create returns policy denial until this sequences the portal. |
| `OQ-BILL-01` | `M1`, `M8` | No prices or caps in Python. Checkout unmounted until `Confirmed`. |
| `OQ-BILL-02` | `M8`, `M11` | No B2B price model. |
| `OQ-TECH-05` | `M0`, `M1` | Log email adapter only. |
| `OQ-TECH-06` | `M0` | OpenTelemetry and JSON logs. No third-party APM. |
| `OQ-OPS-01` | `M1` | Export and erasure flows exist. Legal regime text is not written as final. |
| `OQ-OPS-02` | `M1` | Grace window is configuration (`DOC-P4-06`). Public unpublish target stays the specified `< 5 min` behavior from that doc, without claiming the SLA question is closed. |
| `OQ-OPS-03` | `M7` | Manual moderation only. No automated scanner. |
| `OQ-OPS-04` | Phase 12 | No SLO commitment is added. |
| `OQ-UX-01` | `M0`, `M3` | Semantic token names. No locked brand palette. |
| `OQ-UX-02` | `M0` | No component library. |
| `OQ-UX-03` | `M0` | Both color modes remain available. No forced first-run default beyond what the browser already does. |
| `OQ-UX-04` | `M3` templates | `prefers-reduced-motion` honored. No decorative motion. |

`OQ-AI-01`, `OQ-BILL-03`, and `OQ-TECH-01`..`OQ-TECH-04` are already `Confirmed` and are the reason the plan names FastAPI, Next.js, PostgreSQL, Redis, ARQ, AWS, OpenAI, Anthropic, Razorpay, and Stripe. Phase 7 does not re-open them.

---

## 5. Requirement Families Not Given Their Own Story

These `FR-*` families are covered inside the stories above rather than as extra epics:

| Family | Covered by |
|---|---|
| `FR-AUTHZ-03` collaborator roles | Deferred with `OQ-WS-04`. Not an MVP story. |
| `FR-WS-02` switcher | `STY-M1-07` lists workspaces the user belongs to. Creating extra personal workspaces stays denied. |
| `FR-PORT-04` SEO and visibility | `STY-M4-03` and `SCR-PUB-04` |
| `FR-PUB-05` shared links | Deferred with `OQ-PUB-05` |
| `FR-AI-04` JD tailoring | Deferred with `OQ-RES-04` |
| `NFR-SEC-*` | Isolation suites in `DOC-P7-04` plus `M1` session and CSRF stories |
| `NFR-PRIV-*` | `STY-M1-03` export and deletion request. Permanent purge job uses the `DOC-P4-06` cascade. |
| `NFR-A11Y-*` | Per-PR control names; full audit is Phase 10 `UI-A11Y-01` |
| `NFR-PERF-*` | Cache tags in `STY-M4-04`; load test is Phase 10 |

---

## 6. Screen Disposition

Screens not repeated in Section 2 are placed here so each `SCR-*` in `DOC-P6-07` has one home.

| Screens | Home |
|---|---|
| `SCR-MKT-01`, `SCR-MKT-05` | `M0` static placeholders. Final brand and legal copy wait on `OQ-PROD-01` and `OQ-OPS-01`. |
| `SCR-MKT-06` | `STY-M7-01` |
| `SCR-STU-04` | `STY-M1-03` |
| `SCR-STU-05`, `SCR-STU-06`, `SCR-AUTH-07` | Routes deny while `OQ-WS-04` is `Open`. Org review UI is `M11` if `OQ-B2B-02` allows it. |
| `SCR-AUTH-08` | `M11` |
| `SCR-PUB-03` | `M9` (`STY-M9-01`) |
| `SCR-PUB-05` | `M10` |
| `SCR-PUB-06`, `SCR-SITE-03` | Unmounted while `OQ-PUB-05` is `Open` |
| `SCR-RES-07` | Not built while `OQ-RES-04` is `Open` |
| `SCR-BIL-01`..`05` | Plan list data is available from `M1` seed rows on `SCR-MKT-02`. Checkout and portal screens are `M8`. |
| `SCR-ADM-05` | Step-up sheet ships with `STY-M1-02` |

---

## 7. Review Assertion

A Phase 7 review can confirm the following without reading the later code, because no later code exists yet:

1. Every one of the 16 modules appears in `DOC-P7-01` Sec. 3 with a first milestone, a worker job disposition, and a table count that sums to 67.
2. Every `SCR-*` row in `DOC-P6-07` is named on a story in Section 2 or placed in Section 6.
3. Every `API-*` and `DB-ISO-*` id from Phase 4 and Phase 5 is assigned to a milestone in `DOC-P7-04` Sec. 3.
4. The open-question register diff for this phase, if any, is a cross-link only. No status cell changes.
