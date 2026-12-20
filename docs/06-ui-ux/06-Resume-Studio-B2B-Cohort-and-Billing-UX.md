# Phase 6: Resume Studio, B2B Cohort Console, and Billing Checkout UX

**Document ID:** `DOC-P6-06`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-004`, `ADR-011`; Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`03-Profile-Template-Portfolio-and-Resume-APIs.md`](../05-api-design/03-Profile-Template-Portfolio-and-Resume-APIs.md), [`02-Auth-Workspace-and-Organization-APIs.md`](../05-api-design/02-Auth-Workspace-and-Organization-APIs.md), [`05-AI-Media-Billing-and-Admin-APIs.md`](../05-api-design/05-AI-Media-Billing-and-Admin-APIs.md)

---

## 1. Purpose

This document specifies three studio surfaces that share the shell in `DOC-P6-01`:

1. **Resume Studio** (`UJ-06`): role-targeted curation, ATS layout switching, immutable versions, and async export.
2. **B2B cohort console** (`UJ-08`, `UJ-09`): organization roster, readiness, reviewer feedback, and alumni detach.
3. **Checkout** (`ADR-011`): plan catalog and `Razorpay` or `Stripe` handoff without hardcoded prices.

`OQ-RES-01`..`OQ-RES-04`, `OQ-B2B-01`..`OQ-B2B-04`, and `OQ-BILL-01`..`OQ-BILL-02` stay `Open`.

---

## 2. Resume Studio

### 2.1 List and Create (`SCR-RES-01`)

`GET .../resumes` lists role labels, layout name, and the latest `ResumeVersion` label when one exists. "New resume" collects a target role label (for example "Senior product analyst") and creates the row with `POST .../resumes` plus `Idempotency-Key`. The list does not cap itself. If the API returns an entitlement denial, the button links to billing (`OQ-BILL-01`).

A resume is not a portfolio export. The empty state says "Choose items from your profile for this role."

### 2.2 Canvas (`SCR-RES-02`)

The canvas has three zones: section order, item picker, and a single-column preview from `GET .../resumes/{id}/preview`. The preview is labeled "Draft resume" and uses an ATS-oriented layout: one column, real text, no skill bars, no text inside images (`FR-RES-02`, `OQ-RES-02`).

| Zone | Behavior | API |
|---|---|---|
| Layout | Picker of `template_kind = RESUME` versions. "Change layout" uses the same confirmation pattern as portfolio template switch. | `POST .../switch-layout` with `If-Match` |
| Sections | Reorder. Student-oriented and professional-oriented orders are both valid starting points the user can change. | `PUT .../sections` |
| Items | Check profile entities. For experiences and projects, expand highlights and toggle `selected_highlight_ids`. | `PUT .../sections/{id}/items` |
| Overrides | Same two choices as portfolios: keep on this resume, or update the profile (`OQ-PROF-03`). | `resume_copy_overrides` endpoints |
| AI | "Improve" on a resume override opens `SCR-AI-02`. Job-description tailoring is a separate paste field shown only when `AI_TAILOR_RESUME_TO_ROLE` is enabled (`OQ-RES-04`, `DOC-P6-04` Sec. 8). | `POST .../ai/suggestions` |

Switching layout remaps slots and reports preserved selections. It does not delete profile rows or historical `ResumeVersion` snapshots (`INV-04`).

### 2.3 Versions (`SCR-RES-05`, `OQ-RES-03`)

"Save version" asks for a label (for example "v1 - Acme application"). `POST .../versions` with `Idempotency-Key` freezes a `ResumeSnapshotV1`. The history list shows label, time, and layout semver.

| Action | Result |
|---|---|
| Open version | Read-only render of that snapshot. |
| Restore to draft | Confirm: "Replace the current draft configuration with this version. Saved versions stay in history." `POST .../restore-to-draft`. |
| Profile edited later | History rows do not change. The draft preview may show newer profile text where no override or snapshot applies. The version view keeps the frozen text. |

`OQ-RES-03` stays `Open`. The screen implements the immutable snapshot baseline the API already exposes. It does not offer a "live-linked version" mode.

### 2.4 Export (`SCR-RES-06`, `OQ-RES-01`)

The export menu lists formats the entitlement and the API accept. The Phase 5 contract includes `PDF` and `DOCX`. A format omitted from the enabled list is hidden (`OQ-RES-01`).

1. The user exports a saved version, not an unsaved dirty draft. If the draft is dirty, the button says "Save a version to export."
2. `POST .../versions/{vid}/exports` with `export_format` and `Idempotency-Key` returns an artifact in a queued state.
3. The panel polls `GET` the artifact. Live region: "Preparing PDF" then "PDF ready" or the safe error.
4. Download uses the presigned GET URL from `.../exports/{eid}/download`. The file is private. The UI does not place the file on a public portfolio URL.
5. Pending AI suggestions are called out before export the same way publish calls them out. Export uses the saved version body, which cannot contain unapproved suggestion text because suggestions never write the version until approve (`INV-06`).

---

## 3. B2B Cohort Console (`UJ-08`)

The org shell is specified in `DOC-P6-01` Sec. 3.4. This section defines the screens. While `OQ-B2B-04` is `Open`, an empty organization list hides the nav entry and the routes still return the API's policy response if opened directly.

### 3.1 Organization Home (`SCR-ORG-01`)

`GET /api/v1/organizations` and `GET /api/v1/organizations/{id}`. Shows name, the caller's org role, cohort count, and links to members, cohorts, billing, and audit. Create and rename call `POST` and `PATCH` when `org:manage` is granted.

`ORG_ADMIN` copy on the home page states the boundary: "You can invite people and see readiness. You cannot edit their profile, portfolio, or resume."

### 3.2 Cohorts and Roster (`SCR-ORG-02`, `SCR-ORG-03`)

| Screen | Actions | API |
|---|---|---|
| Cohort list | Create cohort (name, for example "Class of 2027 - Computer Science & Design") | `POST .../cohorts` |
| Cohort detail | Placement table: display name, readiness chips, published URL if any, review status | `GET .../placements`, `GET .../readiness-summary` |
| Invitations | Single invite and bulk paste of emails. Bulk is enabled when `POST .../invitations/bulk` succeeds. SSO setup is not a custom form in this spec (`OQ-WS-01`). | `POST .../invitations` |
| Member row | Role display. No "Edit their experience" action. | `GET/PATCH .../members` for org role only |

Readiness chips (`SCR-ORG-04`) use the summary payload: profile completeness, portfolio published, resume version saved. Percentages render only from that payload. The table does not embed canonical experience text.

### 3.3 Invitation Accept (`SCR-AUTH-08`)

The accept page shows the organization name, the cohort, and a consent statement: joining links the person's workspace for readiness review and does not transfer ownership of the profile (`OQ-B2B-01` stays `Open`; the consent text matches `FR-ORG-03` and can be revised when that question closes). Accept calls `POST /api/v1/organizations/invitations/accept`. Decline returns to the studio without a membership write.

### 3.4 Reviewer Feedback (`SCR-ORG-06`, `UJ-09`)

`ORG_REVIEWER` and `WS_REVIEWER` open comments (`SCR-STU-06`) and draft previews. They do not see billing, DNS challenge tokens, or account sessions. A readiness sign-off, when the placements `PATCH` allows a status field, is an explicit button "Mark review complete" that writes the placement status only.

### 3.5 Alumni Detach (`SCR-ORG-05`, `OQ-B2B-01`)

Two entry points, both confirmed:

1. Org admin: "Detach alumni" on a cohort calls `POST .../detach-alumni` after a dialog listing how many placements will lose org access and stating that personal workspaces remain.
2. Workspace owner: "Leave organization" in workspace settings calls `POST .../organization-affiliations/{id}/detach`.

The dialog states that published personal URLs stay under the member's workspace. Institutional hostnames, when `OQ-B2B-03` later enables them, are not assumed here. The screen shows an institutional domain field only if the organization payload includes one.

---

## 4. Billing and Checkout (`ADR-011`)

Commercial tiers stay `Open` (`OQ-BILL-01`, `OQ-BILL-02`). Every price, currency, interval, and entitlement on screen comes from `GET /api/v1/billing/plans` and `GET .../billing/entitlements`.

### 4.1 Plan Comparison (`SCR-BIL-01` and `SCR-MKT-02`)

Both screens share one plan-card component.

| Element | Source |
|---|---|
| Plan name, description | `billing_plans` row |
| Price and currency | Row fields. If the row has no public price, the card says "Contact us" and does not invent `0`. |
| Feature list | `plan_entitlements` entries rendered as text ("Custom domain", "Portfolios: 3", "Portfolios: unlimited"). Keys the UI does not recognize render as the API label, not a dropped row. |
| Current plan | `GET .../billing/subscription` when the viewer is an owner. Marketing pages omit "Current". |

`SCR-MKT-02` is public and uses `?plan_scope=B2C_WORKSPACE` unless a toggle for organization plans is enabled by the payload (`OQ-BILL-02`). The toggle is hidden when no `ORGANIZATION` plans are returned.

### 4.2 Checkout Handoff (`SCR-BIL-02`)

Workspace owners with `billing:manage_workspace` see "Continue to checkout" on a plan that is not their current plan.

1. The form collects `billing_country_code`. `IN` shows optional GST fields (`tax_id_type: IN_GSTIN`, `tax_id_value`, `state_code`). Other countries hide GST and still submit the country.
2. Currency is the plan's currency. The client does not offer a currency the plan row does not list.
3. `POST .../billing/checkout-sessions` sends `plan_code`, country, currency, optional tax identifier, `success_return_url`, `cancel_return_url`, and one `Idempotency-Key`.
4. The response `payment_provider` is `RAZORPAY` or `STRIPE`. The UI navigates the browser to `checkout_url`. It does not embed provider secret keys, and it does not build a card form in the studio. Card, UPI, and wallet entry happen on the provider-hosted page.
5. Copy before redirect names the provider the API returned: "You will complete payment on Razorpay" or "You will complete payment on Stripe."

Return URLs point at `/workspaces/{workspaceId}/billing?checkout=success` or `?checkout=canceled` (`SCR-BIL-03`).

| Return | UI |
|---|---|
| `checkout=success` | "Payment submitted. Your plan updates when the provider confirms." The page refetches `GET .../subscription` twice over a short interval and then offers "Refresh status". It does not mark the subscription active until the GET says so. Webhooks (`/api/v1/webhooks/razorpay`, `/api/v1/webhooks/stripe`) are server-only and have no studio screen. |
| `checkout=canceled` | "Checkout was canceled. Your current plan is unchanged." plus the plan cards. |
| `checkout` missing | Normal billing page. |

### 4.3 Manage, Invoices, Cancel (`SCR-BIL-04`)

| Control | Call | Notes |
|---|---|---|
| Update payment method | `POST .../portal-sessions` then redirect to the returned portal URL | Provider hosted |
| Invoices | `GET .../invoices` | Date, amount, status, download link from the payload |
| Cancel at period end | `POST .../subscription/cancel` with `If-Match` | Dialog: "Access continues until {current_period_end}. You can keep using the workspace." The date comes from the subscription payload. |

### 4.4 Organization Billing (`SCR-BIL-05`, `OQ-BILL-02`)

Visible to `billing:manage_org`. Uses `/api/v1/organizations/{organization_id}/billing/*`. The same card and checkout components render organization-scoped plans. Seat counts, PO numbers, and invoice-only flows appear only when those fields exist on the plan or subscription payload. The spec does not add a purchase-order form beyond fields the API accepts.

---

## 5. Shared Empty, Permission, and Step-Up States

| State | Resume | Org console | Billing |
|---|---|---|---|
| Loading | Skeleton preview column | Skeleton table | Skeleton cards |
| `403` | Hide save and export | Hide invite and detach | Hide checkout |
| Step-up | Not required for export | Not required for invite | Required only if the API returns `AUTH_STEP_UP_REQUIRED` |
| Entitlement off | Hide disabled formats | Hide institutional domain controls | Show the plans the API returned |
| Dirty draft | Prompt before leaving the resume canvas | n/a | n/a |

Account export and deletion stay on `SCR-STU-09` (workspace settings), not on the billing page. They use the step-up sheet (`DOC-P6-01` Sec. 5.2) and confirm the public-URL takedown consequence (`NFR-PRIV-03`).
