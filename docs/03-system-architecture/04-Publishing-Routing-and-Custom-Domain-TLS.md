# Phase 3: 3-Mode Publishing Routing, Edge Caching, and AWS Custom-Domain TLS Architecture

**Document ID:** `DOC-P3-04`  
**Phase:** Phase 3 - System Architecture Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-006` & `ADR-009`; Submitted for Phase 3 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-006`](../00-project-management/01-Architecture-Decision-Log.md#adr-006-multi-mode-portfolio-publishing-path-url-subdomain-custom-domain), [`ADR-009`](../00-project-management/01-Architecture-Decision-Log.md#adr-009-aws-native-cloud-topology-and-scalable-3-mode-custom-domain-tls-architecture), [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md)

---

## 1. Multi-Mode Publishing Mandate (`Confirmed` via `ADR-006` & `ADR-009`)

Portfolio Builder resolves live, immutable `PublishedVersion` portfolio snapshots across three first-class URL modes from a single unified rendering pipeline:

1. **Mode A - Path-Based URL (`Confirmed`):** `https://{platform-domain}/{slug}` (for example `https://portfoliobuilder.com/aarav`)
2. **Mode B - Platform Subdomain (`Confirmed`):** `https://{slug}.{platform-domain}` (for example `https://kabir.portfoliobuilder.com`)
3. **Mode C - Verified Custom Domain (`Confirmed`):** `https://www.{custom-domain}` (for example `https://www.vikramstudio.com`, plus optional apex `{custom-domain}` redirect/ALIAS handling coordinated under `OQ-PUB-04`)

Live serving strictly obeys `INV-05`: **draft edits to `ProfessionalProfile` or `Portfolio` never appear publicly until an explicit `Publish` or `Republish` creates a new immutable `PublishedVersion` snapshot**.

---

## 2. Unified Host & Path Request Resolution Pipeline

### 2.1 Edge-to-Renderer Normalization Flow

Rather than deploying separate apps per URL mode, `CloudFront` + `Next.js` routing middleware (`src/frontend/src/proxy.ts`) normalizes incoming `Host` and path coordinates into a single internal SSR/ISR dynamic route (`/_sites/[siteKey]`) while keeping the visitor's browser address bar unchanged:

```mermaid
flowchart TB
    Req["Incoming HTTPS Request<br/>Host + Path"] --> CF["Amazon CloudFront + WAFv2<br/>(TLS Terminated at Edge)"]
    CF --> NextMW["Next.js Routing Middleware (proxy.ts)<br/>Inspects Host / X-Forwarded-Host & Path"]

    NextMW --> IsStudio{"Host == app.{platform}<br/>OR Reserved System Path<br/>(/api, /workspaces, /login, ...)?"}
    IsStudio -->|"Yes"| StudioApp["Route to Studio / Auth / Admin / API<br/>(Never Resolved as Public Portfolio)"]

    IsStudio -->|"No"| ModeCheck{"Classify Public Host"}
    ModeCheck -->|"Host == {platform-domain}<br/>Path == /{slug}"| ModeA["Mode A: Rewrite internally to<br/>/_sites/slug:{slug}"]
    ModeCheck -->|"Host == {slug}.{platform-domain}<br/>(Not Reserved Subdomain)"| ModeB["Mode B: Rewrite internally to<br/>/_sites/slug:{slug}"]
    ModeCheck -->|"External Host == www.{custom}<br/>(Mode C)"| ModeC["Mode C: Rewrite internally to<br/>/_sites/domain:{normalized_host}"]

    ModeA & ModeB & ModeC --> Renderer["Next.js SSR/ISR Public Portfolio Page<br/>Calls FastAPI /api/v1/public/portfolios/resolve"]
    Renderer --> Found{"Active PublishedVersion<br/>& Active Domain/Slug?"}
    Found -->|"Yes"| HTML200["200 OK Semantic HTML + JSON-LD + Canonical Tag<br/>Rendered via Pinned Template vX.Y.Z"]
    Found -->|"No (Draft / Unverified / Suspended)"| Safe404["404 Safe Not Found<br/>(Zero Draft or Tenant Metadata Leaked)"]
```

### 2.2 Reserved Namespaces & Collision Defense (`Confirmed` Security Rule)

Both `FastAPI` (`modules/publishing/` validation at handle claim time) and `Next.js` (`proxy.ts` at request time) enforce an identical canonical reservation list (`DOC-P2-04` Sec. 3.3):
- **Reserved System Subdomains (`Mode B`):** `www`, `api`, `app`, `admin`, `auth`, `static`, `assets`, `media`, `cdn`, `mail`, `smtp`, `imap`, `docs`, `status`, `billing`, `support`, `staging`, `dev`, `preview`, `domains`, `domains-scale`.
- **Reserved System Paths (`Mode A`):** `api`, `app`, `admin`, `auth`, `login`, `signup`, `register`, `logout`, `dashboard`, `workspace`, `workspaces`, `profile`, `portfolios`, `resumes`, `templates`, `static`, `assets`, `media`, `cdn`, `docs`, `blog`, `pricing`, `support`, `status`, `health`, `healthz`, `webhooks`, `terms`, `privacy`, `abuse`, `.well-known`, `robots.txt`, `sitemap.xml`, `favicon.ico`, `_next`, `_sites`.
- **Canonical SEO Link Hygiene (`NFR-SEO-01`):** Every `Portfolio` designates one primary canonical URL (`Mode C` if active custom domain exists, otherwise user-selected `Mode B` or `Mode A`), emitting `<link rel="canonical" href="...">` across all reachable modes to prevent search-engine duplicate-content indexing.

---

## 3. AWS Custom-Domain TLS Termination Architecture & ACM Quota Strategy (`ADR-009`)

### 3.1 Engineering Analysis of AWS TLS & ACM Limits for Multi-Tenant SaaS

A naive AWS setup fails quickly when onboarding hundreds or thousands of customer custom domains (`www.username.com`):

| Naive Pattern | Hard / Soft AWS Limit | Failure Mode in SaaS Portfolio Hosting |
|---|---|---|
| **Single `ALB` SNI Listener** | **25 certificates max per ALB** (plus SNI list limits) | Hard wall after ~24 customer custom domains; managing dozens of ALBs adds prohibitive idle cost and operational complexity. |
| **Single Standard `CloudFront` Distribution** | **1 ACM certificate max** per standard distribution | Cannot attach individual customer ACM certificates to one standard distribution. |
| **Multi-Domain SAN Certificate Packing** | **10 default (max 100) SANs per ACM cert** | Adding/removing one customer requires re-validating and re-issuing a shared cert; one broken customer DNS record blocks renewals for 99 other customers and exposes unrelated tenant domains in public Certificate Transparency / SAN lists. |
| **Per-Tenant `AWS ACM` Certificates** | **2,500 certificates default account quota** in `us-east-1` (soft limit; rate limits also apply) | Works cleanly up to low-thousands of verified paid domains, but unverified spam requests or scale beyond several thousand custom domains can exhaust default ACM regional or issuance-rate quotas unless explicitly governed and paired with a scale-out tier. |

### 3.2 Concrete Two-Tier AWS Custom-Domain TLS Architecture (`Confirmed` Foundation / `Proposed` Tiering)

Portfolio Builder solves Mode A, Mode B, and Mode C cleanly on AWS without SAN-packing blast radius or premature quota exhaustion:

#### Mode A & Mode B TLS (Zero Per-Tenant Certificate Cost)
- A **single AWS ACM certificate** in `us-east-1` (for `CloudFront`) and in the workload region (for `ALB`) covers `{platform-domain}` + `*.{platform-domain}` via Route 53 DNS validation and automatic renewal.
- Supports unlimited `Mode A` (`platform.com/username`) and `Mode B` (`username.platform.com`) users using **1 ACM certificate total**.

#### Mode C Tier 1 (Default Production Architecture: `CloudFront` Multi-Tenant SaaS Distribution + Isolated Per-Tenant `ACM`)
1. **Isolated 1-Cert-Per-Tenant Binding:** Custom domains onboard onto an **Amazon CloudFront Multi-Tenant Distribution** (Distribution Tenants / Connection Groups), binding each verified customer domain (`www.username.com`) to its **own dedicated ACM certificate in `us-east-1`**. Tenant A's DNS changes never affect Tenant B's certificate renewal.
2. **Five Mandatory ACM Quota Protection Controls:**
   - **Control 1 - Entitlement Gate (`FR-BILL-01`):** Only workspaces holding custom-domain entitlement (or verified accounts per approved `OQ-BILL-01` policy) may register a custom domain, blocking anonymous bot exhaustion of ACM quotas.
   - **Control 2 - Pre-ACM Ownership Gate (`ADR-006`):** `Publishing` **never** calls `acm:RequestCertificate` when a user first types a domain. The `ARQ` worker first verifies our own cryptographic `TXT` ownership record (`_pb-verify.{domain}`) and expected `CNAME` target (`domains.{platform-domain}`). Only after DNS ownership is proven does `Publishing` request the ACM certificate.
   - **Control 3 - Automated ACM Cleanup Garbage Collector:** Removing a custom domain, unpublishing/deleting a workspace, failing renewal beyond grace period, or suspending for abuse triggers immediate CloudFront tenant detachment + `acm:DeleteCertificate`, reclaiming ACM quota slots automatically.
   - **Control 4 - Quota Telemetry & Proactive Scaling:** An `ARQ` hourly metric job publishes `CustomDomainActiveCount` and `ACMQuotaUtilizationPct` (`Issued / ServiceQuota`) to CloudWatch. Alarms fire at **`60%` (Warning: request AWS Service Quota increase to `10,000+` in `us-east-1`)** and **`80%` (Critical: enable Tier 2 routing for new custom domains)**.
   - **Control 5 - Issuance Rate-Limit Smoothing:** ACM API calls (`RequestCertificate`, `DescribeCertificate`) execute exclusively through a rate-limited `ARQ` queue rather than synchronous user HTTP threads.

#### Mode C Tier 2 (High-Scale SaaS Overflow Seam `>ACM Quota`: `NLB` + Stateless On-Demand ACME TLS Fleet)
When active custom domains grow beyond practical ACM account/rate ceilings (tens of thousands of custom domains) or for rapid HTTP-01 single-CNAME onboarding:
1. Customer `CNAME` points `www.username.com -> domains-scale.{platform-domain}` backed by an **AWS Network Load Balancer (`NLB`, TCP/443 TLS pass-through)**.
2. `NLB` forwards TLS handshakes to a stateless **`ECS Fargate` TLS Termination Fleet** (`Caddy` or `Envoy` ACME gateway) storing encrypted Let's Encrypt / ZeroSSL certificates in **KMS-encrypted `S3`** with **`ElastiCache Redis` distributed locks** (preventing duplicate ACME issuance across tasks).
3. **Strict Anti-Abuse `ask` Gate:** Before issuing any ACME certificate on TLS `ClientHello`, the TLS gateway queries FastAPI's private internal VPC endpoint `GET /internal/v1/domains/tls-allow?domain={sni}`. FastAPI returns `200 OK` **only** if `DomainMapping` exists with verified ownership; unknown or unverified SNI hosts are rejected immediately at the TLS handshake.
4. Decrypted HTTP requests are forwarded with a rotated mutual secret header (`X-Origin-Verify`) and `X-Forwarded-Host` to the internal `ALB` -> `Next.js` public portfolio renderer, reusing **100% of the same application code**.

```mermaid
flowchart LR
    subgraph ModeAB["Mode A & Mode B (Unlimited Users, 1 Wildcard ACM Cert)"]
        V1["platform.com/slug<br/>slug.platform.com"] --> CF_STD["Primary CloudFront Distribution<br/>(Wildcard ACM *.platform.com)"]
    end

    subgraph ModeCTier1["Mode C Tier 1 (Default AWS Managed Custom Domains)"]
        V2["www.customer.com<br/>CNAME -> domains.platform.com"] --> CF_MT["CloudFront Multi-Tenant Distribution<br/>(1 Isolated ACM Cert per Verified Domain<br/>+ Quota Alarms & Auto-GC)"]
    end

    subgraph ModeCTier2["Mode C Tier 2 (High-Scale >ACM Quota Overflow Seam)"]
        V3["www.scale-customer.com<br/>CNAME -> domains-scale.platform.com"] --> NLB["AWS NLB (TCP/443)"]
        NLB --> ACME["ECS Fargate On-Demand ACME TLS Fleet<br/>(S3 KMS Cert Vault + Redis Lock)"]
    end

    CF_STD -->|"X-Origin-Verify"| ALB["Internal / Origin ALB"]
    CF_MT -->|"X-Origin-Verify + Host"| ALB
    ACME -->|"X-Origin-Verify + X-Forwarded-Host"| ALB
    ALB --> NEXT["Next.js SSR/ISR Public Renderer"]
    ACME -.->|"TLS Allow Check (Verified Only)"| API["FastAPI Internal /tls-allow"]
```

---

## 4. Custom Domain Cryptographic DNS Verification Lifecycle (`FR-PUB-04`, `NFR-SEC-03`)

To prevent domain hijacking, cross-tenant claiming, and dangling-CNAME subdomain takeovers (`ADR-006`):

1. **Workspace-Unique Challenge Token:** When `WS_OWNER` registers `www.vikramstudio.com`, `Publishing` checks global uniqueness (blocking any domain already `ACTIVE` in another workspace) and generates a 256-bit random challenge token:
   - Ownership `TXT` host: `_portfoliobuilder-verify.www.vikramstudio.com` -> `pb-verify=<workspace_scoped_random_token>`
   - Routing `CNAME` host: `www.vikramstudio.com` -> `domains.{platform-domain}` (plus ACM validation CNAME in Tier 1, or single CNAME in HTTP-01/Tier 2; apex domain redirect options coordinated with `OQ-PUB-04`).
2. **State Machine & Background Verification (`ARQ`):**

```mermaid
stateDiagram-v2
    [*] --> PENDING_DNS: WS_OWNER registers custom domain
    PENDING_DNS --> VERIFYING: User clicks Verify / ARQ scheduled poll
    VERIFYING --> PENDING_DNS: TXT or CNAME missing (backoff 1m->5m->15m->1h)
    VERIFYING --> EXPIRED: Unverified after 72h window
    VERIFYING --> PROVISIONING_TLS: Cryptographic TXT + CNAME verified
    PROVISIONING_TLS --> ACTIVE: ACM / TLS cert ISSUED & attached
    PROVISIONING_TLS --> FAILED_TLS: CAA block or validation error
    ACTIVE --> DEGRADED: Periodic health check detects CNAME/TLS drift
    DEGRADED --> ACTIVE: DNS restored within grace window
    DEGRADED --> REVOKED: Drift persists past grace window
    ACTIVE --> REVOKED: User removes domain / Workspace deleted / Abuse takedown
    PENDING_DNS --> REVOKED: User cancels domain
    REVOKED --> [*]
```

3. **Subdomain Takeover Prevention:**
   - While in `PENDING_DNS`, `VERIFYING`, `FAILED_TLS`, or `REVOKED`, `Publishing` **never** resolves content for that `Host` header.
   - If Tenant A deletes `www.example.com` while leaving their registrar's `CNAME` pointing to `domains.{platform-domain}`, Tenant B **cannot** claim `www.example.com` unless Tenant B proves control of `example.com`'s DNS zone by publishing Tenant B's fresh `_portfoliobuilder-verify` `TXT` token.

---

## 5. Immutable Snapshot Serving, Media Isolation, and Cache Invalidation

### 5.1 Snapshot Composition (`PublishedVersion`)
When `Publish` or `Republish` executes inside `PublishingFacade`:
1. Verifies `WS_OWNER` permission (`ADR-003`) and confirms zero `PENDING_REVIEW` AI text is injected (`INV-06`).
2. Freezes a self-contained, schema-versioned `PublishedVersion` JSON snapshot containing:
   - Selected canonical `ProfessionalProfile` items merged with approved presentation overrides (`DOC-P2-04` Sec. 1.2).
   - Pinned `template_id`, `template_version`, validated theme tokens, and SEO/`noindex` directives (`FR-PORT-04`).
   - Explicit allowlist manifest of public `MediaAsset` URLs (`FR-MED-02`).
3. Copies/promotes only those allowlisted `MediaAsset` objects to the immutable public media prefix (`s3://pub-media/snapshots/{workspace_id}/{media_hash}`) served via CloudFront Origin Access Control (`OAC`), ensuring draft uploads, unreferenced photos, and uploaded resume import PDFs remain **100% private** (`FR-MED-02`).

### 5.2 Three-Tier Caching & Deterministic `< 60s` Invalidation (`NFR-PERF-01`, `NFR-PRIV-03`)

| Cache Tier | Key / Scope | Default Policy | Explicit Invalidation Trigger (`Publish`, `Republish`, `Rollback`, `Unpublish`, `Delete`, `Takedown`) |
|---|---|---|---|
| **Tier 1: `Redis` Snapshot Cache** | `pub:slug:{slug}` and `pub:domain:{host}` | `TTL = 15 min` (read-through from PostgreSQL) | Immediate synchronous `DEL` inside post-commit hook (`< 10 ms`). |
| **Tier 2: `Next.js` Data / ISR Cache** | Cache tag `site:{portfolio_id}` | Revalidate on tag + bounded `revalidate = 300s` | Authenticated internal webhook from FastAPI (`POST /internal/revalidate`) calling `revalidateTag("site:{portfolio_id}")` (`< 1 s`). |
| **Tier 3: `Amazon CloudFront` Edge** | Normalized `Host` + `URI` (`s-maxage=60, stale-while-revalidate=300` for HTML; immutable `max-age=31536000` for content-hashed media) | Short shared-cache HTML TTL + instant purge on state transitions | `ARQ` job `invalidate_edge_caches` triggers targeted CloudFront invalidation on `Unpublish`, `Delete`, and `Emergency Abuse Takedown` so takedowns propagate globally well within the `< 5 min` `NFR-PRIV-03` SLA. |
