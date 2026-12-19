# Phase 5: API Architecture, OpenAPI 3.1 Pipeline, and Transport Standards

**Document ID:** `DOC-P5-01`  
**Phase:** Phase 5 - API & Integration Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-001`..`ADR-011`; Submitted for Phase 5 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`AGENTS.md`](../../AGENTS.md), [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md), [`01-System-Context-and-Container-Architecture.md`](../03-system-architecture/01-System-Context-and-Container-Architecture.md), [`03-Auth-RBAC-and-Workspace-Isolation-Architecture.md`](../03-system-architecture/03-Auth-RBAC-and-Workspace-Isolation-Architecture.md), [`03-Multi-Tenant-Workspace-Isolation-and-RLS.md`](../04-database-design/03-Multi-Tenant-Workspace-Isolation-and-RLS.md)

---

## 1. Purpose, Scope, and Epistemic Discipline

This specification establishes the foundational HTTP/API transport architecture, OpenAPI 3.1 contract generation pipeline, URI hierarchy, session/CSRF/step-up security protocols, optimistic concurrency, idempotency, keyset pagination, RFC 9457 error contracts, and sliding-window rate-limiting rules between the **`Next.js` (TypeScript, App Router)** web tier and the **`Python 3.12+ FastAPI` (`Pydantic v2`)** 16-module monolith backend (`ADR-007`, `ADR-008`).

### 1.1 Epistemic Classification Summary

| Classification | Application in `DOC-P5-01` |
|---|---|
| `Confirmed` | `Next.js` + `Python FastAPI` OpenAPI 3.1 contract boundary with zero direct DB/Redis/AI/Billing SDK access in `Next.js` (`ADR-007`); server-side `Workspace` RBAC and tenant isolation (`ADR-003`); `PostgreSQL 16+` (`SQLAlchemy 2.0` async) + `Redis 7+` (`ARQ`) persistence (`ADR-008`); AWS `CloudFront` + `ALB` + `ECS Fargate` ingress (`ADR-009`). |
| `Proposed` | Concrete `/api/v1` URI conventions, cookie/CSRF/step-up header names, `If-Match` / `version` concurrency wire format, `Idempotency-Key` replay rules, `(timestamp, id)` cursor envelope, RFC 9457 `error_code` registry, and rate-limit bucket quotas awaiting Phase 5 Gate approval. |
| `Verified` | Directly aligned with the `67` physical tables, `UUIDv7` keys, `version` columns, `JSONB` contracts, and Redis keyspaces defined in `DOC-P4-01` through `DOC-P4-06`. |
| `Open` | Commercial plan quotas (`OQ-BILL-01..02`), AI tier rate caps (`OQ-AI-03`), MVP OAuth/SSO provider set (`OQ-WS-01`), and primary brand domain (`OQ-PROD-01`), isolated behind runtime configuration and data-driven policy tables. |

---

## 2. OpenAPI 3.1 Contract-First Pipeline (`ADR-007`)

### 2.1 Single Schema Authority & Strict Boundary Rule (`Confirmed`)

`Next.js` operates strictly as a presentation, SSR/ISR rendering, and BFF forwarding tier (`ADR-007`):
- **Permitted in `Next.js`:** Consuming generated TypeScript OpenAPI 3.1 client methods (`openapi-fetch` + `openapi-typescript`), forwarding cookies/headers in React Server Components (`RSC`) and Route Handlers, rendering versioned first-party portfolio templates, and managing client UI state.
- **Strictly Prohibited in `Next.js`:** Direct TCP connections to `RDS PostgreSQL` or `ElastiCache Redis` (physically blocked by AWS Security Groups per `DOC-P3-06` Sec. 1.2), direct imports of `openai`, `anthropic`, `razorpay`, or `stripe` server SDKs, or local evaluation of `Workspace` RBAC rules.

```mermaid
flowchart LR
    subgraph PyBackend["Python 3.12+ FastAPI Monolith (src/backend)"]
        PYD["Module API Schemas (Pydantic v2)<br/>ConfigDict(extra='forbid')"]
        RTR["16 Bounded Module Routers<br/>Explicit response_model, status_code,<br/>operation_id & error responses"]
        EXP["Offline Schema Exporter<br/>scripts/export-openapi.sh<br/>(Zero DB/Redis Required)"]
    end

    OAS["openapi/openapi.v1.json<br/>(OpenAPI 3.1.0 Canonical Artifact)"]

    subgraph TsFrontend["Next.js App Router (src/frontend)"]
        GEN["openapi-typescript Codegen<br/>src/lib/api-client/schema.d.ts"]
        STUDIO_SDK["Studio Authenticated Client<br/>(Cookie + X-CSRF-Token + Trace Headers)"]
        PUBLIC_SDK["Public SSR/ISR Client<br/>(Zero Cookie Forwarding, Next Cache Tags)"]
    end

    CI["GitHub Actions CI Drift Gate<br/>(Fails PR if schema.d.ts != FastAPI AST)"]

    PYD --> RTR --> EXP --> OAS --> GEN
    GEN --> STUDIO_SDK & PUBLIC_SDK
    OAS --> CI
    GEN --> CI
```

### 2.2 `Pydantic v2` & `FastAPI` Schema Standards (`Proposed`)

1. **Strict Unknown-Field Rejection on Requests:** Every inbound request body model (`*Request`, `*CreateRequest`, `*UpdateRequest`) inherits from `StrictRequestModel`:
   ```python
   # Illustrative Phase 8 Contract (Zero src/ files created in Phase 5)
   class StrictRequestModel(BaseModel):
       model_config = ConfigDict(
           extra="forbid",
           str_strip_whitespace=True,
           validate_default=True,
       )
   ```
   Any undeclared JSON property in a client request is rejected deterministically with `422 Unprocessable Content` (`VALIDATION_ERROR`), blocking mass-assignment vulnerabilities (such as injecting `workspace_id`, `role`, or `status`).
2. **Explicit Response DTO Projection:** Response models (`*Response`) use `ConfigDict(from_attributes=True, frozen=True)` and never expose internal ORM objects, `password_hash`, `token_sha256`, `csrf_secret_hmac`, `private_s3_key`, or raw `acm_certificate_arn` secrets.
3. **Deterministic `operationId` Convention:** Every FastAPI endpoint sets an explicit `operation_id` following `{module}_{verb}_{resource}` (for example `profile_create_experience`, `publishing_publish_portfolio`, `ai_approve_suggestion`) so generated TypeScript SDK hooks remain stable across internal Python function refactors.
4. **JSON Serialization Wire Rules:**
   - **Field Casing:** `snake_case` across all JSON request/response properties, query parameters, and OpenAPI schemas (matching Python `Pydantic v2` and PostgreSQL `DOC-P4-02` 1:1 with zero lossy camelCase translation layers).
   - **Identifiers:** RFC 9562 `UUIDv7` lowercase hyphenated strings (`format: "uuid"`, e.g., `"0193df80-7b12-7a00-8101-112233445566"`).
   - **Timestamps:** ISO-8601 UTC strings ending in `Z` (`format: "date-time"`, e.g., `"2026-12-19T14:30:00.123456Z"`). Presentation layers convert to the viewer's local timezone (e.g., `Asia/Calcutta`).
   - **Partial Career Dates:** `CHAR(7)` strings matching `^[0-9]{4}-(0[1-9]|1[0-2])$` (e.g., `"2024-06"`).
   - **Monetary & Byte Quantities:** Exact 64-bit integers (`integer`, `int64`) in currency minor units (`paise`, `cents`), micro-USD (`estimated_cost_micros_usd`), or bytes (`size_bytes`). Floating-point numbers are never used for currency or quotas.
   - **Nullability in OpenAPI 3.1:** Optional nullable properties emit JSON Schema 2020-12 union types (`"type": ["string", "null"]`) natively via `FastAPI` + `Pydantic v2`.

### 2.3 OpenAPI 3.1 Root Document Skeleton & Security Schemes

```json
{
  "openapi": "3.1.0",
  "info": {
    "title": "Portfolio Builder Modular Monolith API",
    "version": "1.0.0",
    "summary": "Authoritative HTTP & Webhook OpenAPI 3.1 contract for Portfolio Builder (Next.js <-> Python FastAPI).",
    "x-api-phase": "Phase 5 Specification"
  },
  "servers": [
    {
      "url": "https://app.{platformDomain}",
      "description": "Production Edge Ingress (CloudFront -> ALB -> FastAPI)",
      "variables": {
        "platformDomain": {
          "default": "portfoliobuilder.example",
          "description": "Parameterized primary platform domain (OQ-PROD-01)"
        }
      }
    },
    {
      "url": "http://fastapi-api.internal:8000",
      "description": "Private VPC Service-to-Service Endpoint (Next.js SSR -> FastAPI)"
    }
  ],
  "components": {
    "securitySchemes": {
      "SessionCookieAuth": {
        "type": "apiKey",
        "in": "cookie",
        "name": "__Host-pb_session",
        "description": "Opaque 256-bit revocable server session cookie (HttpOnly, Secure, SameSite=Lax)."
      },
      "CsrfTokenHeader": {
        "type": "apiKey",
        "in": "header",
        "name": "X-CSRF-Token",
        "description": "Session-bound HMAC CSRF token required on all state-changing cookie-authenticated requests."
      },
      "StepUpProofHeader": {
        "type": "apiKey",
        "in": "header",
        "name": "X-Step-Up-Token",
        "description": "Optional short-lived proof token accompanying step_up_verified_at <= 30m session state."
      },
      "InternalClusterSecret": {
        "type": "apiKey",
        "in": "header",
        "name": "X-Internal-Service-Key",
        "description": "Rotated AWS Secrets Manager shared key restricted to private VPC security groups."
      }
    }
  }
}
```

---

## 3. URI Hierarchy, Versioning, and Tenancy Binding (`ADR-003`)

### 3.1 Canonical Route Prefixes &PostgreSQL RLS Context Mapping

Every HTTP request maps deterministically from its URL prefix to a single FastAPI security dependency and a single `SqlAlchemyUnitOfWork` PostgreSQL Row-Level Security (`RLS`) transaction mode (`DOC-P4-03` Sec. 4-5):

| Route Prefix | Ingress Exposure | Auth & RBAC Guard | PostgreSQL `SqlAlchemyUnitOfWork` Mode | Purpose |
|---|---|---|---|---|
| `/api/v1/auth/*` | Public (`CloudFront` WAF rate-limited) | Anonymous or `SessionCookieAuth` (+ `CsrfTokenHeader` on authenticated mutations) | Global `Identity` context (`rls_mode = 'NONE'`) | Registration, login, logout, session listing, password recovery, step-up challenge, OAuth/SSO callbacks (`OQ-WS-01`). |
| `/api/v1/users/me/*` | Authenticated Studio | `Depends(require_authenticated_user)` | Global `Identity` context (`current_user_id` bound) | Account profile, linked OAuth providers, active device sessions, two-phase account deletion (`FR-IDN-03..04`). |
| `/api/v1/workspaces` | Authenticated Studio | `Depends(require_authenticated_user)` | Scoped container query (`workspace_memberships` for `user_id`) | List caller's workspaces, provision personal workspace (`OQ-WS-02`), redeem workspace invitation. |
| `/api/v1/workspaces/{workspace_id}/*` | Authenticated Studio | `Depends(require_workspace_permission(Perm))` (`ADR-003`) | **`TENANT` Mode:** `SET LOCAL app.rls_mode = 'TENANT'`, `SET LOCAL app.current_workspace_id = :workspace_id`, `SET LOCAL app.current_user_id = :user_id` | **Primary Tenant Boundary:** Profile + `18` career sections, Portfolios, Publishing, Domains, Resumes, Exports, AI Suggestions, Media, Billing, Analytics, Review Comments, Workspace Audit Log. |
| `/api/v1/organizations` & `/api/v1/organizations/{organization_id}/*` | Authenticated B2B Portal | `Depends(require_org_permission(Perm))` (`ORG_ADMIN` / `ORG_REVIEWER`) | **`ORG` Mode:** `SET LOCAL app.rls_mode = 'ORG'`, `SET LOCAL app.current_org_id = :organization_id` | B2B institutional settings, cohorts, bulk CSV/SSO invites, placement readiness rosters, alumni detachment, org billing (`FR-ORG-01..04`). |
| `/api/v1/templates/*` | Public Read / Studio Read | Public (`status='ACTIVE'` global) or Optional Workspace/Org context (co-branded `OQ-B2B-03`) | Catalog Read (`rls_mode = 'PUBLIC_RESOLVER'` or `'TENANT'`) | Browse versioned `PORTFOLIO` and `RESUME` templates, slot schemas, and theme token schemas (`FR-TPL-01..03`). |
| `/api/v1/public/*` | Public Edge / `Next.js` SSR | Anonymous (`Zero` session cookies consumed) or `SharedLinkToken` | **`PUBLIC_RESOLVER` Mode:** `SET LOCAL app.rls_mode = 'PUBLIC_RESOLVER'` + `SET TRANSACTION READ ONLY` (except append-only beacon/abuse endpoints) | 3-mode `PublishedVersion` snapshot resolution, restricted shared-link exchange (`OQ-PUB-05`), cookieless analytics beacon, public abuse report. |
| `/api/v1/webhooks/{provider}` | Public Ingress (`Razorpay` / `Stripe`) | Raw-body cryptographic HMAC-SHA256 signature + replay timestamp check (`ADR-011`) | Webhook Ingestion (`payment_webhook_events` idempotent insert) | `/api/v1/webhooks/razorpay` and `/api/v1/webhooks/stripe` (`DOC-P5-05`). |
| `/api/v1/admin/*` | Authenticated Internal Staff | `Depends(require_platform_admin)` + `step_up <= 30m` + mandatory `X-Admin-Reason-Code` & `X-Admin-Ticket-Id` | **`PLATFORM_ADMIN` Mode** + co-committed `AuditLog` | Global template publishing/deprecation, `system_reserved_handles`, `moderation_cases` emergency takedown/restore, global audit search (`FR-ADM-01..02`). |
| `/api/v1/support/*` | Authenticated Internal Staff | `Depends(require_support_or_platform_admin)` + `step_up <= 30m` + mandatory `X-Admin-Ticket-Id` | **`SUPPORT_READONLY` Mode:** `SET TRANSACTION READ ONLY` + `SET LOCAL app.rls_mode = 'SUPPORT_READONLY'` + pre-committed `AuditLog` | Read-only tenant publishing, DNS verification, webhook, and AI error diagnostics (`FR-ADM-03`). |
| `/internal/v1/*` | **Private VPC Only** (`CloudFront`/`ALB` external paths blocked `403`) | `InternalClusterSecret` (`X-Internal-Service-Key`) + VPC Security Group | Scoped Internal Read | `/internal/v1/domains/tls-allow` for Tier 2 On-Demand ACME TLS SNI verification (`ADR-009`, `DOC-P3-04`). |
| `/health/live`, `/health/ready` | `ALB` & `ECS` Container Probes | Unauthenticated (non-sensitive status payload) | Direct lightweight ping (`ready` only) | Container liveness and dependency readiness probes (`DOC-P5-05`). |

### 3.2 Versioning Policy
- Major breaking contract versions increment the URI prefix (`/api/v1` -> `/api/v2`).
- Additive optional response fields, new endpoints, and new optional query parameters within `/api/v1` are backward-compatible and require no URI version bump.

---

## 4. Session Cookies, CSRF Defense, SSR Forwarding, and Step-Up Elevation

### 4.1 Revocable `HttpOnly` Session Cookie Specification (`DOC-P3-03` Sec. 2.2)

| Cookie / Header | Scope & Attributes | Security Mechanics |
|---|---|---|
| `__Host-pb_session` | `Set-Cookie: __Host-pb_session=<43-char-base64url-256bit-token>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1209600` (`14d` sliding) | `__Host-` prefix forces `Secure`, `Path=/`, and omits `Domain`, preventing subdomain cookie injection/fixation from `*.{platform-domain}` user portfolios! In local `http://localhost` development only, cookie name degrades cleanly to `pb_session_dev` (`Secure` omitted on loopback). |
| `X-CSRF-Token` | Returned in `/api/v1/auth/login`, `/api/v1/auth/register`, and `/api/v1/auth/session` JSON body (`csrf_token`), and validated on all `POST`, `PUT`, `PATCH`, `DELETE` cookie-authenticated calls | Computed via `HMAC-SHA256(session.csrf_secret_hmac, session.id)` and compared in constant time (`hmac.compare_digest`). Combined with strict `Origin` / `Referer` exact host match (`https://app.{platform-domain}`). |
| `__Host-pb_shared_access` | `Path=/api/v1/public/shared; Secure; HttpOnly; SameSite=Lax; Max-Age=3600` | Short-lived capability cookie issued after server-side passphrase verification on an unlisted `shared_access_links` link (`OQ-PUB-05`, `DOC-P5-04`). |

### 4.2 `Next.js` App Router SSR & BFF Request Forwarding Contract

```mermaid
sequenceDiagram
    autonumber
    actor Browser as User / Visitor Browser
    participant Next as Next.js App Router (ECS Fargate: nextjs-web)
    participant API as FastAPI Monolith (ECS Fargate: fastapi-api)

    alt Authenticated Studio RSC / Server Action
        Browser->>Next: GET https://app.{platform}/workspaces/{wsId}/dashboard<br/>Cookie: __Host-pb_session=...
        Next->>API: GET http://fastapi-api.internal:8000/api/v1/workspaces/{wsId}/dashboard<br/>Headers: Cookie, X-Request-ID, traceparent, X-Forwarded-Proto, X-Real-Client-IP-Prefix
        API-->>Next: 200 OK WorkspaceDashboardResponse (Cache-Control: private, no-store)
        Next-->>Browser: Stream Authenticated Studio HTML (Cache-Control: private, no-store)
    else Public Portfolio SSR / ISR (_sites/[siteKey])
        Browser->>Next: GET https://kabir.{platform}/ (even if browser holds other cookies)
        Note over Next,API: PUBLIC_SDK strips all cookies & auth headers<br/>so public cache entries are 100% user-agnostic
        Next->>API: GET http://fastapi-api.internal:8000/api/v1/public/portfolios/resolve?mode=SUBDOMAIN&slug=kabir<br/>Headers: X-Request-ID, traceparent, If-None-Match
        API-->>Next: 200 OK PublicPortfolioResolveResponse + ETag + X-Cache-Tags: site:{portfolioId}
        Next-->>Browser: 200 OK Semantic HTML + Cache-Control: public, s-maxage=60, stale-while-revalidate=300
    end
```

### 4.3 30-Minute Step-Up Authentication & Admin Reason Protocol (`DOC-P3-03` Sec. 7)

Sensitive operations require recent primary credential or OTP confirmation (`auth_sessions.step_up_verified_at >= now() - interval '30 minutes'`):
1. **Operations Requiring 30-Minute Step-Up Freshness:**
   - All `/api/v1/admin/*` and `/api/v1/support/*` endpoints (`FR-ADM-01..03`).
   - Account deletion initiation (`POST /api/v1/users/me/deletion-requests`, `FR-IDN-04`).
   - Password change / primary email change (`POST /api/v1/users/me/password`, `FR-IDN-03`).
   - Workspace archival/deletion (`POST /api/v1/workspaces/{workspace_id}/deletion-requests`, `FR-WS-03`) and portable GDPR/DPDP archive export (`POST /api/v1/workspaces/{workspace_id}/exports`).
2. **Challenge & Elevation Flow:**
   - If `step_up_verified_at` is `NULL` or older than `30` minutes, FastAPI returns `403 Forbidden` with `error_code: "AUTH_STEP_UP_REQUIRED"` and `meta: {"max_age_seconds": 1800, "challenge_endpoint": "/api/v1/auth/step-up/verify"}`.
   - Client prompts for password (or `STEP_UP_CHALLENGE` email code for OAuth-only users) and calls `POST /api/v1/auth/step-up/verify`, which updates `auth_sessions.step_up_verified_at = now()`, refreshes Redis `sess:{token_sha256}`, and returns `{ "step_up_valid_until": "2026-12-19T15:00:00Z", "step_up_token": "<signed-30m-proof>" }`.
3. **Mandatory Admin / Support Audit Headers:**
   - Every request to `/api/v1/admin/*` and `/api/v1/support/*` must also include:
     - `X-Admin-Ticket-Id`: `VARCHAR(120)` (`minLength: 3`, e.g., `"SUP-2026-0419"` or `"MOD-1088"`), persisted into `audit_logs.ticket_or_reason_code` (enforced by PostgreSQL `CHECK` constraint `ck_audit_logs_admin_reason` in `DOC-P4-06` Sec. 2.1).
     - `X-Admin-Reason-Code`: Enum string (`"SUPPORT_DNS_DIAGNOSTIC" | "SUPPORT_BILLING_INQUIRY" | "SUPPORT_AI_DEBUG" | "ABUSE_MODERATION" | "CATALOG_GOVERNANCE" | "SECURITY_INCIDENT"`).
   - Missing either header rejects the request with `400 ADMIN_JUSTIFICATION_REQUIRED` before any query executes.

---

## 5. Optimistic Concurrency (`version` / `If-Match`) and Idempotency (`Idempotency-Key`)

### 5.1 Optimistic Concurrency Control (`MUTABLE_VERSIONED` Entities)

Every mutable entity (`workspaces`, `professional_profiles`, `profile_*`, `portfolios`, `portfolio_section_configs`, `portfolio_copy_overrides`, `custom_domains`, `resumes`, `resume_*`, `ai_suggestions`, `subscriptions`, `moderation_cases`) exposes its integer `version` (`>= 1`, `DOC-P4-01` Sec. 2.2) in every response payload and via the HTTP `ETag: "v{version}"` header.

1. **Precondition Requirement on Mutations (`PATCH`, `PUT`, State-Transition `POST`):**
   - Callers supply the expected entity version via the HTTP `If-Match: "v3"` header **or** the `version: 3` property in the JSON request body (if both are supplied, they must match or `400 VALIDATION_ERROR` is returned).
   - `SQLAlchemy 2.0` executes `UPDATE <table> SET ..., version = version + 1 WHERE workspace_id = :ws_id AND id = :id AND version = :expected_version`.
2. **Conflict Handling (`409 Conflict`):**
   - If `0` rows match while the entity still exists in `workspace_id`, FastAPI rolls back the transaction and returns `409 Conflict` (`error_code: "CONCURRENCY_VERSION_MISMATCH"`), including `meta.current_version` so Studio UI can display a clean merge/reload prompt instead of silently overwriting concurrent edits.
   - If a mutating `PATCH`/`PUT` omits both `If-Match` and body `version` on a versioned resource, FastAPI returns `428 Precondition Required` (`error_code: "PRECONDITION_VERSION_REQUIRED"`).

### 5.2 Mutation Replay Safety (`Idempotency-Key`)

To protect against duplicate side effects on flaky mobile/campus networks:
1. **Where Required / Supported:**
   - **Mandatory (`400 IDEMPOTENCY_KEY_REQUIRED` if omitted):** Portfolio publish/rollback (`POST .../publish`, `POST .../rollback`), AI suggestion creation & approval (`POST .../ai/suggestions`, `POST .../approve`, `POST .../edit-and-approve`), custom domain registration (`POST .../domains`), resume version creation & export (`POST .../versions`, `POST .../exports`), billing subscription checkout (`POST .../billing/checkout-sessions`), and workspace/account deletion initiation.
   - **Optional (honored on all other `POST` endpoints):** Entity creation (`POST .../experiences`, `POST .../projects`, etc.).
2. **Wire Format & Redis State Machine:**
   - Header: `Idempotency-Key: <16..128 visible ASCII chars, UUIDv4/UUIDv7 recommended>`.
   - Redis key (`DB 0`): `pb:{env}:v1:idem:{actor_user_id}:{workspace_id_or_global}:{operation_id}:{idempotency_key}` (`TTL = 86400s` / `24h`).
   - **Case 1 (First Request):** Atomic `SET ... NX EX 60` writes `{status: "IN_PROGRESS", req_sha256: "..."}`. On completion (`2xx` or deterministic `4xx` validation error), overwrites with `{status: "COMPLETED", req_sha256, http_status, response_body}` (`EX 86400`). On `5xx` server failure, deletes the key immediately so client retries can succeed.
   - **Case 2 (Exact Retry After Completion):** `req_sha256` matches -> returns saved `http_status` and `response_body` with header `Idempotency-Replayed: true` and zero duplicate DB writes or LLM/gateway charges.
   - **Case 3 (Concurrent Duplicate While In-Flight):** Returns `409 Conflict` (`error_code: "IDEMPOTENCY_KEY_IN_FLIGHT"`, `Retry-After: 2`).
   - **Case 4 (Key Reused With Different Payload):** `req_sha256` differs -> returns `422 Unprocessable Content` (`error_code: "IDEMPOTENCY_PAYLOAD_MISMATCH"`).

---

## 6. Keyset Cursor Pagination & Collection Envelopes (`DOC-P4-05` Sec. 3.3)

All unbounded or potentially large collections (`workspaces`, `cohorts`, `cohort_placements`, `published_versions`, `resume_versions`, `ai_suggestions`, `ai_usage_ledger`, `media_assets`, `billing_invoices`, `moderation_cases`, `audit_logs`) use **deterministic `(timestamp, id)` keyset cursor pagination**. `OFFSET` pagination is prohibited.

*(Note: Bounded, small, explicitly ordered career sub-collections on a single profile - such as a user's `experiences`, `educations`, `skills`, or `social_links` - return deterministic ordered arrays sorted by `(sort_order ASC, id ASC)` capped by generous domain limits.)*

### 6.1 Query Parameters & Opaque Cursor Token
- `limit`: `integer` (`minimum: 1`, `maximum: 100`, `default: 25`).
- `cursor`: `string` (optional opaque URL-safe base64 token encoding `{"v":1,"sort_val":"2026-12-19T14:30:00.123456Z","id":"0193df80-...","filter_sha256":"a91f..."}` signed with HMAC to prevent cursor tampering; if query filters change while reusing an old cursor, returns `400 INVALID_PAGINATION_CURSOR`).

### 6.2 Canonical Paginated Response Envelope (`CursorPage[T]`)

```json
{
  "items": [
    {
      "id": "0193df80-7b12-7a00-8101-112233445566",
      "created_at": "2026-12-19T14:30:00Z"
    }
  ],
  "page_info": {
    "limit": 25,
    "has_next_page": true,
    "next_cursor": "eyJ2IjoxLCJzb3J0X3ZhbCI6IjIwMjYtMTItMTlUMTQ6MzA6MDAuMTIzNDU2WiIsImlkIjoiMDE5M2RmODAtN2IxMi03YTAwLTgxMDEtMTEyMjMzNDQ1NTY2IiwiZmlsdGVyX3NoYTI1NiI6ImE5MWYzMmMxIn0.8d2f9a1b"
  }
}
```

---

## 7. RFC 9457 Problem Details Error Standard & `error_code` Registry

Every `4xx` and `5xx` error response from FastAPI uses **`Content-Type: application/problem+json`** compliant with **RFC 9457 (Problem Details for HTTP APIs)**, extended with deterministic machine-readable `error_code`, `request_id`, `trace_id`, `errors` (field validation items), and safe `meta` fields. Stack traces, SQL query text, table/constraint names, and secret values are **never** emitted (`NFR-SEC-05`).

### 7.1 Canonical Problem Details JSON Schema & Example

```json
{
  "type": "https://docs.portfoliobuilder.example/errors/AI_FABRICATION_BLOCKED",
  "title": "AI Output Failed Grounding Verification",
  "status": 422,
  "detail": "The generated suggestion introduced numeric metrics ('42%') not present in your source experience facts and was blocked.",
  "instance": "/api/v1/workspaces/0193df60-1111-7000-8000-000000000001/ai/suggestions",
  "error_code": "AI_FABRICATION_BLOCKED",
  "request_id": "0193df90-aaaa-7000-8000-000000000999",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "timestamp": "2026-12-19T14:42:10.512000Z",
  "errors": [],
  "meta": {
    "blocked_tokens": ["42%"],
    "coaching_hint": "Add real metrics directly to your experience highlights first if you measured quantitative impact."
  }
}
```

#### Field-Level Validation Error Example (`422 VALIDATION_ERROR`)
```json
{
  "type": "https://docs.portfoliobuilder.example/errors/VALIDATION_ERROR",
  "title": "Request Validation Failed",
  "status": 422,
  "detail": "One or more request fields failed validation.",
  "instance": "/api/v1/workspaces/0193df60-1111-7000-8000-000000000001/profile/experiences",
  "error_code": "VALIDATION_ERROR",
  "request_id": "0193df90-bbbb-7000-8000-000000001000",
  "trace_id": "88a12f3577b34da6a3ce929d0e0e9911",
  "timestamp": "2026-12-19T14:43:00.000000Z",
  "errors": [
    {
      "loc": ["body", "end_year_month"],
      "code": "must_be_null_when_current",
      "message": "end_year_month must be null when is_current is true."
    }
  ],
  "meta": {}
}
```

### 7.2 Non-Enumerating `404` vs `403` Tenant Isolation Rule (`ADR-003`, `DOC-P2-03`)
- **Unauthenticated Caller (`No/Expired Session`):** Always `401 AUTH_SESSION_REQUIRED`.
- **Non-Member Probing Another Tenant's `workspace_id` or `organization_id`:** Returns **`404 WORKSPACE_NOT_FOUND`** (or `404 RESOURCE_NOT_FOUND`) rather than `403`, preventing external attackers from enumerating valid workspace or resource UUIDs.
- **Active Workspace Member Lacking Role Permission (e.g., `WS_REVIEWER` attempting `POST .../publish` or `DELETE`):** The caller already legitimately knows the workspace exists, so FastAPI returns **`403 INSUFFICIENT_ROLE_PERMISSION`** with `meta.required_permission` to render accurate UI messaging.

### 7.3 Master Machine-Readable `error_code` Catalog

| HTTP Status | `error_code` | Domain | Trigger Condition |
|---|---|---|---|
| `400` | `MALFORMED_JSON_PAYLOAD` | Transport | Unparseable JSON syntax or invalid UTF-8 byte sequence. |
| `400` | `IDEMPOTENCY_KEY_REQUIRED` | Transport | Required `Idempotency-Key` header missing or malformed on critical `POST`. |
| `400` | `INVALID_PAGINATION_CURSOR` | Transport | Cursor malformed, HMAC invalid, or filter hash mismatch. |
| `400` | `ADMIN_JUSTIFICATION_REQUIRED` | Admin / Support | Missing `X-Admin-Ticket-Id` or `X-Admin-Reason-Code` on `/api/v1/admin/*` or `/support/*`. |
| `400` | `WEBHOOK_SIGNATURE_INVALID` | Billing | Invalid or expired `X-Razorpay-Signature` / `Stripe-Signature` HMAC (`ADR-011`). |
| `401` | `AUTH_SESSION_REQUIRED` | Identity | Missing, expired, or revoked `__Host-pb_session` cookie. |
| `401` | `AUTH_INVALID_CREDENTIALS` | Identity | Wrong email/password (generic non-enumerating message + constant-time dummy hash check). |
| `401` | `SHARED_LINK_AUTH_REQUIRED` | Publishing | Passphrase or valid token required to view restricted shared link (`OQ-PUB-05`). |
| `403` | `CSRF_TOKEN_INVALID` | Security | Missing/mismatched `X-CSRF-Token` or disallowed `Origin` header. |
| `403` | `AUTH_EMAIL_UNVERIFIED` | Identity | Operation requires verified email (`users.email_verified_at IS NOT NULL`). |
| `403` | `AUTH_ACCOUNT_LOCKED_OR_SUSPENDED` | Identity | Temporary brute-force cooldown (`locked_until`) or `SUSPENDED` user/workspace. |
| `403` | `AUTH_STEP_UP_REQUIRED` | Security | Sensitive action requires `step_up_verified_at <= 30m`. |
| `403` | `INSUFFICIENT_ROLE_PERMISSION` | Authorization | Caller is a member of the workspace/org but lacks required permission (`DOC-P2-03`). |
| `403` | `ENTITLEMENT_LIMIT_REACHED` | Billing | Declarative `EntitlementServicePort` cap reached (e.g., `MAX_PORTFOLIOS`, `CUSTOM_DOMAIN_ENABLED`, `AI_MONTHLY_TOKENS`). |
| `403` | `PORTFOLIO_SUSPENDED_MODERATION` | Admin / Publishing | Cannot publish a portfolio under active abuse suspension (`FR-ADM-02`). |
| `404` | `WORKSPACE_NOT_FOUND` | Tenancy | Workspace does not exist **or** caller holds no active membership (anti-enumeration). |
| `404` | `RESOURCE_NOT_FOUND` | All Modules | Scoped entity (`profile`, `portfolio`, `resume`, `media_asset`, `published_version`) not found in workspace. |
| `409` | `CONCURRENCY_VERSION_MISMATCH` | Transport | `If-Match` / `version` does not match persisted row `version`. |
| `409` | `IDEMPOTENCY_KEY_IN_FLIGHT` | Transport | Identical `Idempotency-Key` is currently executing concurrently. |
| `409` | `SLUG_UNAVAILABLE_OR_RESERVED` | Publishing | Handle matches `system_reserved_handles` or active/cooldown `slug_reservations`. |
| `409` | `CUSTOM_DOMAIN_ALREADY_CLAIMED` | Publishing | Hostname is already registered (`status NOT IN ('REVOKED','EXPIRED')`). |
| `409` | `INVALID_STATE_TRANSITION` | Domain | Illegal state machine jump (e.g., approving an already `REJECTED` `AISuggestion` or downloading a `QUEUED` export). |
| `413` | `PAYLOAD_TOO_LARGE` | Transport / Media | JSON body exceeds route byte cap (`<= 512 KiB`) or `size_bytes > 20971520` (`20 MiB`). |
| `422` | `VALIDATION_ERROR` | Transport | `Pydantic v2` schema, `extra="forbid"`, regex, or date-ordering check failed. |
| `422` | `IDEMPOTENCY_PAYLOAD_MISMATCH` | Transport | Reused `Idempotency-Key` with a different request body digest. |
| `422` | `CROSS_WORKSPACE_REFERENCE_INVALID` | Tenancy | Referenced `media_asset_id`, `skill_id`, or career item does not belong to `workspace_id`. |
| `422` | `RICH_TEXT_SANITIZATION_REJECTED` | CMS | Rich-text AST exceeded max depth/size or contained disallowed URI scheme (`NFR-SEC-04`). |
| `422` | `THEME_CONTRAST_VIOLATION` | Templates | Custom `accent_hex` or token fails WCAG 2.1 AA contrast threshold against template schema. |
| `422` | `PUBLISH_READINESS_FAILED` | Publishing | Missing required profile fields (`full_name`, `headline`), unready media, or active slug missing. |
| `422` | `AI_INSUFFICIENT_SOURCE_FACTS` | AI | Source notes/bullets are empty or `< 15` chars (`DOC-P3-05` Layer A pre-flight guard). |
| `422` | `AI_FABRICATION_BLOCKED` | AI | Post-generation `AntiFabricationValidator` blocked invented numbers, entities, or placeholders (`INV-07`). |
| `428` | `PRECONDITION_VERSION_REQUIRED` | Transport | Mutating `PATCH`/`PUT` omitted `If-Match` / `version`. |
| `429` | `RATE_LIMIT_EXCEEDED` | Transport | Redis sliding-window burst rate limit exceeded (`Retry-After` returned). |
| `502` | `AI_PROVIDERS_UNAVAILABLE` | AI | Both primary (`OpenAI`) and fallback (`Anthropic`) adapters timed out or failed (`ADR-010`). |
| `503` | `SERVICE_TEMPORARILY_UNAVAILABLE` | Infra | Upstream dependency unavailable or graceful drain during deployment. |

---

## 8. Redis Sliding-Window Rate Limiting & Standard Headers (`DOC-P4-05` Sec. 4.2)

FastAPI enforces atomic Lua sliding-window rate limits in `ElastiCache Redis` (`DB 0`) keyed by route bucket, returning standardized IETF draft `RateLimit-*` headers on every rate-limited group:

- `RateLimit-Policy`: `"60;w=60"` (quota units; window seconds)
- `RateLimit-Limit`: `60`
- `RateLimit-Remaining`: `57`
- `RateLimit-Reset`: `14` (seconds until window resets / next slot frees)
- `Retry-After`: `14` (emitted on `429 Too Many Requests`)

### 8.1 Baseline Rate-Limit Tiers (`Proposed` Configurable Defaults)

| Bucket ID | Applied Routes | Key Dimension | Default Limit (`Configurable`) | Linked OQ / NFR |
|---|---|---|---|---|
| `rl:auth:login` | `POST /api/v1/auth/login`, `/password-reset/*`, `/step-up/*` | `HMAC(IP)` + `HMAC(email_normalized)` | `10 req / 15 min` per IP; `5 req / 15 min` per account | `NFR-SEC-02` |
| `rl:auth:register` | `POST /api/v1/auth/register` | `HMAC(IP)` | `5 req / 60 min` per IP | `FR-IDN-01` |
| `rl:studio:read` | Authenticated `GET` under `/api/v1/workspaces/*` | `user_id` | `300 req / 60 s` | `NFR-PERF-02` |
| `rl:studio:write` | Authenticated `POST/PUT/PATCH/DELETE` CRUD | `workspace_id` | `120 req / 60 s` | `NFR-PERF-02` |
| `rl:ai:generate` | `POST /api/v1/workspaces/{ws}/ai/suggestions` | `workspace_id` | `10 req / 60 s` burst (ahead of monthly `AIUsage` cap) | `OQ-AI-03`, `FR-AI-05` |
| `rl:domain:verify` | `POST .../domains/{domain_id}/verify` | `workspace_id` | `5 req / 5 min` | `DOC-P4-05` Sec. 4.2 |
| `rl:export:heavy` | Resume PDF/DOCX export & Workspace GDPR export | `workspace_id` | `10 req / 15 min` (resume), `2 req / 24 h` (GDPR archive) | `NFR-PERF-03` |
| `rl:public:resolve` | `GET /api/v1/public/portfolios/resolve` (cache misses) | `HMAC(Client-IP)` / Internal SSR key | `600 req / 60 s` per client IP at WAF; `5,000 req / 60 s` internal SSR | `NFR-PERF-01` |
| `rl:public:beacon` | `POST /api/v1/public/analytics/events`, `/abuse-reports` | `HMAC(Client-IP)` | `60 req / 60 s` (analytics), `5 req / 60 min` (abuse report) | `FR-ANL-01`, `FR-ADM-02` |
