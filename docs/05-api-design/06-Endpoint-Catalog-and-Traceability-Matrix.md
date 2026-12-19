# Phase 5: Complete Endpoint Catalog, Module Traceability, and Test Matrix

**Document ID:** `DOC-P5-06`  
**Phase:** Phase 5 - API & Integration Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-001`..`ADR-011`; Submitted for Phase 5 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`AGENTS.md`](../../AGENTS.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md), [`03-Roles-and-Permissions-Matrix.md`](../02-product-requirements/03-Roles-and-Permissions-Matrix.md), [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md), [`01-Domain-ERD-and-Schema-Architecture.md`](../04-database-design/01-Domain-ERD-and-Schema-Architecture.md), [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](../04-database-design/02-PostgreSQL-Schema-and-Table-Dictionary.md)

---

## 1. Purpose and End-to-End Contract Traceability

This document provides the single consolidated cross-reference across the Phase 5 API Design suite (`DOC-P5-01` through `DOC-P5-05`), mapping:
1. **Every HTTP, Webhook, Internal VPC, and Health Endpoint** -> Owning `FastAPI` Module (`1..16` per `DOC-P3-02` Sec. 2 & `DOC-P4-01` Sec. 3) -> Required Server-Side RBAC Permission (`DOC-P2-03`) -> Governing PRD Requirement (`FR-*`) -> Physical `PostgreSQL` Tables (`DOC-P4-02`).
2. **100% Database Table Coverage Verification** across all `67` physical PostgreSQL tables.
3. **Configurable API Seams for All Unresolved `Open` Questions (`OQ-*`)**, ensuring zero silent assumptions (`AGENTS.md` Section 2).
4. **Mandatory Phase 8-10 Automated API Security, Isolation, AI Guardrail, and Publishing Visibility Test Matrix** (`AGENTS.md` Section 6 Definition of Done).

---

## 2. Master Endpoint-to-Module, RBAC, and Table Traceability Catalog

### 2.1 Canonical 16-Module Index (`DOC-P3-02` & `DOC-P4-01`)
`1. audit` | `2. identity` | `3. workspace` | `4. organization` | `5. authorization` | `6. billing` | `7. media` | `8. templates` | `9. profile` | `10. cms` | `11. portfolio` | `12. publishing` | `13. resume` | `14. ai` | `15. analytics` | `16. admin` (+ `core` health/internal hooks).

### 2.2 Complete Endpoint Catalog

| Spec | Method & URI Pattern | Owning Module (`1..16`) | RBAC Permission / Security Guard (`DOC-P2-03`) | PRD `FR-*` | PostgreSQL Tables (`DOC-P4-02`) |
|---|---|---|---|---|---|
| `DOC-P5-02` | `POST /api/v1/auth/register` | `2. identity` (+ `3`, `9`) | Public (`rl:auth:register`) | `FR-IDN-01`, `FR-WS-01` | `users`, `user_credentials`, `verification_tokens`, `auth_sessions`, `workspaces`, `workspace_memberships`, `professional_profiles`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/auth/email-verification/confirm` | `2. identity` | Public (`rl:auth:login`) | `FR-IDN-01` | `verification_tokens`, `users`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/auth/email-verification/resend` | `2. identity` | `SessionCookieAuth` + CSRF | `FR-IDN-01` | `verification_tokens` |
| `DOC-P5-02` | `POST /api/v1/auth/login` | `2. identity` | Public (`rl:auth:login`) | `FR-IDN-01`, `FR-IDN-03` | `users`, `user_credentials`, `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/auth/logout` | `2. identity` | `SessionCookieAuth` + CSRF | `FR-IDN-03` | `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/auth/logout-all` | `2. identity` | `SessionCookieAuth` + CSRF | `FR-IDN-03` | `users`, `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `GET /api/v1/auth/session` | `2. identity` | `SessionCookieAuth` | `FR-IDN-03` | `auth_sessions`, `users`, `workspace_memberships` |
| `DOC-P5-02` | `POST /api/v1/auth/password-reset/request` | `2. identity` | Public (`rl:auth:login`) | `FR-IDN-04` | `users`, `verification_tokens` |
| `DOC-P5-02` | `POST /api/v1/auth/password-reset/confirm` | `2. identity` | Public (`rl:auth:login`) | `FR-IDN-03`, `FR-IDN-04` | `verification_tokens`, `user_credentials`, `users`, `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/auth/step-up/challenge` | `2. identity` | `SessionCookieAuth` + CSRF | `FR-AUTHZ-02`, `FR-IDN-04` | `verification_tokens` |
| `DOC-P5-02` | `POST /api/v1/auth/step-up/verify` | `2. identity` | `SessionCookieAuth` + CSRF | `FR-AUTHZ-02`, `FR-IDN-04` | `user_credentials`, `verification_tokens`, `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `GET /api/v1/auth/oauth/{provider}/authorize` | `2. identity` | Public / Cookie (`OQ-WS-01`) | `FR-IDN-02` | Redis `oauth:state:{nonce}` |
| `DOC-P5-02` | `POST /api/v1/auth/oauth/{provider}/callback` | `2. identity` | Public (`OQ-WS-01`) | `FR-IDN-02`, `FR-WS-01` | `users`, `oauth_accounts`, `auth_sessions`, `workspaces`, `workspace_memberships`, `professional_profiles`, `audit_logs` |
| `DOC-P5-02` | `GET / PATCH /api/v1/users/me` | `2. identity` | `SessionCookieAuth` (+ CSRF & `If-Match` on `PATCH`) | `FR-IDN-01` | `users`, `oauth_accounts`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/users/me/password` | `2. identity` | `SessionCookieAuth` + CSRF + Step-Up | `FR-IDN-03` | `user_credentials`, `users`, `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `GET / DELETE /api/v1/users/me/sessions[/{session_id}]` | `2. identity` | `SessionCookieAuth` (+ CSRF on `DELETE`) | `FR-IDN-03` | `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `DELETE /api/v1/users/me/oauth-accounts/{oauth_account_id}` | `2. identity` | `SessionCookieAuth` + CSRF + Step-Up | `FR-IDN-02` | `oauth_accounts`, `user_credentials`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/users/me/deletion-requests[/cancel]` | `2. identity` | Cookie + CSRF + Step-Up (`OQ-OPS-02`) | `FR-IDN-04`, `NFR-PRIV-03` | `users`, `workspaces`, `portfolios`, `slug_reservations`, `custom_domains`, `auth_sessions`, `audit_logs` |
| `DOC-P5-02` | `GET / POST /api/v1/workspaces` | `3. workspace` | Authenticated User (`OQ-WS-02` policy on `POST`) | `FR-WS-01`, `FR-WS-02` | `workspaces`, `workspace_memberships`, `professional_profiles`, `audit_logs` |
| `DOC-P5-02` | `GET / PATCH /api/v1/workspaces/{workspace_id}` | `3. workspace` | `workspace:read` / `workspace:manage_settings` (`If-Match`) | `FR-WS-02`, `FR-WS-03` | `workspaces`, `workspace_memberships`, `cohort_placements`, `audit_logs` |
| `DOC-P5-02` | `GET /api/v1/workspaces/{workspace_id}/my-permissions` | `5. authorization` | `workspace:read` | `FR-AUTHZ-01`, `FR-BILL-01` | `workspace_memberships`, `subscriptions`, `plan_entitlements`, `workspace_entitlement_overrides` |
| `DOC-P5-02` | `GET /api/v1/workspaces/{workspace_id}/dashboard` | `10. cms` | `workspace:read` | `FR-CMS-01` | `workspaces`, `professional_profiles`, `portfolios`, `resumes`, `ai_suggestions`, `cms_review_comments` |
| `DOC-P5-02` | `GET / PATCH / DELETE .../workspaces/{workspace_id}/members[/{id}]` | `3. workspace` | `workspace:read` / `workspace:manage_members` (`OQ-WS-04`) | `FR-AUTHZ-03` | `workspace_memberships`, `users`, `audit_logs` |
| `DOC-P5-02` | `GET / POST / DELETE .../workspaces/{workspace_id}/invitations[/{id}]` | `3. workspace` | `workspace:manage_members` (`OQ-WS-04`) | `FR-AUTHZ-03` | `workspace_invitations`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/workspaces/invitations/accept` | `3. workspace` | `SessionCookieAuth` + CSRF | `FR-AUTHZ-03` | `workspace_invitations`, `workspace_memberships`, `audit_logs` |
| `DOC-P5-02` | `GET / POST / PATCH .../workspaces/{workspace_id}/review-comments[/{id}]` | `10. cms` | `workspace:read` / `review:comment` (`OQ-WS-04`, `OQ-B2B-02`) | `FR-AUTHZ-03`, `FR-ORG-04` | `cms_review_comments`, `audit_logs` |
| `DOC-P5-02` | `POST / GET .../workspaces/{workspace_id}/exports[/{id}/download]` | `3. workspace` | `workspace:export_data` (+ Step-Up on `POST`) | `FR-WS-03`, `NFR-PRIV-02` | `workspace_export_jobs`, `audit_logs` |
| `DOC-P5-02` | `POST .../workspaces/{workspace_id}/deletion-requests[/cancel]` | `3. workspace` | `workspace:delete` + Step-Up | `FR-WS-03`, `NFR-PRIV-03` | `workspaces`, `portfolios`, `slug_reservations`, `custom_domains`, `audit_logs` |
| `DOC-P5-02` | `POST .../workspaces/{workspace_id}/organization-affiliations/{id}/detach` | `4. organization` | `workspace:manage_settings` (`WS_OWNER`, `OQ-B2B-01`) | `FR-ORG-03` | `cohort_placements`, `workspaces`, `audit_logs` |
| `DOC-P5-02` | `GET / POST / PATCH /api/v1/organizations[/{organization_id}]` | `4. organization` | Auth / `org:read` / `org:manage` (`OQ-B2B-04`) | `FR-ORG-01` | `organizations`, `organization_memberships`, `audit_logs` |
| `DOC-P5-02` | `GET / PATCH .../organizations/{organization_id}/members[/{id}]` | `4. organization` | `org:read` / `org:manage` | `FR-ORG-01`, `FR-ORG-02` | `organization_memberships`, `users`, `audit_logs` |
| `DOC-P5-02` | `GET / POST / PATCH .../organizations/{organization_id}/cohorts[/{id}]` | `4. organization` | `org:read` / `org:manage` | `FR-ORG-02` | `cohorts`, `audit_logs` |
| `DOC-P5-02` | `POST / GET .../organizations/{organization_id}/invitations[/bulk]` | `4. organization` | `org:manage` | `FR-ORG-02` | `organization_invitations`, `audit_logs` |
| `DOC-P5-02` | `POST /api/v1/organizations/invitations/accept` | `4. organization` | `SessionCookieAuth` + CSRF (Consent capture) | `FR-ORG-02`, `FR-ORG-03` | `organization_invitations`, `organization_memberships`, `cohort_placements`, `workspaces`, `audit_logs` |
| `DOC-P5-02` | `GET / PATCH .../organizations/{organization_id}/cohorts/{cohort_id}/placements[/{id}]` | `4. organization` | `org:review_cohort` (`OQ-B2B-02`) | `FR-ORG-04` | `cohort_placements`, `professional_profiles`, `audit_logs` |
| `DOC-P5-02` | `GET .../organizations/{organization_id}/cohorts/{cohort_id}/readiness-summary` | `4. organization` | `org:review_cohort` | `FR-ORG-04` | `cohort_placements`, `professional_profiles` |
| `DOC-P5-02` | `POST .../organizations/{organization_id}/cohorts/{cohort_id}/detach-alumni` | `4. organization` | `org:manage` (`OQ-B2B-01`) | `FR-ORG-03` | `cohorts`, `cohort_placements`, `organization_memberships`, `workspaces`, `audit_logs` |
| `DOC-P5-03` | `GET / PATCH /api/v1/workspaces/{workspace_id}/profile` (+ `/profiles` `OQ-WS-03`) | `9. profile` | `profile:read` / `profile:write` (`If-Match`) | `FR-PROF-01..03`, `FR-CMS-02` | `professional_profiles`, `media_assets` |
| `DOC-P5-03` | `GET /api/v1/workspaces/{workspace_id}/profile/completeness` | `9. profile` | `profile:read` | `FR-PROF-03` | `professional_profiles` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/experiences[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `profile_experiences`, `profile_experience_highlights`, `profile_experience_skills` |
| `DOC-P5-03` | `POST / PATCH / DELETE / PUT .../experiences/{id}/highlights[/{hid}\|/reorder]` | `9. profile` | `profile:write` | `FR-PROF-01` | `profile_experience_highlights` |
| `DOC-P5-03` | `PUT .../profile/experiences/{id}/skills` | `9. profile` | `profile:write` | `FR-PROF-01` | `profile_experience_skills`, `profile_skills` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/educations[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `profile_educations` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/skills[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01` | `profile_skills` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/projects[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `profile_projects`, `profile_project_highlights`, `profile_project_skills`, `profile_project_media` |
| `DOC-P5-03` | `POST / PATCH / DELETE / PUT .../projects/{id}/highlights[/{hid}\|/reorder]` | `9. profile` | `profile:write` | `FR-PROF-01` | `profile_project_highlights` |
| `DOC-P5-03` | `PUT .../profile/projects/{id}/skills` & `PUT .../projects/{id}/media` | `9. profile` | `profile:write` | `FR-PROF-01`, `FR-MED-01` | `profile_project_skills`, `profile_project_media`, `media_assets` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/certifications[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01` | `profile_certifications`, `media_assets` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/publications[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `profile_publications` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/achievements[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `profile_achievements` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/services[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-02` | `profile_services` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/testimonials[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-02` | `profile_testimonials`, `media_assets` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/custom-sections[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01`, `FR-PROF-02` | `profile_custom_sections`, `profile_custom_section_items` |
| `DOC-P5-03` | `POST / PATCH / DELETE / PUT .../custom-sections/{id}/items[/{iid}\|/reorder]` | `9. profile` | `profile:write` | `FR-PROF-01` | `profile_custom_section_items` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../profile/social-links[/{id}]` | `9. profile` | `profile:read` / `profile:write` | `FR-PROF-01` | `profile_social_links` |
| `DOC-P5-03` | `PUT .../profile/sections/{collection}/reorder` | `9. profile` | `profile:write` | `FR-PROF-01` | Target `profile_*` table (`sort_order`) |
| `DOC-P5-03` | `POST / GET / PATCH / DELETE .../profile/imports[/{id}\|/{id}/commit]` | `9. profile` | `profile:write` (`OQ-PROF-02`) | `FR-PROF-04` | `profile_import_stagings`, `media_assets`, `profile_*`, `audit_logs` |
| `DOC-P5-03` | `GET /api/v1/templates[/{slug_or_id}[/versions[/{semver}]]]` | `8. templates` | Public / Optional Workspace (`OQ-B2B-03`) | `FR-TPL-01..03` | `templates`, `template_versions` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../workspaces/{workspace_id}/portfolios[/{id}]` | `11. portfolio` | `portfolio:read_draft` / `write_draft` / `publish` | `FR-PORT-01`, `FR-PORT-04` | `portfolios`, `portfolio_section_configs`, `portfolio_item_selections`, `portfolio_copy_overrides`, `audit_logs` |
| `DOC-P5-03` | `POST .../portfolios/{portfolio_id}/switch-template` | `11. portfolio` | `portfolio:write_draft` + `If-Match` | `FR-PORT-03` (`INV-04`) | `portfolios`, `templates`, `template_versions`, `portfolio_section_configs` |
| `DOC-P5-03` | `PUT .../portfolios/{portfolio_id}/sections[/{sec_id}/items]` | `11. portfolio` | `portfolio:write_draft` | `FR-PORT-02` | `portfolio_section_configs`, `portfolio_item_selections` |
| `DOC-P5-03` | `GET / PUT / DELETE / POST .../portfolios/{portfolio_id}/copy-overrides[/{id}/promote]` | `11. portfolio` | `portfolio:read_draft` / `write_draft` / `profile:write` | `FR-PROF-05` (`OQ-PROF-03`) | `portfolio_copy_overrides`, `profile_*` |
| `DOC-P5-03` | `GET .../portfolios/{portfolio_id}/preview` | `10. cms` | `portfolio:read_draft` | `FR-CMS-03` | Reads via `PortfolioFacade`, `ProfileFacade`, `TemplatesFacade` |
| `DOC-P5-03` | `POST .../portfolios/{portfolio_id}/publish` & `/unpublish` & `/rollback` | `12. publishing` | `portfolio:publish` (`WS_OWNER`) | `FR-PUB-01`, `FR-MED-02` | `published_versions`, `published_media_pins`, `portfolios`, `audit_logs` |
| `DOC-P5-03` | `GET .../portfolios/{portfolio_id}/published-versions[/{ver}]` | `12. publishing` | `portfolio:read_draft` | `FR-PUB-01` | `published_versions` |
| `DOC-P5-03` | `GET / POST / PATCH / DELETE .../workspaces/{workspace_id}/resumes[/{id}]` | `13. resume` | `resume:read` / `resume:write` | `FR-RES-01`, `FR-RES-02` | `resumes`, `resume_section_configs`, `resume_item_selections`, `resume_copy_overrides`, `audit_logs` |
| `DOC-P5-03` | `POST .../resumes/{resume_id}/switch-layout` | `13. resume` | `resume:write` + `If-Match` | `FR-RES-02` (`INV-04`) | `resumes`, `templates`, `template_versions` |
| `DOC-P5-03` | `PUT .../resumes/{resume_id}/sections[/{sec_id}/items]` | `13. resume` | `resume:write` | `FR-RES-01` | `resume_section_configs`, `resume_item_selections` |
| `DOC-P5-03` | `GET / PUT / DELETE / POST .../resumes/{resume_id}/copy-overrides[/{id}/promote]` | `13. resume` | `resume:read` / `resume:write` / `profile:write` | `FR-PROF-05` | `resume_copy_overrides`, `profile_*` |
| `DOC-P5-03` | `GET .../resumes/{resume_id}/preview` | `13. resume` | `resume:read` | `FR-RES-02` | Live `ResumeSnapshotV1` assembly |
| `DOC-P5-03` | `POST / GET .../resumes/{resume_id}/versions[/{vid}[/restore-to-draft]]` | `13. resume` | `resume:read` / `resume:write` | `FR-RES-03` (`OQ-RES-03`) | `resume_versions`, `resumes`, `audit_logs` |
| `DOC-P5-03` | `POST / GET .../resumes/{resume_id}/versions/{vid}/exports[/{eid}[/download]]` | `13. resume` | `resume:read` / `resume:write` | `FR-RES-04` (`OQ-RES-01`) | `resume_export_artifacts` + S3 private presigned GET |
| `DOC-P5-04` | `GET /api/v1/public/portfolios/resolve` | `12. publishing` | Public (`PUBLIC_RESOLVER` RLS, zero cookies) | `FR-PUB-01..04` | `slug_reservations`, `custom_domains`, `portfolios`, `published_versions` |
| `DOC-P5-04` | `GET / POST / DELETE .../workspaces/{workspace_id}/shared-links[/{id}]` | `12. publishing` | `workspace:read` / `portfolio:publish` (`OQ-PUB-05`) | `FR-PUB-05` | `shared_access_links`, `audit_logs` |
| `DOC-P5-04` | `POST / GET /api/v1/public/shared/{raw_token}[/unlock]` | `12. publishing` | Token / Passphrase (`OQ-PUB-05`) | `FR-PUB-05` | `shared_access_links`, `published_versions`, `resume_versions` |
| `DOC-P5-04` | `GET .../slugs/check`, `GET .../slugs`, `POST / PATCH / DELETE .../portfolios/{id}/slug` | `12. publishing` | `workspace:read` / `domain:manage` | `FR-PUB-02`, `FR-PUB-03` | `system_reserved_handles`, `slug_reservations`, `audit_logs` |
| `DOC-P5-04` | `GET .../domains[/{id}[/verification-attempts]]`, `POST .../domains`, `POST .../verify`, `DELETE .../domains/{id}` | `12. publishing` | `workspace:read` / `domain:manage` | `FR-PUB-04` (`ADR-006`, `ADR-009`) | `custom_domains`, `domain_verification_attempts`, `audit_logs` |
| `DOC-P5-04` | `GET /internal/v1/domains/tls-allow` | `12. publishing` | `InternalClusterSecret` (Private VPC SG) | `FR-PUB-04` (`ADR-009` Tier 2) | `custom_domains` (`uq_custom_domains_active_host`) |
| `DOC-P5-04` | `POST /api/v1/public/analytics/events` | `15. analytics` | Public + Signed `site_beacon_token` | `FR-ANL-01` | `analytics_events` |
| `DOC-P5-04` | `GET .../workspaces/{workspace_id}/portfolios/{portfolio_id}/analytics/summary` | `15. analytics` | `workspace:read` | `FR-ANL-01` | `portfolio_analytics_daily` |
| `DOC-P5-05` | `POST / GET .../workspaces/{workspace_id}/ai/suggestions[/{id}[/events]]` | `14. ai` | `ai:generate` / `profile:read` | `FR-AI-01..05` (`ADR-005`, `ADR-010`) | `ai_prompt_templates`, `ai_suggestions`, `ai_usage_ledger` |
| `DOC-P5-05` | `POST .../ai/suggestions/{id}/approve` & `/edit-and-approve` & `/reject` | `14. ai` | `ai:decide` (`INV-06`) | `FR-AI-02`, `FR-AUD-01` | `ai_suggestions`, target `profile_*` / `*_copy_overrides`, `audit_logs` |
| `DOC-P5-05` | `GET .../workspaces/{workspace_id}/ai/usage[/ledger]` | `14. ai` | `workspace:read` | `FR-AI-05` (`OQ-AI-03`) | `ai_usage_ledger` |
| `DOC-P5-05` | `POST .../media/upload-intents`, `POST .../complete`, `GET / DELETE .../media[/{id}[/download-url]]` | `7. media` | `media:read` / `media:write` | `FR-MED-01`, `FR-MED-02` | `media_assets`, `published_media_pins` |
| `DOC-P5-05` | `GET /api/v1/billing/plans` & `GET .../billing/entitlements` | `6. billing` | Public / `workspace:read` | `FR-BILL-01` (`OQ-BILL-01..02`) | `billing_plans`, `plan_entitlements`, `subscriptions`, `workspace_entitlement_overrides` |
| `DOC-P5-05` | `GET / POST .../workspaces/{workspace_id}/billing/subscription\|checkout-sessions\|portal-sessions\|invoices` (+ `/organizations/{org_id}/billing/*`) | `6. billing` | `billing:manage_workspace` / `billing:manage_org` | `FR-BILL-02` (`ADR-011`) | `subscriptions`, `billing_plans`, `billing_invoices`, `audit_logs` |
| `DOC-P5-05` | `POST /api/v1/webhooks/razorpay` & `POST /api/v1/webhooks/stripe` | `6. billing` | Raw-Body HMAC-SHA256 (`ADR-011`) | `FR-BILL-02` | `payment_webhook_events` (+ `ARQ` updates `subscriptions`, `billing_invoices`, `audit_logs`) |
| `DOC-P5-05` | `POST /api/v1/public/abuse-reports` | `16. admin` | Public (`rl:public:beacon`) | `FR-ADM-02` (`OQ-OPS-03`) | `moderation_cases`, `slug_reservations`, `custom_domains` |
| `DOC-P5-05` | `GET / POST /api/v1/admin/moderation-cases[/{id}[/actions]]` | `16. admin` | `platform:admin` + Step-Up + Admin Headers | `FR-ADM-02`, `FR-AUD-01` | `moderation_cases`, `portfolios`, `audit_logs` |
| `DOC-P5-05` | `GET / POST / DELETE /api/v1/admin/reserved-handles[/{handle}]` | `16. admin` | `platform:admin` / `platform:support_read` + Step-Up | `FR-ADM-01` | `system_reserved_handles`, `audit_logs` |
| `DOC-P5-05` | `POST / PATCH /api/v1/admin/templates[/{id}[/versions]]` | `16. admin` -> `8` | `platform:admin` + Step-Up + Admin Headers | `FR-ADM-01`, `FR-TPL-03` | `templates`, `template_versions`, `audit_logs` |
| `DOC-P5-05` | `GET / POST /api/v1/admin/ai/prompt-templates` | `16. admin` -> `14` | `platform:admin` / `platform:support_read` + Step-Up | `FR-AI-01` | `ai_prompt_templates`, `audit_logs` |
| `DOC-P5-05` | `PUT / DELETE /api/v1/admin/workspaces/{ws_id}/entitlement-overrides/{key}` | `16. admin` -> `6` | `platform:admin` + Step-Up + Admin Headers | `FR-BILL-01` | `workspace_entitlement_overrides`, `audit_logs` |
| `DOC-P5-05` | `GET /api/v1/support/workspaces/{workspace_id}/diagnostics` | `16. admin` | `platform:support_read` + Step-Up + `READ ONLY` Tx | `FR-ADM-03`, `FR-AUD-01` | `workspaces`, `portfolios`, `custom_domains`, `domain_verification_attempts`, `ai_usage_ledger`, `audit_logs` |
| `DOC-P5-05` | `GET .../workspaces/{ws_id}/audit-logs`, `GET .../organizations/{org_id}/audit-logs`, `GET /api/v1/admin/audit-logs` | `1. audit` | `audit:read_workspace` / `org:manage` / `platform:support_read` | `FR-AUD-01` | `audit_logs` |
| `DOC-P5-05` | `GET /health/live` & `GET /health/ready` | `core` | Unauthenticated Container Probes | `NFR-REL-02` | `PostgreSQL` (`SELECT 1`) & `Redis` (`PING`) on `/health/ready` |

---

## 3. Verification of 100% `67`-Table Coverage (`DOC-P4-02` Parity Check)

| Module (`1..16`) | Table Count | Physical Tables Verified Across `DOC-P5-02`..`DOC-P5-05` |
|---|---|---|
| `1. audit` | `1` | `audit_logs` |
| `2. identity` | `5` | `users`, `user_credentials`, `oauth_accounts`, `auth_sessions`, `verification_tokens` |
| `3. workspace` | `4` | `workspaces`, `workspace_memberships`, `workspace_invitations`, `workspace_export_jobs` |
| `4. organization` | `5` | `organizations`, `organization_memberships`, `cohorts`, `cohort_placements`, `organization_invitations` |
| `5. authorization` | `0` | *Stateless PDP + Redis `authz:ws:{ws_id}:u:{user_id}` (`GET .../my-permissions`)* |
| `6. billing` | `6` | `billing_plans`, `plan_entitlements`, `workspace_entitlement_overrides`, `subscriptions`, `payment_webhook_events`, `billing_invoices` |
| `7. media` | `2` | `media_assets`, `published_media_pins` |
| `8. templates` | `2` | `templates`, `template_versions` |
| `9. profile` | `19` | `professional_profiles`, `profile_experiences`, `profile_experience_highlights`, `profile_educations`, `profile_skills`, `profile_experience_skills`, `profile_projects`, `profile_project_highlights`, `profile_project_skills`, `profile_project_media`, `profile_certifications`, `profile_publications`, `profile_achievements`, `profile_services`, `profile_testimonials`, `profile_custom_sections`, `profile_custom_section_items`, `profile_social_links`, `profile_import_stagings` |
| `10. cms` | `1` | `cms_review_comments` (+ dashboard & preview projections) |
| `11. portfolio` | `4` | `portfolios`, `portfolio_section_configs`, `portfolio_item_selections`, `portfolio_copy_overrides` |
| `12. publishing` | `5` | `published_versions`, `slug_reservations`, `custom_domains`, `domain_verification_attempts`, `shared_access_links` |
| `13. resume` | `6` | `resumes`, `resume_section_configs`, `resume_item_selections`, `resume_copy_overrides`, `resume_versions`, `resume_export_artifacts` |
| `14. ai` | `3` | `ai_prompt_templates`, `ai_suggestions`, `ai_usage_ledger` |
| `15. analytics` | `2` | `analytics_events`, `portfolio_analytics_daily` |
| `16. admin` | `2` | `system_reserved_handles`, `moderation_cases` |
| **Total** | **`67` Tables** | **100% Mapped (`Zero` orphaned tables, `Zero` cross-module table writes)** |

---

## 4. Configurable API Seams for Unresolved `Open` Questions (Zero Silent Closures)

All `40` `Open` items in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) remain strictly `Open`. Phase 5 isolates every API-adjacent `Open` question behind runtime feature/policy configuration so resolving any question requires **zero breaking `/api/v1` contract rewrites**:

| Open Question IDs | Pending Decision | Phase 5 API Contract Seam |
|---|---|---|
| `OQ-PROD-01` | Primary brand domain | OpenAPI `servers` variable `{platformDomain}` (`DOC-P5-01` Sec. 2.3) and dynamic URL synthesis in `reachable_urls`. |
| `OQ-PROD-02..04` | MVP rollout gating, directory vs `noindex`, locales | Feature flags gate B2B `/organizations/*` or self-serve Mode C registration if sequenced `Phase-Next`; `seo_settings.robots_index` controls indexing; `YYYY-MM` + Unicode UTF-8 enforced everywhere. |
| `OQ-WS-01..04` | OAuth/SSO providers, `1:N` personal workspaces, `1:N` profiles, collaborators | `/api/v1/auth/oauth/{provider}/*` gated per enabled provider; `POST /workspaces` & `POST .../profiles` gated via policy; `/invitations` & `/review-comments` gated on `OQ-WS-04`. |
| `OQ-TPL-01..04` | Starter count, packaging, token depth, patch pinning | `GET /api/v1/templates/{id}/versions/{semver}` serves schema-driven `slot_schema` and `theme_token_schema` dynamically. |
| `OQ-PROF-01..04` | Field rules, resume import, override promotion, rich-text AST | Full `18`-section endpoints + staged `PENDING_USER_REVIEW` `/profile/imports/{id}/commit` + explicit `/copy-overrides/{id}/promote` + `RichTextDocV1` AST validation (`DOC-P5-03`). |
| `OQ-RES-01..04` | `PDF`/`DOCX` formats, layouts, version immutability, AI JD tailoring | `POST .../exports` accepts `export_format: "PDF" | "DOCX"` gated by enabled format list; `AI_TAILOR_RESUME_TO_ROLE` capability supported in `POST .../ai/suggestions`. |
| `OQ-AI-02..04` | MVP capabilities, tier quotas, suggestion TTL | `capability_key` registry, Redis `rl:ai:generate` + `EntitlementServicePort` (`AI_MONTHLY_*`), and `ai_suggestions.expires_at` configurable at runtime (`DOC-P5-05` Sec. 1). |
| `OQ-PUB-01..05` | Multi-portfolio caps, slug cooldowns, snapshot pinning, apex TLS, shared links | `EntitlementServicePort` gates concurrent portfolios; `resolution_outcome = "REDIRECT"` (`308`) handles `COOLDOWN_REDIRECT` and `APEX_REDIRECT`; `/shared-links` & `/public/shared/{token}` isolate `OQ-PUB-05` (`DOC-P5-04`). |
| `OQ-B2B-01..04` | Alumni ownership, org admin review, co-branded domains/templates | Explicit consent in `POST /organizations/invitations/accept`, zero `ORG_ADMIN` write access to `profile_*`, and non-destructive `/detach-alumni` & `/detach` endpoints (`DOC-P5-02` Sec. 5). |
| `OQ-BILL-01..02` | B2C & B2B commercial tiers and pricing | `GET /api/v1/billing/plans` and `GET .../entitlements` serialize data-driven `plan_entitlements` rows (`DOC-P5-05` Sec. 3). |
| `OQ-TECH-05..06` | Transactional email vendor & external APM | Internal `EmailDeliveryPort` and W3C `traceparent` / `X-Request-ID` headers decouple HTTP contracts from vendor choice. |
| `OQ-OPS-01..04` | Privacy regimes, erasure grace SLA, abuse moderation, SLOs | Portable `/exports` ZIP, two-phase `/deletion-requests` (`< 5 min` URL takedown + configurable `scheduled_permanent_purge_at`), and `/public/abuse-reports` + `/admin/moderation-cases` (`DOC-P5-02`, `DOC-P5-05`). |

---

## 5. Mandatory Phase 8-10 Automated API Contract & Security Test Matrix

Every Phase 8-10 implementation PR must execute and pass the following HTTP-level integration tests against the FastAPI ASGI app + PostgreSQL + Redis (`AGENTS.md` Section 6 Definition of Done):

| Test Suite ID | Verification Category | Required Automated Assertion |
|---|---|---|
| `API-CONTRACT-01` | **OpenAPI 3.1 Drift & `extra="forbid"`** | Exporting `openapi.json` matches committed `schema.d.ts` byte-for-byte; sending an undeclared field (`{"role": "WS_OWNER"}` or `{"workspace_id": "..."}`) to any `POST`/`PATCH` endpoint returns `422 VALIDATION_ERROR`. |
| `API-AUTH-01` | **Unauthenticated & Revoked Session Rejection** | Every route outside allowlisted public/webhook/health paths returns `401 AUTH_SESSION_REQUIRED` when `__Host-pb_session` is missing, expired, logged out, or invalidated by `POST /api/v1/users/me/password` (`session_epoch` bump). |
| `API-CSRF-01` | **CSRF & Origin Enforcement** | Browser cookie-authenticated `POST/PUT/PATCH/DELETE` requests missing `X-CSRF-Token` or carrying an untrusted `Origin` fail with `403 CSRF_TOKEN_INVALID` with zero DB writes. |
| `API-ISO-01` | **Horizontal Cross-Workspace IDOR (`ADR-003`)** | `User A` (`WS_OWNER` of `Workspace A`) calling any `GET/POST/PUT/PATCH/DELETE` under `/api/v1/workspaces/{workspace_B_id}/*` receives `404 WORKSPACE_NOT_FOUND` with zero data leakage or mutation. |
| `API-ISO-02` | **Cross-Workspace Foreign-Key Injection** | `User A` passing `Workspace B`'s `media_asset_id`, `skill_id`, or `experience_id` into `Workspace A`'s `Profile`, `Portfolio`, `Resume`, or `AISuggestion` request receives `422 CROSS_WORKSPACE_REFERENCE_INVALID`. |
| `API-RBAC-01` | **Collaborator, B2B Org Admin & Support Admin Boundaries** | `WS_REVIEWER` cannot mutate drafts or publish (`403 INSUFFICIENT_ROLE_PERMISSION`); `ORG_ADMIN` cannot call `PATCH /workspaces/{student_ws}/profile`; `SUPPORT_ADMIN` lacks step-up/ticket headers -> `403`/`400`, and cannot mutate any row (`READ ONLY` tx). |
| `API-CONC-01` | **Optimistic Concurrency & Idempotency Replay** | Stale `If-Match` / `version` returns `409 CONCURRENCY_VERSION_MISMATCH`; replaying `POST .../publish` or `POST .../ai/suggestions` with identical `Idempotency-Key` returns `Idempotency-Replayed: true` without creating a second snapshot or LLM call. |
| `API-AI-01` | **Mandatory Human Approval Gate (`ADR-005`, `INV-06`)** | Calling `POST .../ai/suggestions` leaves target `Profile`/`Portfolio`/`Resume` fields unchanged; `POST .../reject` leaves target unchanged; `POST .../publish` never includes `PENDING_REVIEW` suggestion text; only `approve` or `edit-and-approve` updates the target field and writes `audit_logs`. |
| `API-AI-02` | **Anti-Fabrication Enforcement (`INV-07`)** | Empty/`< 15` char source notes return `422 AI_INSUFFICIENT_SOURCE_FACTS`; mocked LLM output inventing `"42%"` or `"[Insert Metric]"` absent from source facts is blocked with `422 AI_FABRICATION_BLOCKED` and never enters `PENDING_REVIEW`. |
| `API-PUB-01` | **Draft vs `PublishedVersion` & Media Visibility (`ADR-006`)** | `GET /api/v1/public/portfolios/resolve` returns `404` for `DRAFT_PRIVATE`, unpublished, or `SUSPENDED_MODERATION` portfolios; editing `ProfessionalProfile` after publish does not alter `/resolve` payload until `POST .../publish`; `QUARANTINED` or draft-only `MediaAssets` are inaccessible publicly. |
| `API-DOM-01` | **Custom Domain Anti-Hijack & Tier 2 TLS Allow Gate** | Registering `www.example.com` in `PENDING_DNS` returns `404` on `/public/portfolios/resolve` and `403` on `/internal/v1/domains/tls-allow` and makes zero `acm:RequestCertificate` calls until cryptographic `TXT` + `CNAME` verification succeeds. |
| `API-BILL-01` | **Webhook HMAC Verification & Replay Idempotency (`ADR-011`)** | Forged or stale-timestamp payloads to `/api/v1/webhooks/razorpay` and `/api/v1/webhooks/stripe` return `400 WEBHOOK_SIGNATURE_INVALID`; replaying a valid signed event returns `200 OK` (`duplicate: true`) with zero duplicate state transitions. |
