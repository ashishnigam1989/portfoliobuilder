# Phase 5: Identity, Auth, Workspaces, RBAC, and B2B Organization APIs

**Document ID:** `DOC-P5-02`  
**Phase:** Phase 5 - API & Integration Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-001`, `ADR-003`, `ADR-007`, `ADR-008`; Submitted for Phase 5 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`01-API-Architecture-and-OpenAPI-Standards.md`](01-API-Architecture-and-OpenAPI-Standards.md), [`03-Roles-and-Permissions-Matrix.md`](../02-product-requirements/03-Roles-and-Permissions-Matrix.md), [`03-Auth-RBAC-and-Workspace-Isolation-Architecture.md`](../03-system-architecture/03-Auth-RBAC-and-Workspace-Isolation-Architecture.md), [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](../04-database-design/02-PostgreSQL-Schema-and-Table-Dictionary.md), [`06-Migrations-Partitioning-Retention-and-Compliance.md`](../04-database-design/06-Migrations-Partitioning-Retention-and-Compliance.md)

---

## 1. Scope and Epistemic Discipline

This specification defines the complete OpenAPI 3.1 endpoint contracts, request/response schemas, security preconditions, and sequence flows for:
1. **`identity` Module (`FR-IDN-01..04`):** Self-serve registration (with atomic default `Workspace` + `ProfessionalProfile` provisioning), login, logout, revocable `HttpOnly` sessions, password recovery, 30-minute step-up elevation, pluggable OAuth/SSO callbacks (`OQ-WS-01`), account settings, and GDPR / India DPDP two-phase account erasure (`OQ-OPS-02`).
2. **`authorization` Module (`FR-AUTHZ-01..03`, `ADR-003`):** Canonical server-enforced permission taxonomy (`DOC-P2-03`) and effective workspace permission introspection.
3. **`workspace` & `cms` Collaboration (`FR-WS-01..03`, `FR-CMS-01`):** `Workspace` CRUD, dashboard aggregation, collaborator invitations & role management (`OQ-WS-04`), mentor/reviewer structured comments (`UJ-09`), GDPR/DPDP portable ZIP archive exports, and two-phase workspace takedown/erasure.
4. **`organization` Module (`FR-ORG-01..04`):** B2B `Organization` and `Cohort` management, bulk roster invitations, placement readiness review (`OQ-B2B-02`), and non-destructive personal-workspace career portability / alumni detachment (`OQ-B2B-01`).

---

## 2. Canonical Server-Side RBAC Permission Keys (`Authorization` Module)

Every authenticated tenant or institutional endpoint binds an explicit permission key evaluated server-side by `AuthorizationFacade` (`DOC-P2-03`, `DOC-P3-03` Sec. 4.1). Client UI may read `effective_permissions` only to toggle button states, never as an access control boundary.

| Scope | Permission Key | Granted Roles (`DOC-P2-03`) | Conditional / Audit Notes |
|---|---|---|---|
| `Workspace` | `workspace:read` | `WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER` | `WS_EDITOR` / `WS_REVIEWER` conditional on `OQ-WS-04` (or active `cohort_placements` review consent for `ORG_REVIEWER`). |
| `Workspace` | `workspace:manage_settings` | `WS_OWNER` | Updates workspace display name & settings. |
| `Workspace` | `workspace:manage_members` | `WS_OWNER` | Invites/revokes collaborators (`Conditional on OQ-WS-04`, audited). |
| `Workspace` | `workspace:export_data` | `WS_OWNER` | Requires 30m step-up freshness; emits `audit_logs` entry (`FR-WS-03`). |
| `Workspace` | `workspace:delete` | `WS_OWNER` | Requires 30m step-up freshness; synchronous URL takedown + `audit_logs` (`FR-WS-03`). |
| `Workspace` | `profile:read` | `WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER`, consented `ORG_REVIEWER` | Never exposes raw account credentials or billing metadata. |
| `Workspace` | `profile:write` | `WS_OWNER`, `WS_EDITOR` (`OQ-WS-04`) | `ORG_ADMIN` is **strictly denied** (`OQ-B2B-01` personal career integrity). |
| `Workspace` | `portfolio:read_draft` | `WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER`, consented `ORG_REVIEWER` | Authorizes Studio draft config & multi-device draft preview (`FR-CMS-03`). |
| `Workspace` | `portfolio:write_draft` | `WS_OWNER`, `WS_EDITOR` (`OQ-WS-04`) | Edits sections, selections, theme tokens, SEO, and copy overrides. |
| `Workspace` | `portfolio:publish` | `WS_OWNER` | Creates `PublishedVersion`, rolls back, or unpublishes (`ADR-006`, audited). |
| `Workspace` | `domain:manage` | `WS_OWNER` | Claims slugs, registers/verifies/removes `CustomDomain` (`ADR-006`, audited). |
| `Workspace` | `resume:read` / `resume:write` | Read: `WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER`, consented `ORG_REVIEWER`; Write: `WS_OWNER`, `WS_EDITOR` | Manages `Resume` configs, `ResumeVersion` snapshots, and PDF/DOCX exports. |
| `Workspace` | `ai:generate` / `ai:decide` | `WS_OWNER`, `WS_EDITOR` (`OQ-WS-04`) | Requests `AISuggestion` and executes `Approve / Edit+Approve / Reject` (`ADR-005`). |
| `Workspace` | `media:read` / `media:write` | Read: `WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER`; Write: `WS_OWNER`, `WS_EDITOR` | Mints presigned S3 upload/download URLs (`FR-MED-01..02`). |
| `Workspace` | `review:comment` | `WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER`, consented `ORG_REVIEWER` | Posts/resolves `cms_review_comments` (`UJ-09`). |
| `Workspace` | `billing:manage_workspace` | `WS_OWNER` | Manages personal workspace subscription & invoices (`ADR-011`, audited). |
| `Workspace` | `audit:read_workspace` | `WS_OWNER` | Reads tenant-scoped security activity log (`FR-AUD-01`). |
| `Organization` | `org:read` / `org:manage` | Read: `ORG_ADMIN`, `ORG_REVIEWER`; Manage: `ORG_ADMIN` | Manages institutional settings, cohorts, bulk invites, alumni detachment (`FR-ORG-01..04`). |
| `Organization` | `org:review_cohort` | `ORG_ADMIN`, `ORG_REVIEWER` | Views consented cohort readiness and updates placement review state (`OQ-B2B-02`). |
| `Organization` | `billing:manage_org` | `ORG_ADMIN` | Manages B2B seat/cohort subscriptions (`OQ-BILL-02`, audited). |
| `Platform` | `platform:admin` | `PLATFORM_ADMIN` (`users.platform_role`) | Requires 30m step-up + `X-Admin-Ticket-Id` & `X-Admin-Reason-Code` (`FR-ADM-01..02`). |
| `Platform` | `platform:support_read` | `SUPPORT_ADMIN`, `PLATFORM_ADMIN` | Hardware `SET TRANSACTION READ ONLY` + 30m step-up + `X-Admin-Ticket-Id` (`FR-ADM-03`). |

---

## 3. Authentication & Account Lifecycle Endpoints (`identity` Module)

### 3.1 Endpoint Summary Table

| Method & Path | `operationId` | Auth / CSRF | Rate Bucket | Success | Tables Written / Read |
|---|---|---|---|---|---|
| `POST /api/v1/auth/register` | `identity_register_user` | Public | `rl:auth:register` | `201 Created` | `users`, `user_credentials`, `verification_tokens`, `auth_sessions`, `workspaces`, `workspace_memberships`, `professional_profiles`, `audit_logs` |
| `POST /api/v1/auth/email-verification/confirm` | `identity_confirm_email` | Public | `rl:auth:login` | `200 OK` | `verification_tokens`, `users`, `audit_logs` |
| `POST /api/v1/auth/email-verification/resend` | `identity_resend_verification` | Cookie + CSRF | `rl:auth:register` | `202 Accepted` | `verification_tokens` |
| `POST /api/v1/auth/login` | `identity_login_password` | Public | `rl:auth:login` | `200 OK` | `users`, `user_credentials`, `auth_sessions`, `audit_logs` |
| `POST /api/v1/auth/logout` | `identity_logout_current` | Cookie + CSRF | `rl:studio:write` | `204 No Content` | `auth_sessions`, `audit_logs` |
| `POST /api/v1/auth/logout-all` | `identity_logout_all_sessions` | Cookie + CSRF | `rl:studio:write` | `200 OK` | `users` (`session_epoch`), `auth_sessions`, `audit_logs` |
| `GET /api/v1/auth/session` | `identity_get_current_session` | Cookie | `rl:studio:read` | `200 OK` | `auth_sessions`, `users`, `workspace_memberships` |
| `POST /api/v1/auth/password-reset/request` | `identity_request_password_reset` | Public | `rl:auth:login` | `202 Accepted` | `users` (lookup), `verification_tokens` |
| `POST /api/v1/auth/password-reset/confirm` | `identity_confirm_password_reset` | Public | `rl:auth:login` | `200 OK` | `verification_tokens`, `user_credentials`, `users`, `auth_sessions`, `audit_logs` |
| `POST /api/v1/auth/step-up/challenge` | `identity_issue_step_up_challenge` | Cookie + CSRF | `rl:auth:login` | `202 Accepted` | `verification_tokens` (`STEP_UP_CHALLENGE`) |
| `POST /api/v1/auth/step-up/verify` | `identity_verify_step_up` | Cookie + CSRF | `rl:auth:login` | `200 OK` | `user_credentials` / `verification_tokens`, `auth_sessions`, `audit_logs` |
| `GET /api/v1/auth/oauth/{provider}/authorize` | `identity_oauth_authorize` | Public / Cookie | `rl:auth:login` | `200 OK` | Redis `oauth:state:{nonce}` (`OQ-WS-01` seam) |
| `POST /api/v1/auth/oauth/{provider}/callback` | `identity_oauth_callback` | Public | `rl:auth:login` | `200 OK` | `users`, `oauth_accounts`, `auth_sessions`, `workspaces`, `professional_profiles`, `audit_logs` |
| `GET /api/v1/users/me` | `identity_get_me` | Cookie | `rl:studio:read` | `200 OK` | `users`, `oauth_accounts` |
| `PATCH /api/v1/users/me` | `identity_update_me` | Cookie + CSRF + `If-Match` | `rl:studio:write` | `200 OK` | `users`, `audit_logs` |
| `POST /api/v1/users/me/password` | `identity_change_password` | Cookie + CSRF + Step-Up | `rl:auth:login` | `200 OK` | `user_credentials`, `users` (`session_epoch`), `auth_sessions`, `audit_logs` |
| `GET /api/v1/users/me/sessions` | `identity_list_my_sessions` | Cookie | `rl:studio:read` | `200 OK` | `auth_sessions` |
| `DELETE /api/v1/users/me/sessions/{session_id}` | `identity_revoke_session` | Cookie + CSRF | `rl:studio:write` | `204 No Content` | `auth_sessions`, `audit_logs` |
| `DELETE /api/v1/users/me/oauth-accounts/{oauth_account_id}` | `identity_unlink_oauth_account` | Cookie + CSRF + Step-Up | `rl:studio:write` | `204 No Content` | `oauth_accounts`, `user_credentials` (verifies `>= 1` auth factor remains), `audit_logs` |
| `POST /api/v1/users/me/deletion-requests` | `identity_request_account_deletion` | Cookie + CSRF + Step-Up + `Idempotency-Key` | `rl:studio:write` | `202 Accepted` | `users`, `workspaces`, `portfolios`, `slug_reservations`, `custom_domains`, `auth_sessions`, `audit_logs` |
| `POST /api/v1/users/me/deletion-requests/cancel` | `identity_cancel_account_deletion` | Public (Recovery Token) or Cookie | `rl:auth:login` | `200 OK` | `users`, `workspaces`, `audit_logs` |

### 3.2 Key Endpoint Contracts & JSON Payloads

#### A. Self-Serve Registration (`POST /api/v1/auth/register` - `FR-IDN-01`, `FR-WS-01`, `UJ-01`)
Atomically creates `User`, hashes password with `Argon2id`, provisions the user's isolated personal `Workspace` (`WS_OWNER`), initializes the primary `ProfessionalProfile` shell, issues `__Host-pb_session` (`Set-Cookie`), and dispatches a verification email via `EmailDeliveryPort` (`OQ-TECH-05`).
- **Anti-Enumeration Rule:** If `email` already exists, FastAPI executes a constant-time dummy `Argon2id` hash and dispatches an out-of-band "existing account sign-in reminder" email rather than leaking account existence on unauthenticated registration probes, **or** returns `409 EMAIL_REGISTRATION_CONFLICT` only when protected by CAPTCHA/rate-limit policy (configured uniformly in `Identity` settings; baseline spec uses generic `202` / safe verification gate for unverified email). When creating a fresh account, `201 Created` sets `__Host-pb_session` in `PENDING_VERIFICATION` state (allowing immediate Studio profile authoring while gating public `Publish` until `email_verified_at IS NOT NULL`).

**Request (`POST /api/v1/auth/register`):**

```json
{
  "email": "meera.sharma@example.com",
  "password": "<USER_PASSWORD_PLACEHOLDER>",
  "full_name": "Meera Sharma",
  "initial_career_stage": "FRESHER"
}
```

**Response (`201 Created`, sets `Set-Cookie: __Host-pb_session=...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1209600`):**

```json
{
  "user": {
    "id": "0193df50-0001-7000-8000-000000000001",
    "email_display": "meera.sharma@example.com",
    "full_name": "Meera Sharma",
    "email_verified": false,
    "status": "PENDING_VERIFICATION",
    "platform_role": null,
    "version": 1,
    "created_at": "2026-12-19T14:00:00Z"
  },
  "session": {
    "session_id": "0193df50-0002-7000-8000-000000000002",
    "csrf_token": "<SESSION_HMAC_CSRF_TOKEN>",
    "expires_at": "2027-01-02T14:00:00Z",
    "step_up_verified_at": "2026-12-19T14:00:00Z"
  },
  "default_workspace": {
    "id": "0193df50-0003-7000-8000-000000000003",
    "slug": "meera-sharma-ws1",
    "display_name": "Meera Sharma's Workspace",
    "workspace_kind": "PERSONAL",
    "role": "WS_OWNER",
    "primary_profile_id": "0193df50-0004-7000-8000-000000000004"
  }
}
```

#### B. Password Sign-In & Session Bootstrap (`POST /api/v1/auth/login` & `GET /api/v1/auth/session`)

**Request (`POST /api/v1/auth/login`):**

```json
{
  "email": "meera.sharma@example.com",
  "password": "<USER_PASSWORD_PLACEHOLDER>"
}
```
- **Errors:** `401 AUTH_INVALID_CREDENTIALS` (identical message whether email is unknown or password mismatches), `403 AUTH_ACCOUNT_LOCKED_OR_SUSPENDED` (with `Retry-After` when `user_credentials.locked_until > now()`), `429 RATE_LIMIT_EXCEEDED`.

#### C. Pluggable OAuth2 / OIDC / Enterprise SSO Seam (`OQ-WS-01`)
1. `GET /api/v1/auth/oauth/{provider}/authorize?redirect_after=/workspaces&organization_slug=iit-bombay` (`provider`: `GOOGLE | GITHUB | LINKEDIN | OIDC_ENTERPRISE | SAML_ENTERPRISE`):
   - Validates that `{provider}` is enabled in runtime feature configuration (`OQ-WS-01`; returns `404 PROVIDER_NOT_ENABLED` if disabled).
   - Generates PKCE `code_verifier` + `code_challenge` (`S256`) and 256-bit `state` nonce stored in Redis `pb:{env}:v1:oauth:state:{state}` (`TTL = 600s`), returning `{ "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?..." }`.
2. `POST /api/v1/auth/oauth/{provider}/callback`:
   - Body: `{ "code": "...", "state": "..." }`.
   - Atomically consumes Redis `GETDEL oauth:state:{state}` (preventing replay), exchanges authorization code with provider using PKCE `code_verifier`, links or creates `users` + `oauth_accounts` (and personal `Workspace` if first sign-in), sets `__Host-pb_session`, and writes `audit_logs` (`action_key = "identity.oauth.authenticated"`).

#### D. Step-Up Verification (`POST /api/v1/auth/step-up/verify` - `DOC-P3-03` Sec. 7)

**Request (`POST /api/v1/auth/step-up/verify`):**

```json
{
  "method": "PASSWORD",
  "password": "<USER_PASSWORD_PLACEHOLDER>",
  "challenge_code": null
}
```

**Response (`200 OK`):**

```json
{
  "step_up_verified_at": "2026-12-19T14:30:00Z",
  "step_up_valid_until": "2026-12-19T15:00:00Z",
  "step_up_token": "<STEP_UP_PROOF_TOKEN>"
}
```

---

## 4. Workspace, Collaborator RBAC, Dashboard, and Portability Endpoints (`workspace` & `cms` Modules)

### 4.1 Endpoint Summary Table

| Method & Path | `operationId` |Owning Module | Required Permission | Success | Tables Accessed |
|---|---|---|---|---|---|
| `GET /api/v1/workspaces` | `workspace_list_mine` | `3. workspace` | Authenticated User | `200 OK` | `workspace_memberships`, `workspaces`, `organizations` |
| `POST /api/v1/workspaces` | `workspace_create` | `3. workspace` | Authenticated User + `EntitlementServicePort` (`OQ-WS-02`) | `201 Created` | `workspaces`, `workspace_memberships`, `professional_profiles`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}` | `workspace_get` | `3. workspace` | `workspace:read` | `200 OK` | `workspaces`, `workspace_memberships`, `cohort_placements` |
| `PATCH /api/v1/workspaces/{workspace_id}` | `workspace_update` | `3. workspace` | `workspace:manage_settings` + `If-Match` | `200 OK` | `workspaces`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/my-permissions` | `authz_get_my_workspace_permissions` | `5. authorization` | `workspace:read` | `200 OK` | `workspace_memberships`, `subscriptions`, `plan_entitlements`, `workspace_entitlement_overrides` |
| `GET /api/v1/workspaces/{workspace_id}/dashboard` | `cms_get_workspace_dashboard` | `10. cms` | `workspace:read` | `200 OK` | Reads via `ProfileFacade`, `PortfolioFacade`, `ResumeFacade`, `AIFacade` (`FR-CMS-01`) |
| `GET /api/v1/workspaces/{workspace_id}/members` | `workspace_list_members` | `3. workspace` | `workspace:read` | `200 OK` | `workspace_memberships`, `users` |
| `PATCH /api/v1/workspaces/{workspace_id}/members/{membership_id}` | `workspace_update_member_role` | `3. workspace` | `workspace:manage_members` + `If-Match` | `200 OK` | `workspace_memberships`, `audit_logs` + Redis `DEL authz:ws:*` |
| `DELETE /api/v1/workspaces/{workspace_id}/members/{membership_id}` | `workspace_remove_member` | `3. workspace` | `workspace:manage_members` (or self leave if not sole `WS_OWNER`) | `204 No Content` | `workspace_memberships`, `audit_logs` + Redis `DEL authz:ws:*` |
| `POST /api/v1/workspaces/{workspace_id}/invitations` | `workspace_create_invitation` | `3. workspace` | `workspace:manage_members` (`OQ-WS-04`) + `Idempotency-Key` | `201 Created` | `workspace_invitations`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/invitations` | `workspace_list_invitations` | `3. workspace` | `workspace:manage_members` | `200 OK` | `workspace_invitations` |
| `DELETE /api/v1/workspaces/{workspace_id}/invitations/{invitation_id}` | `workspace_revoke_invitation` | `3. workspace` | `workspace:manage_members` | `204 No Content` | `workspace_invitations`, `audit_logs` |
| `POST /api/v1/workspaces/invitations/accept` | `workspace_accept_invitation` | `3. workspace` | Cookie + CSRF | `200 OK` | `workspace_invitations`, `workspace_memberships`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/review-comments` | `cms_list_review_comments` | `10. cms` | `workspace:read` | `200 OK` | `cms_review_comments`, `users` |
| `POST /api/v1/workspaces/{workspace_id}/review-comments` | `cms_create_review_comment` | `10. cms` | `review:comment` (`OQ-WS-04`, `OQ-B2B-02`) | `201 Created` | `cms_review_comments`, `audit_logs` |
| `PATCH /api/v1/workspaces/{workspace_id}/review-comments/{comment_id}` | `cms_update_review_comment` | `10. cms` | `review:comment` + `If-Match` | `200 OK` | `cms_review_comments` |
| `POST /api/v1/workspaces/{workspace_id}/exports` | `workspace_request_export` | `3. workspace` | `workspace:export_data` + Step-Up + `Idempotency-Key` | `202 Accepted` | `workspace_export_jobs`, `audit_logs` + `ARQ` `generate_workspace_export` |
| `GET /api/v1/workspaces/{workspace_id}/exports` | `workspace_list_exports` | `3. workspace` | `workspace:export_data` | `200 OK` | `workspace_export_jobs` |
| `GET /api/v1/workspaces/{workspace_id}/exports/{export_job_id}/download` | `workspace_download_export` | `3. workspace` | `workspace:export_data` | `200 OK` | `workspace_export_jobs`, `audit_logs` + S3 `60s` Presigned GET |
| `POST /api/v1/workspaces/{workspace_id}/deletion-requests` | `workspace_request_deletion` | `3. workspace` | `workspace:delete` + Step-Up + `Idempotency-Key` | `202 Accepted` | `workspaces`, `portfolios`, `slug_reservations`, `custom_domains`, `audit_logs` |
| `POST /api/v1/workspaces/{workspace_id}/deletion-requests/cancel` | `workspace_cancel_deletion` | `3. workspace` | `workspace:delete` | `200 OK` | `workspaces`, `audit_logs` |
| `POST /api/v1/workspaces/{workspace_id}/organization-affiliations/{placement_id}/detach` | `org_member_self_detach_affiliation` | `4. organization` | `workspace:manage_settings` (`WS_OWNER`) | `200 OK` | `cohort_placements` (`detached_at`), `workspaces` (`sponsoring_org_id = NULL`), `audit_logs` |

### 4.2 Detailed Workspace Dashboard & Portability Payloads

#### A. Unified Workspace Studio Dashboard (`GET /api/v1/workspaces/{workspace_id}/dashboard` - `FR-CMS-01`)
```json
{
  "workspace": {
    "id": "0193df50-0003-7000-8000-000000000003",
    "slug": "meera-sharma-ws1",
    "display_name": "Meera Sharma's Workspace",
    "workspace_kind": "PERSONAL",
    "my_role": "WS_OWNER",
    "sponsoring_organization": {
      "organization_id": "0193df55-0010-7000-8000-000000000010",
      "display_name": "National Institute of Technology Placement Cell",
      "cohort_name": "Class of 2027 - CSE",
      "readiness_status": "IN_PROGRESS"
    }
  },
  "profile_summary": {
    "profile_id": "0193df50-0004-7000-8000-000000000004",
    "full_name": "Meera Sharma",
    "headline": "Final-Year CS Undergraduate & Data Engineering Intern",
    "career_stage": "STUDENT",
    "completeness_score": 82,
    "next_recommended_actions": [
      {
        "action_code": "ADD_PROJECT_CASE_STUDY_LINK",
        "section_key": "PROJECTS",
        "label": "Add a repository or live demo link to at least one capstone project"
      }
    ],
    "updated_at": "2026-12-19T14:20:00Z"
  },
  "portfolios_summary": {
    "total_count": 1,
    "published_count": 1,
    "items": [
      {
        "id": "0193df60-0100-7000-8000-000000000100",
        "title": "Software & Data Portfolio",
        "visibility_mode": "PUBLISHED_PUBLIC",
        "active_slug": "meera-sharma",
        "primary_live_url": "https://meera-sharma.portfoliobuilder.example",
        "custom_domain_status": null,
        "has_unpublished_draft_changes": true,
        "last_published_at": "2026-12-19T13:55:00Z"
      }
    ]
  },
  "resumes_summary": {
    "total_count": 2,
    "recent_items": [
      {
        "id": "0193df62-0200-7000-8000-000000000200",
        "title": "Data Analyst - Campus Placements",
        "target_role_title": "Associate Data Analyst",
        "latest_version_number": 2,
        "updated_at": "2026-12-19T14:15:00Z"
      }
    ]
  },
  "ai_activity_summary": {
    "pending_review_count": 1,
    "monthly_requests_used": 4,
    "monthly_requests_limit": 100
  },
  "open_review_comments_count": 2
}
```

#### B. GDPR / India DPDP Portable Export & Two-Phase Workspace Erasure (`FR-WS-03`, `DOC-P4-06` Sec. 5)
1. **Trigger Portable Archive (`POST /api/v1/workspaces/{workspace_id}/exports`):**
   - Requires `WS_OWNER` + 30-minute step-up freshness + `Idempotency-Key`.
   - Returns `202 Accepted`:
     ```json
     {
       "export_job_id": "0193df88-3333-7000-8000-000000000333",
       "workspace_id": "0193df50-0003-7000-8000-000000000003",
       "status": "QUEUED",
       "created_at": "2026-12-19T14:45:00Z",
       "expires_at": null
     }
     ```
   - Once `ARQ` task `generate_workspace_export` marks `status = "READY"`, `GET .../exports/{export_job_id}/download` verifies `WS_OWNER` and mints a `60s` S3 presigned GET URL (`Content-Disposition: attachment; filename="workspace-export-meera-sharma.zip"`).
2. **Initiate Two-Phase Erasure (`POST /api/v1/workspaces/{workspace_id}/deletion-requests`):**
   - Body: `{ "confirmation_slug": "meera-sharma-ws1", "reason": "NO_LONGER_NEEDED" }`.
   - **Synchronous Phase A (`< 1s`):** Transitions `workspaces.status = 'PENDING_DELETION'`, sets all `portfolios.visibility_mode = 'DRAFT_PRIVATE'`, releases `slug_reservations`, marks `custom_domains.status = 'REVOKED'`, unlinks Redis `pub:*` snapshot keys, and enqueues high-priority `invalidate_edge_caches` (`< 5 min` CloudFront purge SLA, `NFR-PRIV-03`).
   - Returns `202 Accepted`:
     ```json
     {
       "workspace_id": "0193df50-0003-7000-8000-000000000003",
       "status": "PENDING_DELETION",
       "public_urls_unpublished": true,
       "deletion_requested_at": "2026-12-19T14:50:00Z",
       "scheduled_permanent_purge_at": "2027-01-02T14:50:00Z"
     }
     ```
   - *(Note: Exact `scheduled_permanent_purge_at` grace window is driven by `RetentionPolicyConfig` pending `OQ-OPS-02`.)*

---

## 5. B2B Institutional Organizations, Cohorts, Rosters, and Career Portability (`organization` Module)

*(Note: B2B Organization endpoints are backed by Phase 4 schema tables `organizations`, `organization_memberships`, `cohorts`, `cohort_placements`, and `organization_invitations`, keeping `OQ-B2B-01..04` rollout and policy flags configurable without schema or API breaking changes.)*

### 5.1 Endpoint Summary Table

| Method & Path | `operationId` | Required Permission | Success | Tables Accessed |
|---|---|---|---|---|
| `GET /api/v1/organizations` | `org_list_mine` | Authenticated User | `200 OK` | `organization_memberships`, `organizations` |
| `POST /api/v1/organizations` | `org_create` | Authenticated User + Feature Gate (`OQ-B2B-04`) | `201 Created` | `organizations`, `organization_memberships` (`ORG_ADMIN`), `audit_logs` |
| `GET /api/v1/organizations/{organization_id}` | `org_get` | `org:read` | `200 OK` | `organizations` |
| `PATCH /api/v1/organizations/{organization_id}` | `org_update` | `org:manage` + `If-Match` | `200 OK` | `organizations`, `audit_logs` |
| `GET /api/v1/organizations/{organization_id}/members` | `org_list_members` | `org:read` | `200 OK` (`CursorPage`) | `organization_memberships`, `users` |
| `PATCH /api/v1/organizations/{organization_id}/members/{membership_id}` | `org_update_member_role` | `org:manage` + `If-Match` | `200 OK` | `organization_memberships`, `audit_logs` |
| `POST /api/v1/organizations/{organization_id}/cohorts` | `org_create_cohort` | `org:manage` + `Idempotency-Key` | `201 Created` | `cohorts`, `audit_logs` |
| `GET /api/v1/organizations/{organization_id}/cohorts` | `org_list_cohorts` | `org:read` | `200 OK` (`CursorPage`) | `cohorts` |
| `PATCH /api/v1/organizations/{organization_id}/cohorts/{cohort_id}` | `org_update_cohort` | `org:manage` + `If-Match` | `200 OK` | `cohorts`, `audit_logs` |
| `POST /api/v1/organizations/{organization_id}/invitations/bulk` | `org_bulk_invite_roster` | `org:manage` + `Idempotency-Key` | `202 Accepted` | `organization_invitations`, `audit_logs` + `ARQ` `process_bulk_cohort_invites` |
| `GET /api/v1/organizations/{organization_id}/invitations` | `org_list_invitations` | `org:manage` | `200 OK` (`CursorPage`) | `organization_invitations` |
| `POST /api/v1/organizations/invitations/accept` | `org_accept_invitation` | Cookie + CSRF | `200 OK` | `organization_invitations`, `organization_memberships`, `cohort_placements`, `workspaces`, `audit_logs` |
| `GET /api/v1/organizations/{organization_id}/cohorts/{cohort_id}/readiness-summary` | `org_get_cohort_readiness_summary` | `org:review_cohort` (`FR-ORG-04`) | `200 OK` | `cohort_placements`, `professional_profiles` (aggregate stats only) |
| `GET /api/v1/organizations/{organization_id}/cohorts/{cohort_id}/placements` | `org_list_cohort_placements` | `org:review_cohort` | `200 OK` (`CursorPage`) | `cohort_placements`, `users`, `workspaces`, `professional_profiles` (completeness metadata) |
| `PATCH /api/v1/organizations/{organization_id}/cohorts/{cohort_id}/placements/{placement_id}` | `org_update_placement_review` | `org:review_cohort` + `If-Match` | `200 OK` | `cohort_placements`, `audit_logs` |
| `POST /api/v1/organizations/{organization_id}/cohorts/{cohort_id}/detach-alumni` | `org_detach_graduated_cohort` | `org:manage` + `Idempotency-Key` | `200 OK` | `cohorts`, `cohort_placements` (`detached_at`), `organization_memberships` (`ALUMNI_DETACHED`), `workspaces` (`sponsoring_org_id = NULL`), `audit_logs` |

### 5.2 Consented Cohort Enrollment & Lifelong Career Portability Flow (`UJ-08`, `OQ-B2B-01`)

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Placement Director (ORG_ADMIN)
    actor Student as Graduating Student (WS_OWNER)
    participant API as FastAPI (Organization + Workspace)
    participant PG as RDS PostgreSQL

    Admin->>API: POST /api/v1/organizations/{orgId}/invitations/bulk<br/>(cohort_id, entries: [{email, org_role: "ORG_MEMBER"}])
    API->>PG: Check B2B seat entitlement + INSERT organization_invitations (idempotent)
    API-->>Admin: 202 Accepted (batch_upload_id, queued_count)

    Student->>API: POST /api/v1/organizations/invitations/accept<br/>{token, affiliated_workspace_id, grant_reviewer_visibility_consent: true}
    API->>PG: Verify Student is WS_OWNER of affiliated_workspace_id;<br/>INSERT organization_memberships + INSERT cohort_placements(consent_granted_at=now())
    API-->>Student: 200 OK (Personal Workspace ownership stays WS_OWNER; ORG_ADMIN cannot edit Profile)

    Note over Admin,Student: Graduation / Offboarding Transition (FR-ORG-03, OQ-B2B-01)
    Admin->>API: POST /api/v1/organizations/{orgId}/cohorts/{cohortId}/detach-alumni
    API->>PG: Atomic UoW:<br/>1. cohort_placements.detached_at = now()<br/>2. organization_memberships.status = 'ALUMNI_DETACHED'<br/>3. workspaces.sponsoring_org_id = NULL<br/>(Zero Profile, Portfolio, or Resume rows deleted!)
    API-->>Admin: 200 OK (detached_member_count, seats_reclaimed)
```

#### Cohort Placement Acceptance Payload (`POST /api/v1/organizations/invitations/accept`)

**Request:**

```json
{
  "invitation_token": "<ORG_INVITATION_TOKEN>",
  "affiliated_workspace_id": "0193df50-0003-7000-8000-000000000003",
  "grant_cohort_readiness_and_reviewer_consent": true
}
```

**Response (`200 OK`):**

```json
{
  "organization_id": "0193df55-0010-7000-8000-000000000010",
  "cohort_id": "0193df56-0020-7000-8000-000000000020",
  "placement_id": "0193df57-0030-7000-8000-000000000030",
  "affiliated_workspace_id": "0193df50-0003-7000-8000-000000000003",
  "personal_ownership_preserved": true,
  "readiness_status": "ONBOARDING",
  "consent_granted_at": "2026-12-19T14:55:00Z"
}
```
