# Phase 6: UI/UX, Design System, and Next.js Frontend Specification

**Status:** `In Review (Pending Phase 6 Engineering Lead Gate Approval)`  
**Prerequisites:** Phase 0, Phase 2, Phase 3, and Phase 4 merged on `main`; Phase 1 closed (`ADR-002` Greenfield Baseline); Phase 5 API contracts authored (`DOC-P5-01`..`DOC-P5-06`, in gate review); Application stack confirmed (`ADR-007`..`ADR-011`)  
**Last Updated:** 2026-12-20

---

## 1. Purpose

Phase 6 translates the Product Requirements (`DOC-P2-01`..`DOC-P2-05`), System Architecture (`DOC-P3-01`..`DOC-P3-06`), Database Design (`DOC-P4-01`..`DOC-P4-06`), and API contracts (`DOC-P5-01`..`DOC-P5-06`) into an implementation-grade **UI/UX, Design System, and `Next.js` App Router specification** for the Workspace Studio and public portfolio renderer:

- **App Router information architecture (`ADR-007`):** Host-separated route groups for marketing, authentication, Workspace Studio, B2B organization console, platform admin, and the cookie-free public portfolio renderer (`Mode A`, `Mode B`, `Mode C`).
- **Accessible design system (`NFR-A11Y-01`):** Semantic studio tokens, `ThemeTokensPayloadV1` portfolio tokens, component behavior contracts, and a WCAG 2.1 AA checklist. Brand values, the component-library binding, the default studio appearance, and decorative motion stay `Open` (`OQ-UX-01`..`OQ-UX-04`).
- **Authoring journeys:** Staging-first onboarding and resume import (`UJ-01`, `UJ-02`), the 18-section `ProfessionalProfile` editor, the `AISuggestion` human-approval diff (`UJ-03`), Portfolio Studio with lossless `TemplateVersion` switching (`UJ-04`), the 3-mode publishing and custom-domain DNS wizard (`UJ-05`), Resume Studio (`UJ-06`), the B2B cohort console (`UJ-08`, `UJ-09`), and `Razorpay` / `Stripe` checkout (`ADR-011`).
- **Screen-to-endpoint traceability:** Every screen maps to a Phase 5 `operationId`, an RBAC permission, and the governing `FR-*` / `UJ-*` / `OQ-*` identifiers.

This suite replaces the Phase 0 placeholder list in this directory. The original topics are covered as follows: information architecture and navigation in `DOC-P6-01`; profile, portfolio, and resume editors in `DOC-P6-03`, `DOC-P6-05`, and `DOC-P6-06`; AI suggestion review in `DOC-P6-04`; starter templates, tokens, and accessibility in `DOC-P6-02` and `DOC-P6-05`.

---

## 2. Phase 6 Deliverable Index

| Document | ID | Scope Summary | Status |
|---|---|---|---|
| [`01-Nextjs-Information-Architecture-and-Navigation.md`](01-Nextjs-Information-Architecture-and-Navigation.md) | `DOC-P6-01` | Host split, `Next.js` App Router route groups, studio and org navigation, workspace switcher, step-up and concurrency chrome, responsive shells. | `Proposed` (In Gate Review) |
| [`02-Design-System-Tokens-and-Accessible-Components.md`](02-Design-System-Tokens-and-Accessible-Components.md) | `DOC-P6-02` | Studio semantic tokens, `ThemeTokensPayloadV1` binding, breakpoints, component state contracts, WCAG 2.1 AA checklist, and open `OQ-UX-*` seams. | `Proposed` (In Gate Review) |
| [`03-Onboarding-Import-and-Profile-Editor.md`](03-Onboarding-Import-and-Profile-Editor.md) | `DOC-P6-03` | Guided onboarding (`UJ-01`), staging-first PDF/DOCX import (`UJ-02`, `OQ-PROF-02`), and the 18-section `ProfessionalProfile` editor with reorder, media, and completeness. | `Proposed` (In Gate Review) |
| [`04-AI-Suggestion-Review-UX.md`](04-AI-Suggestion-Review-UX.md) | `DOC-P6-04` | `Existing` vs `Suggested` diff, `Reject` / `Edit + Approve` / `Approve`, coaching-note isolation, SSE progress, quota and fabrication failure states (`ADR-005`). | `Proposed` (In Gate Review) |
| [`05-Portfolio-Studio-Publishing-and-Public-SEO.md`](05-Portfolio-Studio-Publishing-and-Public-SEO.md) | `DOC-P6-05` | Portfolio Studio, lossless `TemplateVersion` switch, publish/republish/rollback, 3-mode slug and custom-domain DNS wizard, public SEO/OG/JSON-LD. | `Proposed` (In Gate Review) |
| [`06-Resume-Studio-B2B-Cohort-and-Billing-UX.md`](06-Resume-Studio-B2B-Cohort-and-Billing-UX.md) | `DOC-P6-06` | Resume Studio curation, versions, and exports; B2B cohort console and alumni detach; `Razorpay` and `Stripe` checkout return flows. | `Proposed` (In Gate Review) |
| [`07-Screen-to-Endpoint-Traceability.md`](07-Screen-to-Endpoint-Traceability.md) | `DOC-P6-07` | Screen catalog (`SCR-*`) mapped to `operationId`, RBAC, `FR-*`, `UJ-*`, and `OQ-*`, plus the Phase 8-10 frontend verification matrix. | `Proposed` (In Gate Review) |

---

## 3. Epistemic and Phase Gate Guardrails Observed

1. **Zero Application Code (`Verified`):** No files were added or modified in `src/`, `tests/`, `infrastructure/`, or `scripts/`. `Next.js` routes, components, and the generated OpenAPI client remain gated until **Phase 8 (`Engineering Foundation & Setup`)** after Phases 5-7 design gates are approved.
2. **Zero Silent Open-Question Closures (`Verified`):** Every previously `Open` item in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) stays `Open`. Phase 6 adds `OQ-UX-01`..`OQ-UX-04` as `Open` design-system seams (`DOC-P6-02` Sec. 2) and does not confirm template counts (`OQ-TPL-01`), customization depth (`OQ-TPL-03`), resume layout counts (`OQ-RES-02`), locales (`OQ-PROD-04`), or commercial tiers (`OQ-BILL-01`, `OQ-BILL-02`).
3. **Zero Commercial Paywall Hardcoding (`Confirmed` via `ADR-011`):** Plan comparison and checkout render row-driven `plan_entitlements`. The UI never embeds free-versus-paid limits.
4. **Phase 7 Not Started (`Verified`):** `docs/07-development-planning/` is unchanged. This phase specifies screens and interaction contracts only.

---

## 4. Confirmed UX Invariants the Screens Must Enforce

| Invariant | What the Interface Does | Source |
|---|---|---|
| `INV-01` | Every studio mutation carries the server-resolved `workspace_id` from the route. The client never treats a user-typed workspace id as authority. | `ADR-003` |
| `INV-04` | Template and resume-layout switches remap section slots and keep profile rows, item selections, and compatible overrides. | `ADR-004`, `DOC-P5-03` Sec. 4.2 |
| `INV-05` | Draft edits and AI suggestions stay off public URLs until an explicit `Publish` or `Republish`. | `ADR-006` |
| `INV-06` | AI output is a suggestion until `Approve` or `Edit + Approve`. `Reject` and navigation away leave saved text unchanged. | `ADR-005` |
| `INV-07` | Empty or thin facts never produce a fabricated career history. Coaching tips render outside the save target. | `ADR-005` |
| `ADR-007` | The browser and `Next.js` call `FastAPI` only through the typed OpenAPI client. Public renders strip cookies. | `DOC-P5-01` Sec. 4.2 |

---

## 5. Phase 6 Gate Exit Checklist (Engineering Lead Sign-Off)

Before advancing to **Phase 7: Development Planning and Backlog** (`docs/07-development-planning/`) and prior to Phase 8 `Next.js` scaffolding:

- [ ] Review and approve Phase 6 UI/UX specifications (`01` through `07`) in this directory.
- [ ] Review open design-system seams `OQ-UX-01`..`OQ-UX-04` in [`02-Design-System-Tokens-and-Accessible-Components.md`](02-Design-System-Tokens-and-Accessible-Components.md#2-open-ux-questions-zero-silent-closures) and the screen seams in [`07-Screen-to-Endpoint-Traceability.md`](07-Screen-to-Endpoint-Traceability.md#4-open-question-seams-preserved-by-the-ui).
- [ ] Confirm that starter template count (`OQ-TPL-01`), theme-customization depth (`OQ-TPL-03`), and resume layout count (`OQ-RES-02`) remain `Open` while the slot and token contracts are approved.
- [ ] Merge the approved Phase 6 pull request to `main`.
