# Phase 3: Authentication, RBAC, and Multi-Tenant Workspace Isolation Architecture

**Document ID:** `DOC-P3-03`  
**Phase:** Phase 3 - System Architecture Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-003`, `ADR-007`, `ADR-008`; Submitted for Phase 3 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-003`](../00-project-management/01-Architecture-Decision-Log.md#adr-003-workspace-as-server-side-ownership-and-authorization-boundary), [`.cursor/rules/03-security-rules.mdc`](../../.cursor/rules/03-security-rules.mdc), [`03-Roles-and-Permissions-Matrix.md`](../02-product-requirements/03-Roles-and-Permissions-Matrix.md)

---

## 1. Security Boundary Mandate (`Confirmed` via `ADR-003`)

In Portfolio Builder, **`Workspace` is the non-negotiable server-side ownership, data-scoping, and authorization boundary** across both self-serve B2C personal accounts and B2B institutional deployments.

Because `Next.js` has zero direct database access (`ADR-007`), **`Python FastAPI` is the sole policy enforcement point (PEP) and policy decision point (PDP)** for all authenticated reads, mutations, uploads, exports, domain operations, and AI workflows. Client-supplied `workspaceId`, `organizationId`, `userId`, or role hints in URLs, headers, cookies, or request bodies are treated strictly as **untrusted routing claims** that must be verified against server state on every call.

---

## 2. Authentication and Session Lifecycle Architecture (`Identity` Module)

### 2.1 Pluggable Authentication Factor Seam (`FR-IDN-01..02`, `OQ-WS-01`)

To support immediate self-serve email registration while preserving a clean adapter seam for OAuth (`Google`, `GitHub`, `LinkedIn`) and B2B institutional SSO (`OIDC`/`SAML`) pending `OQ-WS-01`:
- **`User` Root Identity:** Canonical account identity (`user_id`, normalized email, `email_verified_at`, status, `platform_role` nullable internal staff flag).
- **Password Factor (`Confirmed` Security Standard):** Passwords hashed exclusively with **`Argon2id`** (`memory_cost >= 64 MiB`, `time_cost >= 3`, `parallelism = 4`), salted per credential, with breached/weak password validation and strict login rate limiting in Redis.
- **External `AuthProviderPort` Seam (`Proposed` for `OQ-WS-01`):** OAuth2/OIDC callbacks exchange authorization codes server-side in FastAPI (PKCE + cryptographic `state`/`nonce` stored in short-lived Redis keys) and link to `OAuthAccountLink(user_id, provider, provider_subject_id)` without duplicating `User` records.

### 2.2 Stateful Revocable Session Architecture (`FR-IDN-03`)

Stateless long-lived JWTs stored in `localStorage` cannot be revoked instantly on sign-out or password reset and are vulnerable to XSS token theft. Portfolio Builder therefore uses **server-revocable opaque session cookies backed by PostgreSQL + Redis**:

1. **Browser Session Cookie:** Upon authentication, FastAPI issues an `HttpOnly`, `Secure`, `SameSite=Lax` cookie (`__Host-pb_session` on the canonical studio origin) containing a high-entropy 256-bit random session token (`raw_token`).
2. **Hashed Server Persistence:** Only `SHA-256(raw_token)` is stored in PostgreSQL (`auth_sessions`) alongside `user_id`, `created_at`, `expires_at`, `last_active_at`, `ip_prefix`, `user_agent_summary`, `mfa_or_step_up_verified_at`, and `revoked_at`.
3. **Fast Redis Session Cache & Instant Revocation:**
   - Active session metadata is cached in Redis (`sess:{token_hash}`, short TTL `5-15 min`) to avoid hitting PostgreSQL on every read.
   - Sign-out (`FR-IDN-03`), password reset (`FR-IDN-04`), or account suspension immediately deletes `sess:{token_hash}` (or increments `user_session_epoch:{user_id}` in Redis) and sets `revoked_at` in PostgreSQL, guaranteeing sub-second global revocation across all devices.
4. **CSRF Defense:** Every state-changing browser request (`POST`, `PUT`, `PATCH`, `DELETE`) requires `Origin`/`Referer` allowlist verification **plus** a double-submit / session-bound `X-CSRF-Token` header verified by FastAPI middleware.

---

## 3. End-to-End Request Context Propagation (`Next.js` -> `FastAPI` -> `SQLAlchemy`)

```mermaid
sequenceDiagram
    autonumber
    actor Browser as Authenticated Browser
    participant Next as Next.js Studio (RSC / BFF Proxy)
    participant AuthMW as FastAPI AuthContextMiddleware
    participant AuthZ as FastAPI WorkspaceAccessDependency
    participant Svc as Domain Application Service
    participant Repo as WorkspaceScopedRepository
    participant PG as RDS PostgreSQL

    Browser->>Next: Request /workspaces/{wsId}/profile (Cookie: __Host-pb_session)
    Next->>AuthMW: Forward OpenAPI call /api/v1/workspaces/{wsId}/profile<br/>(Forwards Session Cookie, X-CSRF-Token, X-Request-ID, traceparent)
    AuthMW->>AuthMW: Hash session token -> Verify active Principal in Redis/PG
    alt Invalid or Expired Session
        AuthMW-->>Next: 401 Unauthorized (Standard Error Envelope)
    else Authenticated User
        AuthMW->>AuthZ: Inject immutable AuthenticatedPrincipal(user_id, session_id, platform_role)
        AuthZ->>PG: Lookup active WorkspaceMember(workspace_id=wsId, user_id=principal.user_id)<br/>(or Redis cached membership with 60s TTL invalidated on role change)
        alt Not a Member or Insufficient Role Permission
            AuthZ-->>Next: 403 Forbidden / 404 Non-Enumerating Denial (Zero Side Effects)
        else Authorized Member (e.g., WS_OWNER -> Permission.PROFILE_READ)
            AuthZ->>Svc: Inject VerifiedWorkspaceContext(user_id, workspace_id=wsId, role=WS_OWNER)
            Svc->>Repo: repo.get_profile(ctx.workspace_id)
            Repo->>PG: SELECT ... FROM professional_profiles WHERE workspace_id = :wsId
            PG-->>Repo: Scoped Row
            Repo-->>Svc: Domain Entity
            Svc-->>Next: 200 OK Typed DTO
            Next-->>Browser: Render Studio View
        end
    end
```

---

## 4. Four-Layer Defense-in-Depth `Workspace` Isolation (`ADR-003`)

To make horizontal privilege escalation (IDOR) and cross-tenant data leaks structurally impossible to introduce by developer oversight, tenant isolation is enforced across **four concentric backend layers**:

```mermaid
flowchart TB
    L1["Layer 1: FastAPI Route Dependency Guard<br/>Depends(require_workspace_permission(Permission.PORTFOLIO_WRITE))<br/>Rejects unauthenticated (401) & non-member/unauthorized role (403/404) before handler runs"]
    L2["Layer 2: Application Service & Cross-Entity Reference Validator<br/>Receives VerifiedWorkspaceContext; calls assert_owned_by_workspace()<br/>on linked profile items, templates, and MediaAssets"]
    L3["Layer 3: Mandatory WorkspaceScopedRepository[T] API<br/>Every get/list/update/delete signature requires workspace_id: UUID;<br/>automatically appends WHERE table.workspace_id == workspace_id"]
    L4["Layer 4: PostgreSQL Physical Schema & Session Guardrails<br/>NOT NULL workspace_id FKs, composite (id, workspace_id) FKs,<br/>and transaction-scoped SET LOCAL app.current_workspace_id"]

    L1 --> L2 --> L3 --> L4
```

### 4.1 Layer 1: Declarative FastAPI Route Dependencies (`Authorization` Module)
- Every route under `/api/v1/workspaces/{workspace_id}/*` binds a mandatory FastAPI `Security`/`Depends` guard: `ctx: VerifiedWorkspaceContext = Depends(require_workspace_permission(Permission.X))`.
- The permission matrix from [`03-Roles-and-Permissions-Matrix.md`](../02-product-requirements/03-Roles-and-Permissions-Matrix.md) (`WS_OWNER`, `WS_EDITOR`, `WS_REVIEWER`, `ORG_ADMIN`, `ORG_REVIEWER`, `SUPPORT_ADMIN`, `PLATFORM_ADMIN`) is encoded in one central, unit-tested policy table inside `modules/authorization/domain/policies.py`.
- **CI Lint Rule (Phase 8+):** Any FastAPI route outside explicit allowlisted public routers (`/api/v1/public/*`, `/api/v1/auth/*`, `/api/v1/webhooks/*`, `/healthz`) that lacks an explicit `AuthenticatedPrincipal` or `VerifiedWorkspaceContext` dependency fails automated route-security tests in CI.

### 4.2 Layer 2: Cross-Entity Foreign-Key Ownership Verification
- Whenever a mutation attaches secondary IDs - such as linking `mediaAssetIds` to a `Project`, selecting `experienceIds` in a `Portfolio` or `Resume`, or applying an `AISuggestion` to a target entity - the application service invokes `assert_entities_in_workspace(workspace_id, entity_ids)` on the owning module facade.
- Attempting to reference `Workspace B`'s `MediaAsset` or `Experience` inside `Workspace A`'s `Portfolio` is deterministically rejected with `422`/`403` before commit (`DOC-P2-03` Sec. 4.1).

### 4.3 Layer 3: `WorkspaceScopedRepository` Base Class (`SQLAlchemy 2.0`)
- Tenant-owned repositories inherit from `WorkspaceScopedRepository[ModelT]` rather than raw `AsyncSession`.
- Base repository methods (`get_by_id(workspace_id, entity_id)`, `list_by_workspace(workspace_id, ...)`, `delete_by_id(workspace_id, entity_id)`) **do not expose single-argument `get(entity_id)` lookups**. Every generated SQL statement includes `AND <table_name>.workspace_id = :workspace_id`.
- Developer attempts to call unscoped `session.get(Model, id)` on a tenant model outside `WorkspaceScopedRepository` are flagged in code review and architectural lint checks.

### 4.4 Layer 4: Database-Level Composite Foreign Keys & Transaction Context (Phase 4 Handoff)
- **Composite Foreign Keys (`Proposed` for Phase 4 Schema):** Child tables (`experiences`, `portfolio_sections`, `resume_versions`, `ai_suggestions`) carry `workspace_id UUID NOT NULL` and reference parent entities via composite foreign keys `(parent_id, workspace_id) -> parent(id, workspace_id)`, making cross-workspace parent-child links physically impossible in PostgreSQL even under raw SQL.
- **Transaction Context Tagging:** `SqlAlchemyUnitOfWork` sets `SET LOCAL app.current_workspace_id = '<uuid>'` and `SET LOCAL app.current_actor_id = '<uuid>'` at transaction start, enabling optional PostgreSQL Row-Level Security (`RLS`) policies and rich database audit attribution in Phase 4.

---

## 5. Background Worker (`ARQ`) and Webhook Tenant Context Isolation

Server-side workspace isolation (`ADR-003`) applies equally to asynchronous execution:
1. **Explicit Signed/Typed Job Envelopes:** Every `ARQ` tenant job receives a `TenantJobEnvelope(workspace_id, actor_user_id, correlation_id, enqueued_at)`.
2. **Re-Verification at Execution Time:** Because membership or workspace status may change between enqueue and execution (for example user revoked from workspace or workspace deleted), the `ARQ` worker re-verifies that `Workspace` is active (and `actor_user_id` still holds required permission where user-initiated) inside a fresh `SqlAlchemyUnitOfWork` before executing mutations or generating exports.
3. **Scoped Storage Prefixes:** All private S3 keys enforce deterministic workspace prefixes (`workspaces/{workspace_id}/media/{media_id}`, `workspaces/{workspace_id}/exports/{resume_version_id}.pdf`), and presigned download URLs are minted **only** after FastAPI verifies `VerifiedWorkspaceContext` on the download endpoint.

---

## 6. B2B Organization vs Personal Workspace Boundary (`FR-ORG-01..04`, `OQ-B2B-01..04`)

To support universities, bootcamps, and employers without violating personal career ownership (`DOC-P2-03` Sec. 4.2):
1. **Separate Membership Scopes:** `OrganizationMember(organization_id, user_id, org_role)` is modeled distinctly from `WorkspaceMember(workspace_id, user_id, ws_role)`.
2. **No Silent Admin Impersonation:** `ORG_ADMIN` permissions authorize cohort roster invitations, org billing, org branding templates, and aggregate cohort readiness metrics (`FR-ORG-04`). `ORG_ADMIN` does **not** grant `Permission.PROFILE_WRITE` on a student's or member's personal `ProfessionalProfile`.
3. **Scoped Cohort Review (`ORG_REVIEWER` / `WS_REVIEWER`):** Read/comment preview access to a draft `Portfolio` or `Resume` requires an explicit cohort-review affiliation or workspace reviewer grant (`Conditional on OQ-WS-04, OQ-B2B-02`) and never authorizes workspace deletion, domain hijacking, or silent career-fact edits.

---

## 7. Platform Admin & Support Admin Step-Up and Audit Guardrails (`FR-ADM-01..03`, `FR-AUD-01`)

Internal operations endpoints (`/api/v1/admin/*` and `/api/v1/support/*`) enforce strict privilege separation:
1. **Dedicated Admin Dependency:** Routes require `Depends(require_platform_role(PlatformRole.PLATFORM_ADMIN | PlatformRole.SUPPORT_ADMIN))` plus recent step-up authentication freshness (`step_up_verified_at <= 30 minutes`).
2. **Mandatory Reason & Ticket Context:** Every `SUPPORT_ADMIN` diagnostic inspection (`FR-ADM-03`) and every `PLATFORM_ADMIN` moderation/template action (`FR-ADM-01..02`) requires a structured `AdminActionReason(ticket_id, reason_code, justification)` payload.
3. **Automatic Transactional Audit Logging:** The admin dependency writes an immutable `AuditLog` record (`actor_id`, `platform_role`, `target_workspace_id`, `action`, `ticket_id`, `ip`, `correlation_id`) inside the execution wrapper; `SUPPORT_ADMIN` bindings use a **read-only database transaction** (`SET TRANSACTION READ ONLY`) so support diagnostics can never mutate tenant rows even accidentally.
