# Phase 6: Screen-to-Endpoint Traceability

**Document ID:** `DOC-P6-07`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`06-Endpoint-Catalog-and-Traceability-Matrix.md`](../05-api-design/06-Endpoint-Catalog-and-Traceability-Matrix.md), [`01-Nextjs-Information-Architecture-and-Navigation.md`](01-Nextjs-Information-Architecture-and-Navigation.md)

---

## 1. Purpose

This matrix maps every Phase 6 screen (`SCR-*`) to the Phase 5 `operationId` that feeds it, the RBAC permission, and the product identifiers (`FR-*`, `UJ-*`, `OQ-*`). Endpoint details and the `67`-table catalog stay in `DOC-P5-06`. This document is the UI join key Phase 7 stories and Phase 8-10 frontend tests use.

Screens call `FastAPI` only through the generated OpenAPI client (`ADR-007`). Public rows use `PUBLIC_SDK` with cookies stripped (`DOC-P5-01` Sec. 4.2).

---

## 2. Marketing, Auth, and Account

| Screen | Route (APP host) | `operationId` | Permission | `FR` / `UJ` | `OQ` seam |
|---|---|---|---|---|---|
| `SCR-MKT-01` | `/` | None (static). Pricing and template links only. | Public | `UJ-01` | `OQ-PROD-01`, `OQ-UX-01` |
| `SCR-MKT-02` | `/pricing` | `billing_list_plans` | Public | `FR-BILL-01` | `OQ-BILL-01`, `OQ-BILL-02` |
| `SCR-MKT-03` | `/templates` | `templates_list_catalog` | Public | `FR-TPL-01` | `OQ-TPL-01` |
| `SCR-MKT-04` | `/templates/[templateSlug]` | `templates_get_detail`, `templates_get_version_schema` | Public | `FR-TPL-02` | `OQ-TPL-02`, `OQ-TPL-03` |
| `SCR-MKT-05` | `/legal/terms`, `/legal/privacy` | None | Public | `NFR-PRIV-01` | `OQ-OPS-01` |
| `SCR-MKT-06` | `/abuse` | `admin_submit_public_abuse_report` | Public | `FR-ADM-02`, `UJ-10` | `OQ-OPS-03` |
| `SCR-AUTH-01` | `/register` | `POST /api/v1/auth/register` | Public | `FR-IDN-01`, `FR-WS-01`, `UJ-01` | `OQ-WS-02` |
| `SCR-AUTH-02` | `/login` | `POST /api/v1/auth/login` | Public | `FR-IDN-01` | `OQ-WS-01` |
| `SCR-AUTH-03` | `/verify-email` | email verification confirm and resend | Public or session | `FR-IDN-01` | - |
| `SCR-AUTH-04` | `/password-reset` | password-reset request | Public | `FR-IDN-04` | `OQ-TECH-05` |
| `SCR-AUTH-05` | `/password-reset/confirm` | password-reset confirm | Public | `FR-IDN-03` | - |
| `SCR-AUTH-06` | `/oauth/[provider]/callback` | oauth authorize and callback | Public | `FR-IDN-02` | `OQ-WS-01` |
| `SCR-AUTH-07` | `/invitations/accept` | `POST /api/v1/workspaces/invitations/accept` | Session | `FR-AUTHZ-03` | `OQ-WS-04` |
| `SCR-AUTH-08` | `/organizations/invitations/accept` | `POST /api/v1/organizations/invitations/accept` | Session | `FR-ORG-02`, `FR-ORG-03`, `UJ-08` | `OQ-B2B-01` |
| `SCR-STU-03` | `/account` | `GET/PATCH /api/v1/users/me` | Session | `FR-IDN-01` | `OQ-PROD-04` |
| `SCR-STU-10` | `/account` security | sessions list/delete, password, oauth unlink, logout, logout-all | Session, step-up on password | `FR-IDN-02`, `FR-IDN-03` | `OQ-WS-01` |
| `SCR-STU-09` | workspace settings export and deletion | workspace exports and deletion-requests; user deletion-requests | `workspace:export_data`, `workspace:delete`, step-up | `FR-WS-03`, `FR-IDN-04`, `NFR-PRIV-02`, `NFR-PRIV-03` | `OQ-OPS-02` |
| `SCR-ADM-05` | step-up sheet | `POST /api/v1/auth/step-up/challenge`, `POST .../verify` | Session | `FR-AUTHZ-02` | - |

Auth `operationId` values are the names in `DOC-P5-02` Sec. 3: `identity_register_user`, `identity_login_password`, `identity_logout_current`, `identity_confirm_email`, `identity_request_password_reset`, `identity_confirm_password_reset`, `identity_oauth_authorize`, `identity_oauth_callback`, `identity_get_me`, `identity_update_me`, `identity_list_my_sessions`, `identity_revoke_session`, `identity_change_password`, `identity_unlink_oauth_account`, `identity_issue_step_up_challenge`, and `identity_verify_step_up`.

---

## 3. Studio Shell, Profile, and Import

| Screen | `operationId` | Permission | `FR` / `UJ` | `OQ` seam |
|---|---|---|---|---|
| `SCR-STU-01` | `GET/POST /api/v1/workspaces` | Session; policy on `POST` | `FR-WS-01`, `FR-WS-02` | `OQ-WS-02` |
| `SCR-STU-02` | `GET .../dashboard`, `GET .../profile/completeness` | `workspace:read` | `FR-CMS-01`, `FR-PROF-03`, `UJ-01` | - |
| `SCR-STU-04` | `GET/PATCH .../workspaces/{id}` | `workspace:manage_settings` | `FR-WS-02` | `OQ-B2B-01` detach also here |
| `SCR-STU-05` | members and invitations | `workspace:manage_members` | `FR-AUTHZ-03` | `OQ-WS-04` |
| `SCR-STU-06` | review-comments | `review:comment` | `FR-ORG-04`, `UJ-09` | `OQ-WS-04`, `OQ-B2B-02` |
| `SCR-STU-07` | media upload-intent, complete, list, delete, download-url | `media:read`, `media:write` | `FR-MED-01`, `FR-MED-02` | - |
| `SCR-STU-08` | `GET .../audit-logs` | `audit:read_workspace` | `FR-AUD-01` | - |
| `SCR-ONB-01`..`04` | `PATCH .../profile`, `GET .../slugs/check`, optional slug claim, completeness | `profile:write`, `workspace:read` | `UJ-01`, `FR-PROF-03`, `FR-PUB-02` | `OQ-WS-01`, `OQ-PUB-02` |
| `SCR-PRF-01` | profile GET plus section lists | `profile:read` | `FR-PROF-01` | `OQ-WS-03`, `OQ-PROF-01` |
| `SCR-PRF-02` | `GET/PATCH .../profile` | `profile:write` | `FR-PROF-01`, `FR-CMS-02` | `OQ-PROF-04` |
| `SCR-PRF-03` | experiences, highlights, highlight reorder, experience skills | `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `OQ-PROF-01` |
| `SCR-PRF-04` | educations | `profile:write` | `FR-PROF-01` | `OQ-PROF-01` |
| `SCR-PRF-05` | skills | `profile:write` | `FR-PROF-01` | `OQ-PROF-01` |
| `SCR-PRF-06` | projects, highlights, skills, media | `profile:write` | `FR-PROF-01`, `FR-MED-01` | `OQ-PROF-04` |
| `SCR-PRF-07` | certifications | `profile:write` | `FR-PROF-01` | `OQ-PROF-01` |
| `SCR-PRF-08` | publications | `profile:write` | `FR-PROF-02` | `OQ-PROF-01` |
| `SCR-PRF-09` | achievements | `profile:write` | `FR-PROF-01` | `OQ-PROF-01` |
| `SCR-PRF-10` | services | `profile:write` | `FR-PROF-02` | `OQ-PROF-01` |
| `SCR-PRF-11` | testimonials | `profile:write` | `FR-PROF-02` | `OQ-PROF-01` |
| `SCR-PRF-12` | custom-sections and items | `profile:write` | `FR-PROF-01` | `OQ-PROF-01` |
| `SCR-PRF-13` | social-links | `profile:write` | `FR-PROF-01` | - |
| Reorder on any collection | `PUT .../profile/sections/{collection}/reorder` | `profile:write` | `FR-PROF-01` | - |
| `SCR-IMP-01` | media upload plus `POST .../profile/imports` | `profile:write` | `FR-PROF-04`, `UJ-02` | `OQ-PROF-02` |
| `SCR-IMP-02` | `GET/PATCH .../imports/{id}`, `POST .../commit`, `DELETE` | `profile:write` | `FR-PROF-04`, `INV-02` | `OQ-PROF-02` |

Collection `operationId` suffixes are `profile_list_*`, `profile_create_*`, `profile_patch_*`, `profile_delete_*` as catalogued in `DOC-P5-03` Sec. 2.2 and `DOC-P5-06`.

---

## 4. AI, Portfolio, Publishing, and Public Pages

| Screen | `operationId` | Permission | `FR` / `UJ` | `OQ` seam |
|---|---|---|---|---|
| `SCR-AI-01` | `ai_create_suggestion` | `ai:generate` | `FR-AI-01`, `UJ-03` | `OQ-AI-02`, `OQ-AI-03` |
| `SCR-AI-02` | `ai_get_suggestion`, `ai_stream_suggestion_events`, `ai_approve_suggestion`, `ai_edit_and_approve_suggestion`, `ai_reject_suggestion` | `profile:read`, `ai:decide` | `FR-AI-02`, `FR-AI-03`, `INV-06`, `INV-07` | `OQ-AI-04` |
| `SCR-AI-03` | `ai_list_suggestions` | `profile:read` | `FR-AI-02` | `OQ-AI-04` |
| `SCR-AI-04` | `ai_get_usage_summary`, `ai_list_usage_ledger` | `workspace:read` | `FR-AI-05` | `OQ-AI-03` |
| `SCR-PRT-01` | `portfolio_list`, `portfolio_create` | `portfolio:read_draft`, `portfolio:write_draft` | `FR-PORT-01` | `OQ-PUB-01` |
| `SCR-PRT-02` | `templates_list_catalog`, `portfolio_create` | Public catalog plus `portfolio:write_draft` | `FR-TPL-01`, `UJ-04` | `OQ-TPL-01` |
| `SCR-PRT-03` | `portfolio_get_draft`, `cms_preview_portfolio_draft` | `portfolio:read_draft` | `FR-CMS-03` | - |
| `SCR-PRT-04` | `portfolio_put_sections`, `portfolio_put_section_items` | `portfolio:write_draft` | `FR-PORT-02` | - |
| `SCR-PRT-05` | portfolio `PATCH` theme tokens | `portfolio:write_draft` | `FR-TPL-02` | `OQ-TPL-03`, `OQ-UX-01` |
| `SCR-PRT-06` | copy-override put, delete, promote | `portfolio:write_draft`, promote needs `profile:write` | `FR-PROF-05` | `OQ-PROF-03` |
| `SCR-PRT-07` | `portfolio_switch_template` | `portfolio:write_draft` | `FR-PORT-03`, `INV-04` | `OQ-TPL-04` |
| `SCR-PUB-01` | `publishing_publish_portfolio`, unpublish, list versions, rollback | `portfolio:publish` for mutations; `portfolio:read_draft` for list | `FR-PUB-01`, `UJ-05`, `INV-05` | `OQ-PUB-03` |
| `SCR-PUB-02` | `publishing_check_slug_availability`, list slugs, claim, update modes, release | `workspace:read`, `domain:manage` | `FR-PUB-02`, `FR-PUB-03` | `OQ-PUB-02`, `OQ-PROD-01` |
| `SCR-PUB-03` | `publishing_register_custom_domain`, get, list attempts, verify, remove | `domain:manage` | `FR-PUB-04`, `ADR-006` | `OQ-PUB-04`, `OQ-BILL-01` |
| `SCR-PUB-04` | portfolio `PATCH` `seo_settings` | `portfolio:write_draft` | `FR-PORT-04`, `NFR-SEO-01` | `OQ-PROD-03` |
| `SCR-PUB-05` | `GET .../analytics/summary` | `workspace:read` | `FR-ANL-01` | `OQ-OPS-01` |
| `SCR-PUB-06` | shared-links list, create, delete | `portfolio:publish` | `FR-PUB-05` | `OQ-PUB-05` |
| `SCR-SITE-01` | `GET /api/v1/public/portfolios/resolve` | Public, no cookie | `FR-PUB-01`, `NFR-SEO-01`, `NFR-PERF-01` | `OQ-PROD-03` |
| `SCR-SITE-02` | resolve `404` or suspended | Public | `FR-PUB-01`, `FR-ADM-02` | `OQ-OPS-03` |
| `SCR-SITE-03` | `POST /api/v1/public/shared/{token}` and unlock | Token | `FR-PUB-05` | `OQ-PUB-05` |
| Public beacon | `POST /api/v1/public/analytics/events` | Signed beacon | `FR-ANL-01` | `OQ-OPS-01` |

`GET /internal/v1/domains/tls-allow` has no screen. It stays a private VPC call (`DOC-P5-04` Sec. 2.4).

---

## 5. Resume, Organization, Billing, and Admin

| Screen | `operationId` | Permission | `FR` / `UJ` | `OQ` seam |
|---|---|---|---|---|
| `SCR-RES-01` | `resume_list`, `resume_create` | `resume:read`, `resume:write` | `FR-RES-01`, `UJ-06` | `OQ-BILL-01` |
| `SCR-RES-02` | `resume_get`, `resume_put_sections`, `resume_put_section_items`, `resume_preview_draft` | `resume:read`, `resume:write` | `FR-RES-01`, `FR-RES-02` | `OQ-RES-02` |
| `SCR-RES-03` | `resume_switch_layout` | `resume:write` | `FR-RES-02`, `INV-04` | `OQ-RES-02` |
| `SCR-RES-04` | section items with `selected_highlight_ids` | `resume:write` | `FR-RES-01` | - |
| Resume overrides | resume copy-override put, delete, promote | `resume:write`, promote needs `profile:write` | `FR-PROF-05` | `OQ-PROF-03` |
| `SCR-RES-05` | `resume_create_version`, `resume_list_versions`, `resume_get_version`, `resume_restore_version_to_draft` | `resume:write` for mutations, `resume:read` for list | `FR-RES-03` | `OQ-RES-03` |
| `SCR-RES-06` | `resume_request_export`, `resume_get_export_status`, `resume_download_export` | `resume:write`, `resume:read` | `FR-RES-04` | `OQ-RES-01` |
| `SCR-RES-07` | `ai_create_suggestion` `AI_TAILOR_RESUME_TO_ROLE` then `SCR-AI-02` | `ai:generate`, `ai:decide` | `FR-AI-04` | `OQ-RES-04` |
| `SCR-ORG-01` | `GET/POST/PATCH /api/v1/organizations` | `org:read`, `org:manage` | `FR-ORG-01`, `UJ-08` | `OQ-B2B-04` |
| `SCR-ORG-02` | cohorts and placements | `org:read`, `org:manage`, `org:review_cohort` | `FR-ORG-02`, `FR-ORG-04` | `OQ-B2B-02` |
| `SCR-ORG-03` | org members and invitations, including bulk | `org:manage` | `FR-ORG-02` | `OQ-WS-01` |
| `SCR-ORG-04` | readiness-summary | `org:review_cohort` | `FR-ORG-04` | `OQ-B2B-02` |
| `SCR-ORG-05` | detach-alumni and workspace affiliation detach | `org:manage` or `workspace:manage_settings` | `FR-ORG-03` | `OQ-B2B-01` |
| `SCR-ORG-06` | review-comments plus placement patch | `review:comment`, `org:review_cohort` | `UJ-09` | `OQ-B2B-02`, `OQ-WS-04` |
| `SCR-BIL-01` | `billing_list_plans`, `billing_get_workspace_entitlements`, `billing_get_workspace_subscription` | Public plans; `workspace:read`; `billing:manage_workspace` | `FR-BILL-01` | `OQ-BILL-01` |
| `SCR-BIL-02` | `billing_create_workspace_checkout` | `billing:manage_workspace` | `FR-BILL-02`, `ADR-011` | `OQ-BILL-01` |
| `SCR-BIL-03` | `billing_get_workspace_subscription` after return | `billing:manage_workspace` | `FR-BILL-02` | - |
| `SCR-BIL-04` | portal session, invoices, cancel | `billing:manage_workspace` | `FR-BILL-02` | `OQ-BILL-02` |
| `SCR-BIL-05` | `billing_*_org_*` | `billing:manage_org` | `FR-BILL-02` | `OQ-BILL-02` |
| `SCR-ADM-01` | moderation list, get, actions | `platform:admin`, step-up, admin headers | `FR-ADM-02`, `UJ-10` | `OQ-OPS-03` |
| `SCR-ADM-02` | reserved-handles list, create, delete | `platform:admin` or `platform:support_read` | `FR-ADM-01` | `OQ-PUB-02` |
| `SCR-ADM-03` | `POST/PATCH /api/v1/admin/templates` | `platform:admin`, step-up | `FR-TPL-03`, `FR-ADM-01` | `OQ-TPL-01`, `OQ-TPL-04` |
| `SCR-ADM-04` | `GET /api/v1/support/workspaces/{id}/diagnostics` | `platform:support_read`, step-up, read-only | `FR-ADM-03` | `OQ-PUB-04` |
| Org and admin audit | `GET .../organizations/{id}/audit-logs`, `GET /api/v1/admin/audit-logs` | `org:manage`, `platform:support_read` | `FR-AUD-01` | - |

Webhook `operationId` values `billing_webhook_razorpay` and `billing_webhook_stripe` have no UI. Provider-hosted pages are outside the App Router. Admin prompt templates and entitlement overrides (`DOC-P5-05`) are reached from `SCR-ADM-03` and a support action on `SCR-ADM-04` only when `platform:admin` is granted; they are not workspace-owner screens.

---

## 6. Open-Question Seams Preserved by the UI

| IDs | How screens avoid closing the question |
|---|---|
| `OQ-UX-01`..`OQ-UX-04` | Token roles, component behavior, user-selectable mode and density, and a reduced-motion floor. No locked brand, library, default appearance, or decorative motion set (`DOC-P6-02`). |
| `OQ-PROD-01` | Host strings come from configuration. |
| `OQ-PROD-03` | `robots_index` toggle. No directory page. |
| `OQ-PROD-04` | English chrome, Unicode fields, `YYYY-MM` storage. |
| `OQ-WS-01` | OAuth buttons follow the enabled provider list. |
| `OQ-WS-02`, `OQ-WS-03` | Switcher and profile index follow list payloads and `POST` policy. |
| `OQ-WS-04` | Members and comments render only with permission. |
| `OQ-TPL-01`, `OQ-TPL-03`, `OQ-RES-02` | Galleries and theme controls render catalog and schema rows. Counts and extra CSS controls are unspecified. |
| `OQ-PROF-02` | Import screens mount only when the capability is on. Commit is explicit. |
| `OQ-PROF-03` | Override and promote are separate buttons. |
| `OQ-AI-02`..`OQ-AI-04`, `OQ-RES-04` | Capability keys, usage payload, expiry timestamp, and the tailor field follow the API. |
| `OQ-PUB-01`..`OQ-PUB-05` | Create, slug modes, republish copy, DNS wizard, and share panel follow entitlements and payloads. |
| `OQ-B2B-01`..`OQ-B2B-04` | Org shell, consent accept, detach dialogs. No admin edit of member profile fields. |
| `OQ-BILL-01`, `OQ-BILL-02` | Prices and features render from plan rows. Checkout redirects to the provider URL. |
| `OQ-TECH-05` | Reset and invite screens say mail was sent when the API says so. They do not name a vendor. |
| `OQ-OPS-01`..`OQ-OPS-03` | Export, deletion, generic unpublished page, abuse form. |

Previously `Open` questions are unchanged. `OQ-UX-01`..`OQ-UX-04` are added as `Open`.

---

## 7. Phase 8-10 Frontend Verification Matrix (`Proposed`)

These checks complement `API-CONTRACT-01`..`API-BILL-01` in `DOC-P5-06` Sec. 5. They are specified here and implemented in Phase 8-10, not in this phase.

| ID | Assertion |
|---|---|
| `UI-ROUTE-01` | APP host serves studio routes. Path, subdomain, and custom hosts rewrite to `/_sites/[siteKey]` and the resolve fetch has no `Cookie` header. |
| `UI-AUTH-01` | Studio deep links without a session redirect to `/login?return=` and reject off-site return URLs. |
| `UI-RBAC-01` | `WS_REVIEWER` does not render save, publish, billing, or DNS secrets. Direct mutation calls still fail server-side. |
| `UI-ISO-01` | A foreign `workspaceId` in the URL renders `SCR-STU-404` with no profile fields from the other workspace. |
| `UI-IMP-01` | Through `PENDING_USER_REVIEW`, the profile rail counts do not include staged items. Discard leaves counts unchanged. Commit with a subset increases only those counts. |
| `UI-AI-01` | After `POST` suggestions returns `PENDING_REVIEW`, the field value is unchanged. Reject leaves it unchanged. Approve and edit-and-approve change it and move focus to the status message. |
| `UI-AI-02` | Coaching notes are outside the editable suggestion region and are absent from the approve request body. A fabrication `422` shows no suggested prose. |
| `UI-TPL-01` | Switch template keeps profile item counts, shows `unmapped_slot_warnings`, and the published URL response is unchanged until republish. |
| `UI-PUB-01` | Draft preview is labeled draft. `SCR-SITE-01` HTML matches the published snapshot, including `noindex` when `robots_index` is false. |
| `UI-DOM-01` | `PENDING_DNS` shows TXT and CNAME values and does not list the hostname as a live publish URL. |
| `UI-RES-01` | Export starts only from a saved version. The download URL is not copied into the public portfolio renderer. |
| `UI-B2B-01` | Org admin roster has no control that calls `PATCH .../profile`. Detach confirm states that the personal workspace remains. |
| `UI-BILL-01` | Checkout navigates to `checkout_url`. Success return does not show an active plan until `GET` subscription says so. Plan cards contain no price absent from the payload. |
| `UI-A11Y-01` | Studio, AI dialog, DNS wizard, and each starter template report zero critical or serious WCAG 2.1 AA violations at `320px` and at `1280px`, with keyboard-only paths for save, approve, reject, publish, and verify DNS (`NFR-A11Y-01`). |
