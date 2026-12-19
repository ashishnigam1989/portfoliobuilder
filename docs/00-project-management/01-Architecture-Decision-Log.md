# Architecture Decision Log (ADR)

**Project:** Portfolio Builder (`ashishnigam1989/portfoliobuilder`)  
**Maintainer:** Engineering Lead (Ashish Nigam)  
**Last Updated:** 2026-12-19

This log records confirmed architectural and foundational product-engineering decisions for Portfolio Builder. Once an ADR is marked `Confirmed`, contributors and AI agents must treat it as an invariant constraint unless superseded by a newer approved ADR.

## ADR Index

| ID | Title | Status | Date |
|---|---|---|---|
| [ADR-001](#adr-001-modular-monolith-starting-architecture) | Modular Monolith Starting Architecture | `Confirmed` | 2026-12-19 |
| [ADR-002](#adr-002-greenfield-repository-baseline-in-ashishnigam1989portfoliobuilder-skipping-legacy-intern-cms) | Greenfield Repository Baseline in `ashishnigam1989/portfoliobuilder` (Skipping Legacy Intern CMS) | `Confirmed` | 2026-12-19 |
| [ADR-003](#adr-003-workspace-as-server-side-ownership-and-authorization-boundary) | Workspace as Server-Side Ownership and Authorization Boundary | `Confirmed` | 2026-12-19 |
| [ADR-004](#adr-004-separation-of-professional-profile-source-of-truth-from-portfolio-and-resume-presentations) | Separation of Professional Profile (Source of Truth) from Portfolio and Resume Presentations | `Confirmed` | 2026-12-19 |
| [ADR-005](#adr-005-day-one-ai-assistance-with-provider-abstraction-and-mandatory-user-approval) | Day-One AI Assistance with Provider Abstraction and Mandatory User Approval | `Confirmed` | 2026-12-19 |
| [ADR-006](#adr-006-multi-mode-portfolio-publishing-path-url-subdomain-custom-domain) | Multi-Mode Portfolio Publishing (Path URL, Subdomain, Custom Domain) | `Confirmed` | 2026-12-19 |
| [ADR-007](#adr-007-frontend-and-backend-application-stack-nextjs-app-router-and-python-fastapi-modular-monolith) | Frontend and Backend Application Stack (`Next.js` App Router and `Python FastAPI` Modular Monolith) | `Confirmed` | 2026-12-19 |
| [ADR-008](#adr-008-persistence-async-orm-caching-and-background-worker-stack-postgresql-sqlalchemy-20-alembic-redis-arq) | Persistence, Async ORM, Caching, and Background Worker Stack (`PostgreSQL`, `SQLAlchemy 2.0`, `Alembic`, `Redis`, `ARQ`) | `Confirmed` | 2026-12-19 |
| [ADR-009](#adr-009-aws-native-cloud-topology-and-scalable-3-mode-custom-domain-tls-architecture) | AWS Native Cloud Topology and Scalable 3-Mode Custom-Domain TLS Architecture | `Confirmed` | 2026-12-19 |
| [ADR-010](#adr-010-provider-agnostic-ai-gateway-with-openai-primary-and-anthropic-fallback-adapters) | Provider-Agnostic AI Gateway with `OpenAI` Primary and `Anthropic` Fallback Adapters | `Confirmed` | 2026-12-19 |
| [ADR-011](#adr-011-provider-agnostic-dual-billing-gateway-razorpay-for-india-and-stripe-for-global) | Provider-Agnostic Dual Billing Gateway (`Razorpay` for India and `Stripe` for Global) | `Confirmed` | 2026-12-19 |

---

## ADR-001: Modular Monolith Starting Architecture

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)

### Context
Portfolio Builder spans identity, workspaces, B2B organizations, structured career profiles, versioned portfolio templates, multi-domain publishing, resume generation, AI content assistance, media management, billing, analytics, administration, and security auditing. Starting with distributed microservices would introduce network complexity, distributed transactions, operational overhead, and deployment friction before product-market workflows stabilize. Conversely, an unstructured monolith risks tight coupling between career data, rendering, AI providers, and tenancy rules.

### Decision
Build and deploy Portfolio Builder initially as a **modular monolith** organized around explicit, decoupled internal domain modules:
`Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, and `Audit`.

Cross-module interactions must occur via explicit application service contracts or domain interfaces rather than arbitrary cross-module table writes.

### Consequences
- **Positive:** Single deployable unit (plus background worker capability within the same codebase), transactional consistency, simpler local development and CI/CD, lower cloud cost, and clean extraction seams if a specific module (such as public edge rendering or async export generation) requires independent scaling later.
- **Negative / Trade-offs:** Requires disciplined code review and architectural linting in Phases 8+ to prevent module boundary erosion.

### Alternatives Considered
- **Distributed Microservices from Day One:** Rejected due to high operational and coordination overhead for a greenfield product.
- **Unlayered Monolith:** Rejected due to high risk of entangling `Profile`, `Portfolio`, `Resume`, and `Workspace` authorization logic.

---

## ADR-002: Greenfield Repository Baseline in `ashishnigam1989/portfoliobuilder` (Skipping Legacy Intern CMS)

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)

### Context
Initial exploratory planning considered auditing and potentially extending an earlier intern-built CMS prototype. On 19 December 2026 (IST), the Engineering Lead evaluated project goals and repository boundaries and confirmed that Portfolio Builder should start cleanly in the dedicated repository `https://github.com/ashishnigam1989/portfoliobuilder` without importing legacy prototype code or coupling to unrelated repositories.

### Decision
1. Establish `https://github.com/ashishnigam1989/portfoliobuilder` as a **100% greenfield SaaS repository** starting at Phase 0 (Project Initiation).
2. Skip importing or migrating any legacy intern CMS codebase.
3. Close Phase 1 (`Existing System Analysis`) via a formal greenfield baseline record (`docs/01-existing-system-analysis/01-Greenfield-Baseline-Record.md`) and mark legacy-CMS audit questions (`Section 23.3`) as `Superseded by ADR-002 (Greenfield)`.
4. Keep the application technology stack intentionally `Open` during Phase 0 so stack selection is made deliberately in Phase 3 based on approved Phase 2 product requirements.

### Consequences
- **Positive:** Eliminates prototype technical debt, unverified security assumptions, and schema compromises; enables clean domain modeling for `Workspace`, `Professional Profile`, `Portfolio`, and `Resume` from day one.
- **Negative / Trade-offs:** Every foundational module (authentication, CMS forms, template rendering, publishing) must be designed and built cleanly across Phases 2-9 rather than inherited.

### Alternatives Considered
- **Import and Refactor Legacy Intern CMS:** Rejected by Engineering Lead decision on 2026-12-19 to avoid inheriting prototype constraints misaligned with multi-presentation B2C/B2B SaaS architecture.

---

## ADR-003: Workspace as Server-Side Ownership and Authorization Boundary

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)

### Context
Portfolio Builder serves both self-serve individuals (B2C) and organizations such as colleges, universities, and employers (B2B). Tying resources directly and exclusively to a `UserId` without an intermediate tenancy boundary makes B2B cohort administration, future delegated collaboration, billing scoping, and strict tenant isolation brittle and error-prone.

### Decision
1. Establish `Workspace` as the mandatory ownership, data-scoping, and authorization boundary for all tenant resources (`ProfessionalProfile`, `Portfolio`, `Resume`, `MediaAsset`, `DomainMapping`, `AISuggestion`, `AIUsage`, and workspace settings).
2. Enforce authentication, active workspace membership, and role-based permissions **strictly on the server** across every API endpoint, query, background job, webhook, and AI request.
3. Separate platform-wide administrative roles (`Platform Admin`, `Support Admin`) from tenant roles (`Workspace Owner`, `Workspace Member`, `Organization Admin`) and require immutable `Audit` logging for privileged admin actions.

### Consequences
- **Positive:** Uniform authorization model across B2C personal workspaces and B2B organizational contexts; strong defense against insecure direct object references (IDOR) and cross-tenant data leaks.
- **Negative / Trade-offs:** Every repository query, service method, and automated test suite must carry explicit workspace context and negative cross-workspace isolation tests.

### Alternatives Considered
- **User-Only Ownership (`user_id` without `workspace_id`):** Rejected because it blocks clean B2B organizational management and shared billing/governance models.
- **Client-Side / Route-Only Role Guards:** Rejected as insecure.

---

## ADR-004: Separation of Professional Profile (Source of Truth) from Portfolio and Resume Presentations

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)

### Context
Conventional website builders store user text directly inside page blocks or template slots. When a user wants to switch visual templates, maintain multiple targeted resumes, or tailor presentations for different audiences (for example, software engineering vs consulting), page-coupled content forces repetitive copy-pasting and causes data drift.

### Decision
Model career identity and career outputs as three distinct domain concepts:
1. **`Professional Profile` (Canonical Source of Truth):** Holds structured, presentation-agnostic career entities (headline, bio, contact details, work experiences, education, skills, projects, certifications, achievements, social links).
2. **`Portfolio` (Visual Web Presentation):** References `Professional Profile` items and stores presentation configuration (versioned template ID, theme settings, section visibility and order, optional presentation-scoped overrides, draft vs published snapshots, and URL/domain bindings).
3. **`Resume` (Role-Targeted Document Presentation):** Independently references `Professional Profile` items and stores resume layout selection, target role metadata, curated item/bullet selection, section ordering, and version history.

### Consequences
- **Positive:** Users update career facts once in `Professional Profile` and reuse them across multiple portfolios and role-specific resumes; switching portfolio templates preserves all underlying career data.
- **Negative / Trade-offs:** Requires clear UX and domain rules (to be finalized in Phase 2/4) governing presentation-specific overrides vs canonical profile updates and draft-to-published snapshot synchronization.

### Alternatives Considered
- **Store Content Inside Portfolio Page Blocks:** Rejected because it reduces the product to a generic page builder and breaks multi-resume / multi-template reuse.
- **Treat Resume as a PDF Printout of Portfolio:** Rejected because effective resumes require dense, role-specific selection, ATS-friendly structure, and version tracking distinct from web portfolios.

---

## ADR-005: Day-One AI Assistance with Provider Abstraction and Mandatory User Approval

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)

### Context
AI-assisted writing, summary improvement, and role alignment are core differentiators of Portfolio Builder from day one. However, direct coupling to a single LLM SDK creates vendor lock-in, silent auto-writes erode user trust, and ungrounded generation risks fabricating degrees, employers, or achievements on a user's professional record.

### Decision
1. Include AI assistance as a day-one capability encapsulated behind a **provider-agnostic `AI` module interface** handling prompt versioning, data minimization, timeouts/retries, output validation, and `AIUsage` metering.
2. Enforce a mandatory **human-in-the-loop approval state machine** for all AI content operations:
   `Existing User Content -> Explicit AI Request -> Pending Suggestion -> User Action (Reject | Edit | Approve) -> Persist Approved Content`.
3. Enforce a strict **zero-fabrication policy**: prompts and validators must ground outputs solely in user-provided facts and must never invent employers, titles, dates, degrees, certifications, skills, projects, or metrics. Never auto-save or auto-publish unapproved AI suggestions.

### Consequences
- **Positive:** Protects user credibility and data integrity, prevents vendor lock-in, provides clear cost/quota observability, and satisfies privacy minimization principles.
- **Negative / Trade-offs:** Requires dedicated UI states and backend suggestion tracking rather than fire-and-overwrite text replacement.

### Alternatives Considered
- **In-Place Auto-Overwrite of User Fields:** Rejected due to risk of unwanted edits and loss of user voice/facts.
- **Direct Vendor SDK Calls in Controllers/Frontend:** Rejected due to security, secret exposure, and vendor lock-in risks.

---

## ADR-006: Multi-Mode Portfolio Publishing (Path URL, Subdomain, Custom Domain)

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)

### Context
Different user segments and subscription tiers need flexible web presence options: students and freshers need instant zero-configuration sharing (`platform.com/username` or `username.platform.com`), while freelancers, consultants, and senior professionals often require branded custom domains (`www.username.com`). In addition, editing a portfolio must not expose half-finished work on live URLs, and custom domains introduce DNS/TLS security risks if unverified.

### Decision
1. Architect the `Publishing` and routing layer from the outset to resolve published portfolios across all three URL modes:
   - **Path-based URL:** `platform.com/username`
   - **Platform Subdomain:** `username.platform.com`
   - **Custom Domain:** `www.username.com`
2. Separate mutable **draft** portfolio state from versioned **published** snapshots so live visitors only see explicitly published versions.
3. Require server-enforced slug/subdomain reservation lists and cryptographic/DNS ownership verification (TXT/CNAME challenge) prior to activating custom domains or provisioning TLS certificates.

### Consequences
- **Positive:** Supports frictionless onboarding for free/entry users and custom branding for advanced/paid users within one unified publishing model; prevents domain hijacking and subdomain takeover.
- **Negative / Trade-offs:** Phase 3 (Architecture) and Phase 12 (Deployment) must explicitly design edge/reverse-proxy host-header routing, wildcard TLS for subdomains, automated custom-domain certificate lifecycle, and cache invalidation.

### Alternatives Considered
- **Path-Only Publishing:** Rejected because professional consultants, freelancers, and premium tiers require subdomain and custom-domain branding.
- **Live Mutation Without Published Snapshots:** Rejected because in-progress edits could break or leak unreviewed changes on public URLs.

---

## ADR-007: Frontend and Backend Application Stack (Next.js App Router and Python FastAPI Modular Monolith)

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)
- **Resolves:** `OQ-TECH-01` (reinforcing `ADR-001` and `ADR-003`)

### Context
Portfolio Builder requires both a rich interactive Workspace Studio (profile authoring, side-by-side AI suggestion diff review, template customization, resume studio) and fast, SEO-optimized SSR/ISR rendering for public portfolios (`NFR-PERF-01`, `NFR-SEO-01`), backed by strict server-side `Workspace` RBAC/tenant isolation (`ADR-003`), grounded AI pipelines (`ADR-005`), deterministic PDF resume exports, and dual-gateway billing webhooks across 16 bounded domain modules (`ADR-001`). Splitting business rules or direct database queries across frontend server actions and a separate backend runtime would fracture authorization guarantees and duplicate domain logic.

### Decision
1. **Frontend (`Next.js` with TypeScript, App Router):** Serve both the authenticated Workspace Studio web application and SSR/ISR SEO-optimized public portfolio pages from a unified `Next.js` web tier.
2. **Strict OpenAPI Contract Boundary (Zero Direct DB Access in Next.js):** `Next.js` has **zero direct access** to `PostgreSQL`, `Redis`, external AI SDKs, or payment gateway secrets. All data reads, mutations, authentication checks, and public snapshot resolutions communicate exclusively with the `FastAPI` backend over generated, strongly typed **OpenAPI 3.1** contracts.
3. **Backend (`Python 3.12+` with `FastAPI` and `Pydantic v2`):** Implement the authoritative modular monolith (`ADR-001`) in `Python FastAPI`, owning all 16 domain modules (`Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, `Audit`), server-side `Workspace` authorization, AI gateway orchestration, billing webhooks, and background worker code inside one unified Python codebase.

### Consequences
- **Positive:** Single authoritative security and business-logic boundary in Python; first-class ecosystem alignment for LLM orchestration, anti-fabrication validation, and document generation; fast SSR/ISR SEO rendering in Next.js; compile-time contract safety via OpenAPI code generation.
- **Negative / Trade-offs:** Requires disciplined OpenAPI client generation in CI (Phase 8+) and running two stateless runtime containers (`nextjs-web` and `fastapi-api` + `arq-worker`).

### Alternatives Considered
- **Full-Stack Next.js Only (Server Actions + Node ORM):** Rejected because scattering domain logic across RSC/Server Actions weakens modular monolith boundary enforcement and lacks Python's maturity for AI validation and document processing.
- **SPA-Only React Without SSR/ISR:** Rejected because public portfolios require fast TTFB, semantic HTML, OpenGraph cards, and search-engine crawlability (`NFR-SEO-01`).
- **Microservices Across Multiple Backend Languages:** Rejected per `ADR-001` due to unnecessary operational and distributed-transaction overhead.

---

## ADR-008: Persistence, Async ORM, Caching, and Background Worker Stack (PostgreSQL, SQLAlchemy 2.0, Alembic, Redis, ARQ)

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)
- **Resolves:** `OQ-TECH-02`, `OQ-TECH-03`

### Context
With `Python FastAPI` confirmed as the authoritative modular monolith backend (`ADR-007`), the platform needs a transactional relational database supporting strong foreign-key integrity and versioned JSON snapshots, a Python-native async data-access and migration stack (since Node-only tools such as Drizzle and BullMQ do not run in Python), and a Redis-backed caching, rate-limiting, and async job execution engine capable of reusing FastAPI's async repositories and domain services cleanly.

### Decision
1. **Primary Relational Database:** `PostgreSQL 16+` (`Amazon RDS` in cloud environments) owning canonical `ProfessionalProfile` entities, `Workspace` / `Organization` tenancy records, `Portfolio` / `Resume` configurations, immutable `PublishedVersion` and `ResumeVersion` `JSONB` snapshots, `AISuggestion` / `AIUsage` ledgers, `Billing` records, and append-only `AuditLogs`.
2. **Python Data Access & Schema Migrations:** `SQLAlchemy 2.0` (async engine with `asyncpg`, explicit typed `2.0` query syntax, `SqlAlchemyUnitOfWork`, and mandatory `WorkspaceScopedRepository` guardrails) paired with **`Alembic`** for version-controlled, zero-downtime expand/contract schema migrations.
3. **Cache, Rate Limiting & Queue Broker:** `Redis 7+` (`Amazon ElastiCache` in cloud environments) backing session revocation caches, sliding-window rate limits, hot public snapshot read-through caching, distributed locks, and async job queues.
4. **Python Async Background Worker (`ARQ` Selected Over `Celery`):** Standardize on **`ARQ`** (`asyncio` + Redis) executed from the same Python modular monolith image behind an internal `JobQueuePort` abstraction for PDF resume exports, media magic-byte/MIME validation, custom-domain DNS polling, TLS status checks, cache invalidations, and idempotent billing webhook processing.

### Consequences
- **Positive:** Schema definitions, migrations, domain invariants, HTTP APIs, and async workers live 100% inside one Python runtime; `ARQ` runs natively on `asyncio` alongside `SQLAlchemy 2.0` `AsyncSession` without sync/async event-loop bridging hacks, supports deterministic `_job_id` deduplication and `cron` jobs out of the box, and keeps memory footprint low on `ECS Fargate`.
- **Negative / Trade-offs:** `ARQ` intentionally focuses on lightweight Redis queues rather than complex multi-broker DAG canvas workflows; encapsulating enqueue calls behind `JobQueuePort` preserves a clean future seam if workload scale ever warrants AWS SQS or dedicated workflow engines.

### Alternatives Considered
- **Node Drizzle + BullMQ Alongside FastAPI:** Rejected because splitting ORM schema ownership or background workers across Node and Python breaks single-runtime modular monolith cohesion (`ADR-001`, `ADR-007`).
- **Celery:** Rejected for initial architecture due to prefork/sync impedance mismatch with `asyncio` `SQLAlchemy 2.0` services, heavier broker/serializer complexity, and higher per-container memory overhead.
- **Database-Only Polling Queue (`SKIP LOCKED` Without Redis):** Rejected as sole mechanism because `Redis` is already required for low-latency public snapshot caching, session revocation, and edge/API rate limiting.

---

## ADR-009: AWS Native Cloud Topology and Scalable 3-Mode Custom-Domain TLS Architecture

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)
- **Resolves:** `OQ-TECH-04` (implementing `ADR-006` infrastructure foundation; informs `OQ-PUB-04`)

### Context
Portfolio Builder requires secure, low-ops cloud hosting for its `Next.js` web tier, `FastAPI` API tier, `ARQ` worker tier, `PostgreSQL`, `Redis`, and workspace/public media storage, while supporting all three confirmed portfolio URL modes (`platform.com/username`, `username.platform.com`, and `www.username.com`, `ADR-006`). On AWS, naive custom-domain designs hit hard limits quickly: a single `ALB` listener supports at most 25 TLS certificates, a standard single-tenant `CloudFront` distribution attaches only 1 `ACM` certificate, multi-tenant SAN packing creates cross-tenant renewal blast radius, and `AWS ACM` enforces a default regional quota of 2,500 certificates in `us-east-1`.

### Decision
1. **Managed AWS Compute, Data & Storage:**
   - **Compute:** `Amazon ECS on AWS Fargate` running stateless `nextjs-web`, `fastapi-api`, and `arq-worker` services in private Multi-AZ VPC subnets (with AWS Security Groups physically blocking `nextjs-web` from `RDS` and `ElastiCache`).
   - **Persistence & Cache:** `Amazon RDS for PostgreSQL` (Multi-AZ in production, KMS encrypted, PITR backups) and `Amazon ElastiCache for Redis` (TLS + AUTH enabled).
   - **Object Storage:** `Amazon S3` (`BlockPublicAccess` on all buckets), using short-lived server-minted presigned URLs for private workspace uploads/resume exports and `CloudFront Origin Access Control (OAC)` for immutable published portfolio media.
   - **Secrets & Observability:** `AWS Secrets Manager` + `AWS KMS` for runtime secrets and encryption keys; `OpenTelemetry` + redacted structured JSON logs + `Amazon CloudWatch` for telemetry.
2. **Edge Routing & Two-Tier Custom-Domain TLS Strategy (`DOC-P3-04`):**
   - **Mode A (`platform.com/username`) & Mode B (`username.platform.com`):** Terminated at primary `Amazon CloudFront` + `ALB` using **one wildcard `AWS ACM` certificate** (`{platform-domain}` + `*.{platform-domain}`), consuming zero per-user certificate quota.
   - **Mode C Tier 1 (Default Managed AWS Custom Domains):** Terminated via **`Amazon CloudFront` Multi-Tenant SaaS Distribution** with **1 isolated `AWS ACM` certificate (`us-east-1`) per verified custom domain**, protected by five quota controls: entitlement gating (`FR-BILL-01`), mandatory pre-ACM cryptographic DNS `TXT` + `CNAME` verification (`ADR-006`), rate-smoothed `ARQ` provisioning, automated `acm:DeleteCertificate` garbage collection on domain removal/lapse, and CloudWatch quota utilization alarms (`60%` warning -> AWS Service Quota increase to `10,000+`; `80%` critical -> enable Tier 2).
   - **Mode C Tier 2 (High-Scale `>ACM Quota` Overflow Seam):** `AWS NLB` (`TCP/443`) -> stateless `ECS Fargate` On-Demand ACME TLS Gateway (`Caddy`/`Envoy`) backed by KMS-encrypted `S3` certificate storage + `Redis` locks and gated by FastAPI's internal `/internal/v1/domains/tls-allow` verification check, forwarding decrypted traffic to the identical `ALB -> Next.js` rendering pipeline.

### Consequences
- **Positive:** Zero EC2 patching overhead via Fargate/RDS/ElastiCache; zero cross-tenant SAN certificate blast radius; clean handling of AWS `ALB` (25-cert) and `ACM` (2,500 default cert) limits from day one through high scale.
- **Negative / Trade-offs:** Requires `ARQ` lifecycle automation for DNS challenge verification, ACM certificate cleanup, and CloudFront cache invalidation (`DOC-P3-04`).

### Alternatives Considered
- **Single ALB SNI Termination for Custom Domains:** Rejected due to the 25-certificate-per-ALB limit.
- **Packing Customer Domains into Shared Multi-SAN ACM Certificates:** Rejected due to cross-tenant renewal failure blast radius and Certificate Transparency privacy leakage.
- **Self-Managed Kubernetes (`EKS`) at Launch:** Rejected due to high control-plane cost and operational overhead compared to `ECS Fargate` for a 3-service modular monolith.

---

## ADR-010: Provider-Agnostic AI Gateway with OpenAI Primary and Anthropic Fallback Adapters

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)
- **Resolves:** `OQ-AI-01` (implementing `ADR-005`)

### Context
Day-one AI career assistance (headline, summary, experience bullets, project polish, and conditional role tailoring) requires reliable structured JSON generation, low latency (`NFR-PERF-03`), resilience against single-vendor outages or rate limits (`NFR-REL-01`), strict data minimization (`NFR-PRIV-01`), deterministic anti-fabrication enforcement (`INV-07`), and mandatory human review (`Suggest -> Review -> Reject / Edit / Approve`, `INV-06`).

### Decision
1. Encapsulate all external LLM interactions inside `src/backend/app/modules/ai/` behind a provider-agnostic **`AIGatewayPort`** interface.
2. Implement **`OpenAI` (`OpenAIAdapter`)** as the primary structured-output adapter and **`Anthropic` (`AnthropicAdapter`)** as the automatic circuit-breaker fallback adapter triggered on primary `429`, `5xx`, timeout, or open-circuit states tracked in `Redis`.
3. Enforce a mandatory internal pipeline around both adapters (`DOC-P3-05`): workspace authorization -> Redis rate/entitlement check -> input data minimization -> versioned closed-world prompt assembly -> bounded provider call -> deterministic post-generation **anti-fabrication validator** (blocking invented metrics, numbers, employers, titles, dates, degrees, or certifications) -> persistence strictly as `AISuggestion(status=PENDING_REVIEW)` + `AIUsage` token/cost ledger.

### Consequences
- **Positive:** High AI feature availability via automatic multi-vendor failover; zero vendor SDK leakage into `Profile`, `Portfolio`, `Resume`, or `Next.js`; deterministic protection against hallucinated credentials and silent overwrites.
- **Negative / Trade-offs:** Prompt schemas and structured output tests must be verified against both `OpenAI` and `Anthropic` adapters in CI contract tests.

### Alternatives Considered
- **Single AI Vendor Without Fallback:** Rejected because upstream LLM `429`/`5xx` incidents would degrade core authoring workflows.
- **Direct Client/Next.js Calls to LLM APIs:** Rejected due to secret exposure, bypass of server-side quota/data-minimization controls, and inability to enforce atomic `AISuggestion` approval state transitions.

---

## ADR-011: Provider-Agnostic Dual Billing Gateway (Razorpay for India and Stripe for Global)

- **Status:** `Confirmed`
- **Date:** 2026-12-19
- **Deciders:** Ashish Nigam (Engineering Lead)
- **Resolves:** `OQ-BILL-03` (preserving `OQ-BILL-01` and `OQ-BILL-02` as `Open` commercial policy decisions)

### Context
Portfolio Builder serves both a strong domestic Indian user/institutional base (requiring frictionless INR checkout via UPI, UPI Autopay, RuPay/cards, NetBanking, and GST-compliant invoicing) and global B2C/B2B customers (requiring multi-currency cards, international SaaS subscription management, and B2B invoicing). Neither gateway alone optimally covers both Indian UPI recurring mandates and global multi-currency SaaS operations. At the same time, commercial plan tiers and feature quotas (`OQ-BILL-01`, `OQ-BILL-02`) remain `Open` for separate business sign-off.

### Decision
1. Implement a provider-agnostic **`PaymentGatewayPort`** inside `src/backend/app/modules/billing/` backed by two concrete adapters:
   - **`RazorpayAdapter` (India / `INR`):** Handles Indian UPI, UPI Autopay/e-Mandates, domestic cards/NetBanking, and GST invoice metadata.
   - **`StripeAdapter` (Global / Multi-Currency):** Handles international SaaS subscriptions, Stripe Checkout/Customer Portal, and global B2B invoicing.
2. Process all incoming webhooks (`/api/v1/webhooks/billing/razorpay` and `/api/v1/webhooks/billing/stripe`) via raw-body HMAC-SHA256 signature verification, unique `(provider, provider_event_id)` database idempotency deduplication, and `ARQ` async state reconciliation into internal `Subscription` and `EntitlementSnapshot` models (`DOC-P3-05`).
3. **Strict Commercial Decoupling:** All product modules (`Portfolio`, `Publishing`, `Resume`, `AI`, `Media`, `Organization`) query **`EntitlementServicePort`** rather than payment gateway states or hardcoded tier names. No commercial paywalls or unapproved plan limits may be hardcoded while `OQ-BILL-01` and `OQ-BILL-02` remain `Open`.

### Consequences
- **Positive:** First-class payment conversion and compliance across both India and international markets; zero vendor lock-in inside product domain modules; safe idempotent webhook handling.
- **Negative / Trade-offs:** Requires normalized internal subscription/entitlement state mapping and webhook signature/replay test suites for two payment providers.

### Alternatives Considered
- **Stripe-Only:** Rejected due to friction around Indian domestic recurring UPI / local payment preferences compared to Razorpay.
- **Razorpay-Only:** Rejected due to Stripe's stronger global multi-currency SaaS subscription, tax, and international B2B invoicing ecosystem.

