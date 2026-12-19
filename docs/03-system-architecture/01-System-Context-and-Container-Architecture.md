# Phase 3: System Context, Container, and Component Architecture

**Document ID:** `DOC-P3-01`  
**Phase:** Phase 3 - System Architecture Design  
**Status:** `Proposed` (Incorporating `Confirmed` Stack Decisions `ADR-007`..`ADR-011`; Submitted for Phase 3 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`AGENTS.md`](../../AGENTS.md), [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md), [`01-Product-Requirements-Document.md`](../02-product-requirements/01-Product-Requirements-Document.md)

---

## 1. Purpose and Epistemic Scope

This specification defines the system-level runtime architecture for **Portfolio Builder**, translating the Phase 2 Product Requirements (`DOC-P2-01`..`DOC-P2-05`) and the Engineering Lead's 2026-12-19 technology stack approvals (`ADR-007` through `ADR-011`) into C4 context, container, and component models plus end-to-end request/response flows.

### 1.1 Epistemic Tagging Summary

| Classification | Application in `DOC-P3-01` |
|---|---|
| `Confirmed` | Approved stack decisions (`Next.js` App Router, `Python FastAPI` modular monolith, `PostgreSQL` + `SQLAlchemy 2.0` + `Alembic`, `Redis` + `ARQ`, `AWS` native hosting, `OpenAI` + `Anthropic` AI adapters, `Razorpay` + `Stripe` billing adapters) and foundational invariants (`ADR-001`..`ADR-011`). |
| `Proposed` | Detailed container sizing, OpenAPI codegen pipeline mechanics, internal component boundaries, and sequence timeouts awaiting Phase 3 Gate sign-off. |
| `Inferred` | Strict zero-direct-DB rule in Next.js, async worker unification in Python, and presigned S3 upload/export flows derived directly from `ADR-007`..`ADR-009`. |
| `Open` | Transactional email vendor (`OQ-TECH-05`), commercial plan tiers (`OQ-BILL-01..02`), and third-party APM add-ons (`OQ-TECH-06`), preserved behind clean adapter seams. |

---

## 2. Approved Technology Stack Matrix (`Confirmed` via `ADR-007`..`ADR-011`)

On **19 December 2026 (IST)**, Engineering Lead **Ashish Nigam** approved the concrete application, data, infrastructure, AI, and billing stack recorded below:

| Architectural Layer | Approved Selection | Governing ADR & Resolved OQ | Core Architectural Role |
|---|---|---|---|
| **Frontend Web & Public Rendering** | `Next.js` (TypeScript, App Router, React Server Components) | `ADR-007` (`OQ-TECH-01`) | Serves the authenticated Workspace Studio UI and SSR/ISR SEO-optimized public portfolios (`Mode A/B/C`). **Zero direct database or Redis access**; communicates exclusively with FastAPI via typed OpenAPI 3.1 contracts. |
| **Backend Modular Monolith** | `Python 3.12+` with `FastAPI` + `Pydantic v2` | `ADR-001`, `ADR-007` (`OQ-TECH-01`) | Authoritative domain backend owning all 16 bounded modules, server-side `Workspace` RBAC/isolation (`ADR-003`), OpenAPI schema generation, AI orchestration, and webhook ingestion. |
| **Relational Database & ORM** | `PostgreSQL 16+` + `SQLAlchemy 2.0` (Async `asyncpg`) + `Alembic` | `ADR-008` (`OQ-TECH-02`) | Transactional source of truth for `Users`, `Workspaces`, `ProfessionalProfiles`, `Portfolios`, `PublishedVersions`, `Resumes`, `AISuggestions`, `Billing`, and append-only `AuditLogs`. Unifies schema and domain logic in Python (superseding Node-only ORMs). |
| **Cache, Rate Limits & Job Queue** | `Redis 7+` + Python `ARQ` (`asyncio` worker & cron) | `ADR-008` (`OQ-TECH-03`) | Powers sliding-window rate limits, session revocation caches, hot `PublishedVersion` snapshot cache, idempotency locks, and native `asyncio` background jobs (PDF export, DNS polling, webhook processing, media scanning) from the same Python codebase. |
| **Cloud Compute & Storage** | `AWS` Native: `ECS Fargate` (`web`, `api`, `worker`), `RDS PostgreSQL`, `ElastiCache Redis`, `S3` | `ADR-009` (`OQ-TECH-04`) | Stateless containerized compute in private VPC subnets, managed encrypted persistence, and presigned S3 object storage for workspace media and resume exports. |
| **Edge CDN, Routing & TLS** | `Amazon CloudFront` + `ALB` + `AWS ACM` (+ Multi-Tenant Custom Domain TLS Strategy) | `ADR-006`, `ADR-009` (`OQ-TECH-04`) | Serves `platform.com/username`, `username.platform.com` (wildcard ACM), and verified `www.username.com` custom domains with explicit ACM quota protection (`DOC-P3-04`). |
| **AI Provider Gateway** | Provider-Agnostic `AIGatewayPort`: `OpenAI` (Primary) + `Anthropic` (Fallback) | `ADR-005`, `ADR-010` (`OQ-AI-01`) | Enforces grounded career prompts, anti-fabrication validation, `AISuggestion` human review (`Reject / Edit / Approve`), and `AIUsage` token metering (`DOC-P3-05`). |
| **Billing Provider Gateway** | Provider-Agnostic `PaymentGatewayPort`: `Razorpay` (India) + `Stripe` (Global) | `ADR-011` (`OQ-BILL-03`) | Supports Indian UPI/cards/GST (`Razorpay`) and global SaaS subscriptions/B2B invoicing (`Stripe`) decoupled from feature entitlements (`EntitlementService`). |
| **Secrets & Encryption** | `AWS Secrets Manager` + `AWS KMS` | `ADR-009` (`NFR-SEC-02,05`) | Injects runtime credentials into `ECS Fargate` tasks and encrypts RDS, ElastiCache, S3, and audit archives at rest (`DOC-P3-06`). |
| **Observability Baseline** | `OpenTelemetry` (`OTel`) + Structured JSON Logs + `Amazon CloudWatch` | `Proposed` (`OQ-TECH-06`) | Propagates `traceparent` + `X-Request-ID` across Next.js, FastAPI, SQLAlchemy, Redis, and `ARQ` workers (`DOC-P3-06`). |
| **Transactional Email Seam** | Provider-Agnostic `EmailDeliveryPort` (`Amazon SES` `Proposed`) | `Open` (`OQ-TECH-05`) | Decouples verification, password recovery, B2B cohort invites, and domain alert emails until `OQ-TECH-05` confirmation. |

### 2.1 Why `ARQ` Was Selected Over `Celery` (`Confirmed` via `ADR-008`)

Because `FastAPI` + `SQLAlchemy 2.0` (`AsyncSession`) + `httpx` + async AI/storage clients operate natively on Python's `asyncio` event loop, **`ARQ`** was selected as the Redis-backed worker framework over `Celery`:
1. **Zero Sync/Async Bridging Friction:** `ARQ` executes async coroutines natively inside a single event loop per worker process, directly reusing the monolith's `AsyncSession` Unit-of-Work and domain services without `asyncio.run()` wrapper hacks or `gevent` monkey-patching hazards.
2. **Built-In Deterministic Job IDs & Cron:** `ARQ` supports Redis-atomic job deduplication (`_job_id`) and native `cron` definitions, cleanly driving periodic custom-domain DNS verification (`FR-PUB-04`), TLS health checks, and billing webhook reconciliation.
3. **Lightweight Operational Footprint:** `ARQ` avoids AMQP broker overhead, complex serializer security surfaces, and heavy worker memory overhead on `ECS Fargate`, while remaining encapsulated behind an internal `JobQueuePort` interface.

---

## 3. C4 Level 1: System Context Architecture

```mermaid
flowchart TB
    subgraph Actors["Users & External Actors"]
        B2C["B2C Career User<br/>(Student, Fresher, Professional,<br/>Developer, Designer, Consultant, Founder)"]
        B2B["B2B Org Admin & Reviewer<br/>(University Placement, Bootcamp, Company)"]
        VIS["Public / Shared-Link Visitor<br/>(Recruiter, Hiring Manager, Client)"]
        OPS["Platform & Support Admin<br/>(Internal Operations Staff)"]
    end

    PB["Portfolio Builder Platform<br/>(AWS Hosted Modular Monolith SaaS)<br/>Next.js Web + Python FastAPI + ARQ Worker"]

    subgraph ExtSystems["External Integrated Systems"]
        OAI["OpenAI API<br/>(Primary Grounded LLM Adapter)"]
        ANT["Anthropic API<br/>(Fallback Grounded LLM Adapter)"]
        RZP["Razorpay Gateway<br/>(India UPI, Cards, Mandates, GST)"]
        STR["Stripe Gateway<br/>(Global Subscriptions & B2B Invoicing)"]
        DNS["Public DNS & Certificate Authorities<br/>(Customer Registrars, AWS ACM / ACME)"]
        IDP["External OAuth / B2B SSO IdPs<br/>(Conditional Seam - OQ-WS-01)"]
        EMAIL["Transactional Email Provider<br/>(EmailDeliveryPort Seam - OQ-TECH-05)"]
    end

    B2C -->|"Authors Profile, Portfolios, Resumes;<br/>Reviews AI Suggestions (HTTPS)"| PB
    B2B -->|"Manages Cohorts, Invites, Readiness<br/>& Org Billing (HTTPS)"| PB
    VIS -->|"Views Published Portfolios across<br/>Path, Subdomain & Custom Domains (HTTPS)"| PB
    OPS -->|"Moderates Abuse, Manages Templates<br/>& Audited Support Diagnostics (HTTPS)"| PB

    PB -->|"Minimized Career Context -> Structured JSON<br/>(Primary HTTPS)"| OAI
    PB -->|"Circuit-Breaker Failover<br/>(Fallback HTTPS)"| ANT
    PB <-->|"Checkout Links & Signed Webhooks<br/>(HTTPS + HMAC)"| RZP
    PB <-->|"Checkout Sessions, Portal & Signed Webhooks<br/>(HTTPS + HMAC)"| STR
    PB -->|"TXT/CNAME Ownership Lookups &<br/>TLS Provisioning"| DNS
    PB <-->|"OIDC / OAuth2 Handshake"| IDP
    PB -->|"Verification, Recovery, Invite<br/>& Domain Alert Emails"| EMAIL
```

---

## 4. C4 Level 2: Container Architecture

### 4.1 Strict Frontend-to-Backend Boundary Rule (`Confirmed` via `ADR-007`)

`Next.js` acts strictly as a presentation, SSR/ISR rendering, and BFF proxy tier:
- **Permitted in `Next.js`:** React Server Components (RSC), client editor interactivity, host/path URL normalization middleware, SEO metadata emission, and typed HTTP calls to `FastAPI` (`/api/v1/*`).
- **Strictly Prohibited in `Next.js`:** Direct `PostgreSQL` connections (`pg`, `Prisma`, `Drizzle`), direct `Redis` connections, direct `OpenAI`/`Anthropic` SDK calls, direct `Razorpay`/`Stripe` secret-key calls, or business-rule RBAC overrides.

```mermaid
flowchart TB
    Internet["Internet Clients & Custom Domains<br/>(HTTPS TLS 1.2/1.3)"]

    subgraph AWS["AWS Cloud Account / Multi-AZ VPC"]
        subgraph Edge["Edge & Ingress Tier"]
            CF["Amazon CloudFront + AWS WAFv2<br/>(Platform CDN, Subdomain Wildcard,<br/>Multi-Tenant Custom Domain TLS)"]
            ALB["Application Load Balancer (ALB)<br/>(Host & Path Routing)"]
        end

        subgraph Compute["Private Application Subnets (ECS Fargate)"]
            WEB["Next.js Web Container (web)<br/>TypeScript, App Router, SSR/ISR<br/>Zero Direct DB/Redis Access"]
            API["FastAPI Modular Monolith (api)<br/>Python 3.12, Pydantic v2, 16 Modules<br/>Authoritative RBAC & OpenAPI 3.1"]
            WRK["Python Async Worker (worker)<br/>ARQ Consumers + Cron Scheduler<br/>Same Monolith Codebase"]
        end

        subgraph Data["Private Isolated Data Subnets & Storage"]
            PG[("Amazon RDS PostgreSQL 16<br/>Canonical Profile, Snapshots,<br/>Tenancy, Billing & Audit")]
            RDS_CACHE[("Amazon ElastiCache Redis 7<br/>Sessions, Rate Limits, Snapshot Cache,<br/>ARQ Job Queues & Locks")]
            S3_PRIV[("Amazon S3 (Private Bucket)<br/>Draft Media, Resume PDF Exports,<br/>Resume Imports (Presigned URLs)")]
            S3_PUB[("Amazon S3 (Published Assets)<br/>Immutable Published Media<br/>Served via CloudFront OAC")]
            SM["AWS Secrets Manager & KMS<br/>(Encrypted Keys & Credentials)"]
        end
    end

    ExtAI["OpenAI (Primary) / Anthropic (Fallback)"]
    ExtPay["Razorpay / Stripe APIs & Webhooks"]

    Internet --> CF
    CF -->|"Studio & Public Portfolio Requests"| ALB
    CF -->|"Published Media (/pub-media/*)<br/>via Origin Access Control"| S3_PUB
    ExtPay -->|"Signed Webhooks (/api/v1/webhooks/*)"| CF

    ALB -->|"UI & Public Portfolio Routes"| WEB
    ALB -->|"/api/v1/* Direct API & Webhooks"| API

    WEB -->|"Internal Typed OpenAPI HTTP<br/>(Session / Service Context)"| API

    API -->|"SQLAlchemy 2.0 Async + Alembic"| PG
    API -->|"Cache, Rate Limit, Enqueue Jobs"| RDS_CACHE
    API -->|"Mint Presigned Upload/Download URLs"| S3_PRIV
    API -->|"Grounded AI Requests"| ExtAI
    API -->|"Billing APIs"| ExtPay

    WRK -->|"Dequeue & Cron Poll"| RDS_CACHE
    WRK -->|"SQLAlchemy 2.0 Async"| PG
    WRK -->|"Validate Media, Render PDF,<br/>Promote Published Media"| S3_PRIV
    WRK -->|"Copy Verified Public Assets"| S3_PUB

    WEB -.->|"Task Startup Secrets"| SM
    API -.->|"Task Startup Secrets"| SM
    WRK -.->|"Task Startup Secrets"| SM
```

---

## 5. C4 Level 3: Component & Contract Synchronization Architecture

### 5.1 OpenAPI-Driven Contract Pipeline (`Proposed` Implementation of `ADR-007`)

To guarantee zero schema drift between `Python FastAPI` and `Next.js TypeScript`:
1. **Single Schema Authority:** Every FastAPI router declares explicit `Pydantic v2` request/response models and structured error envelopes (`DOC-P2-01`, Phase 5 API spec).
2. **Deterministic OpenAPI Export:** A repository script exports `openapi.json` directly from the FastAPI application graph without requiring a live database connection.
3. **Generated TypeScript SDK:** `openapi-typescript` (paired with a thin `openapi-fetch` wrapper) generates strict TypeScript types consumed by Next.js Server Components, Route Handlers, and client hooks.
4. **CI Drift Gate (Phase 8+):** Pull requests fail CI automatically if `Pydantic` contract changes are committed without regenerating and typechecking the frontend OpenAPI client.

```mermaid
flowchart LR
    subgraph Backend["FastAPI Modular Monolith (Python)"]
        MW["Request Middleware Stack<br/>Correlation ID, Auth Session,<br/>Rate Limit, Structured Logging"]
        AUTHZ["Authorization & Workspace Guard<br/>(Server-Side Membership Lookup)"]
        MODS["16 Bounded Domain Modules<br/>(Application Services + Domain Models)"]
        UOW["SQLAlchemy 2.0 Async UnitOfWork<br/>(WorkspaceScopedRepository)"]
        OUT["Post-Commit Event & ARQ Dispatcher"]
    end

    subgraph Frontend["Next.js Web Tier (TypeScript)"]
        PROXY["Host & Path Routing Middleware<br/>(Mode A / B / C Normalization)"]
        STUDIO["Workspace Studio Route Group<br/>(Profile, Portfolio, Resume, AI Diff UI)"]
        PUBSSR["Public Portfolio SSR/ISR Renderer<br/>(Versioned First-Party Templates)"]
        SDK["Generated Typed OpenAPI Client<br/>(Forwards Request Cookies & Trace IDs)"]
    end

    PROXY --> STUDIO
    PROXY --> PUBSSR
    STUDIO --> SDK
    PUBSSR --> SDK
    SDK -->|"HTTPS / Internal ALB"| MW
    MW --> AUTHZ --> MODS --> UOW
    MODS --> OUT
```

---

## 6. End-to-End Request and Background Job Sequence Flows

### 6.1 Flow A: Authenticated Workspace Profile Update (`UJ-02`, `FR-PROF-01`)

```mermaid
sequenceDiagram
    autonumber
    actor User as Authenticated User (WS_OWNER)
    participant Web as Next.js Studio (App Router)
    participant API as FastAPI Monolith (/api/v1)
    participant Redis as ElastiCache Redis
    participant PG as RDS PostgreSQL

    User->>Web: Edit Experience entry & click Save
    Web->>API: PATCH /api/v1/workspaces/{wsId}/experiences/{expId}<br/>(Cookie: session_id, X-CSRF-Token, X-Request-ID)
    API->>Redis: Lookup session revocation & sliding rate limit
    Redis-->>API: Session active, rate limit OK
    API->>PG: Verify WorkspaceMember(user_id, wsId) -> role = WS_OWNER
    API->>API: Validate Pydantic schema, dates & sanitize rich-text AST
    API->>PG: UPDATE experiences WHERE id = :expId AND workspace_id = :wsId<br/>+ Recompute completeness score (Single Transaction)
    PG-->>API: Committed entity state (PublishedVersion untouched)
    API-->>Web: 200 OK (Typed ExperienceResponse DTO)
    Web-->>User: Render updated canonical profile & readiness score
```

### 6.2 Flow B: Multi-Mode Public Portfolio Resolution (`UJ-05`, `FR-PUB-01..04`, `NFR-PERF-01`)

Public portfolio reads are strictly isolated from mutable drafts (`INV-05`) and external AI/worker availability (`NFR-REL-01`):

```mermaid
sequenceDiagram
    autonumber
    actor Visitor as Public Visitor (P-EXT-01)
    participant CF as CloudFront CDN
    participant Web as Next.js Public Renderer
    participant API as FastAPI Public Resolver
    participant Redis as ElastiCache Redis
    participant PG as RDS PostgreSQL

    Visitor->>CF: GET https://kabir.platform.com (or /kabir or www.kabir.dev)
    alt Edge Cache Hit
        CF-->>Visitor: 200 OK Cached SSR HTML (TTFB < 100ms)
    else Edge Cache Miss / Revalidate
        CF->>Web: Forward GET with Host / X-Forwarded-Host + X-Origin-Verify
        Web->>API: GET /api/v1/public/portfolios/resolve?host=kabir.platform.com&path=/
        API->>Redis: GET pub_snapshot:{normalized_host_or_slug}
        alt Redis Snapshot Hit
            Redis-->>API: Immutable PublishedVersion JSON payload
        else Redis Miss
            API->>PG: SELECT PublishedVersion JOIN DomainMapping/Slug<br/>WHERE status = 'ACTIVE' AND portfolio_state = 'PUBLISHED'
            PG-->>API: Immutable PublishedVersion (or None)
            API->>Redis: SETEX pub_snapshot:{key} (TTL + tag index)
        end
        API-->>Web: 200 OK Snapshot DTO (pinned templateId + templateVersion + SEO flags)
        Web->>Web: Render semantic HTML via first-party Template Renderer<br/>Set canonical URL & robots meta (index/noindex)
        Web-->>CF: 200 OK HTML + Cache-Control (s-maxage, stale-while-revalidate)
        CF-->>Visitor: 200 OK Rendered Portfolio
    end
```

### 6.3 Flow C: Validated Workspace Media Upload (`FR-MED-01..02`, `NFR-SEC-04`)

User files bypass application memory buffers via constrained S3 presigned `PUT`/`POST` policies while keeping strict server-side verification:

```mermaid
sequenceDiagram
    autonumber
    actor User as Workspace User
    participant Web as Next.js Studio
    participant API as FastAPI Media Module
    participant S3P as S3 Private Staging/Workspace Bucket
    participant Redis as Redis (ARQ Queue)
    participant Wrk as Python ARQ Worker
    participant PG as RDS PostgreSQL

    User->>Web: Select project screenshot (PNG, 1.4 MB)
    Web->>API: POST /api/v1/workspaces/{wsId}/media/upload-intents<br/>(filename, declaredMime, sizeBytes, purpose)
    API->>PG: Verify WS_OWNER/WS_EDITOR + check workspace storage quota
    API->>PG: INSERT MediaAsset (status = PENDING_UPLOAD, workspace_id = wsId)
    API->>S3P: Generate short-lived Presigned PUT URL (exact Content-Length & MIME lock)
    API-->>Web: 201 Created (mediaId, presignedUrl, expiresIn=300s)
    Web->>S3P: PUT binary object directly to s3://private/{wsId}/staging/{mediaId}
    S3P-->>Web: 200 OK
    Web->>API: POST /api/v1/workspaces/{wsId}/media/{mediaId}/complete
    API->>Redis: Enqueue ARQ job validate_and_finalize_media(wsId, mediaId)
    Wrk->>S3P: Stream header & payload: verify magic bytes, dimensions, strip EXIF/scripts
    alt Valid & Safe Asset
        Wrk->>S3P: Move/tag sanitized object under workspace private prefix
        Wrk->>PG: UPDATE MediaAsset SET status = READY_PRIVATE
    else Malicious or Invalid Payload
        Wrk->>S3P: Delete staging object immediately
        Wrk->>PG: UPDATE MediaAsset SET status = REJECTED_SECURITY + AuditLog
    end
```

### 6.4 Flow D: Deterministic Resume Version Save & PDF Export (`UJ-06`, `FR-RES-03..04`)

```mermaid
sequenceDiagram
    autonumber
    actor User as Workspace User
    participant Web as Next.js Resume Studio
    participant API as FastAPI Resume Module
    participant PG as RDS PostgreSQL
    participant Redis as Redis (ARQ Queue)
    participant Wrk as Python ARQ Worker (PDF Engine)
    participant S3P as S3 Private Bucket

    User->>Web: Click "Save Version & Export PDF"
    Web->>API: POST /api/v1/workspaces/{wsId}/resumes/{resId}/versions/export
    API->>PG: Verify WS_OWNER + freeze immutable ResumeVersion snapshot<br/>+ INSERT ExportJob (status = QUEUED)
    API->>Redis: Enqueue ARQ job render_resume_pdf(_job_id="export:{versionId}")
    API-->>Web: 202 Accepted (resumeVersionId, exportJobId, status = QUEUED)
    Wrk->>PG: Load immutable ResumeVersion JSON + workspace check
    Wrk->>Wrk: Render ATS-clean selectable-text PDF via deterministic template<br/>(Zero external network access inside renderer)
    Wrk->>S3P: Upload PDF to s3://private/{wsId}/resumes/{versionId}.pdf (KMS encrypted)
    Wrk->>PG: UPDATE ExportJob SET status = COMPLETED, s3_key = ...
    Web->>API: GET /api/v1/workspaces/{wsId}/resumes/{resId}/versions/{versionId}/download
    API->>PG: Verify workspace read permission on ResumeVersion
    API->>S3P: Mint short-lived Presigned GET URL (TTL = 60s, Content-Disposition: attachment)
    API-->>Web: 200 OK (downloadUrl)
    Web-->>User: Browser downloads ATS-clean PDF
```

---

## 7. Failure Isolation and Resilience Guarantees (`NFR-REL-01..03`)

1. **Public Portfolio Autonomy (`Confirmed`):** Public portfolio rendering depends only on `CloudFront`, `Next.js`, `FastAPI` read endpoints, `Redis`, `PostgreSQL` `PublishedVersion` snapshots, and `S3` published media. Complete failure of `OpenAI`, `Anthropic`, `Razorpay`, `Stripe`, or `ARQ` workers causes **zero downtime** on live user portfolios (`NFR-REL-01`).
2. **Stateless Horizontal Scaling (`Confirmed` via `ADR-009`):** `Next.js`, `FastAPI`, and `ARQ` containers hold zero local disk state; any task replacement or scale-out event on `ECS Fargate` preserves session continuity via `PostgreSQL` and `Redis`.
3. **Bounded Upstream Timeouts (`Proposed` per `NFR-PERF-03`):** Every external adapter (`OpenAI`, `Anthropic`, `Razorpay`, `Stripe`, DNS resolvers) runs with explicit `httpx` connection and read timeouts so slow third-party APIs cannot exhaust FastAPI worker coroutines or DB connection pools.
