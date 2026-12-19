# Phase 5: Public 3-Mode Portfolio Resolver, Custom Domains, and Privacy-Safe Analytics APIs

**Document ID:** `DOC-P5-04`  
**Phase:** Phase 5 - API & Integration Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-006`, `ADR-007`, `ADR-008`, `ADR-009`; Submitted for Phase 5 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`01-API-Architecture-and-OpenAPI-Standards.md`](01-API-Architecture-and-OpenAPI-Standards.md), [`04-Publishing-Routing-and-Custom-Domain-TLS.md`](../03-system-architecture/04-Publishing-Routing-and-Custom-Domain-TLS.md), [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](../04-database-design/02-PostgreSQL-Schema-and-Table-Dictionary.md), [`05-Indexing-Query-Plans-and-Redis-Keyspace.md`](../04-database-design/05-Indexing-Query-Plans-and-Redis-Keyspace.md)

---

## 1. Public 3-Mode SSR/ISR Portfolio Resolution Contracts (`ADR-006`, `ADR-009`)

### 1.1 Architectural Guarantees (`INV-05`, `NFR-PERF-01`, `NFR-REL-01`)

`Next.js` (`src/frontend/src/proxy.ts` + `/_sites/[siteKey]`) resolves all three confirmed public URL modes through a single read-only FastAPI endpoint (`GET /api/v1/public/portfolios/resolve`):
1. **Mode A (Path URL):** `https://{platform-domain}/{slug}` -> `?mode=PATH&slug={slug}`
2. **Mode B (Platform Subdomain):** `https://{slug}.{platform-domain}` -> `?mode=SUBDOMAIN&slug={slug}`
3. **Mode C (Verified Custom Domain):** `https://www.{custom-domain}` (or apex) -> `?mode=CUSTOM_DOMAIN&hostname={hostname}`

**Strict Security & Isolation Rules:**
- **Zero Cookie Consumption:** The route ignores incoming browser cookies and emits `Vary: Accept-Encoding` (never `Vary: Cookie`), ensuring `CloudFront` and `Next.js` ISR cache entries cannot leak authenticated state across visitors.
- **PostgreSQL `PUBLIC_RESOLVER` RLS Lock (`DOC-P4-03` Sec. 4.3):** On a Redis `pub:slug:*` / `pub:host:*` cache miss, FastAPI opens a `SET TRANSACTION READ ONLY` + `SET LOCAL app.rls_mode = 'PUBLIC_RESOLVER'` unit of work. Drafts, unverified domains (`PENDING_DNS`, `VERIFYING`, `FAILED_TLS`, `REVOKED`), rolled-back versions, and `SUSPENDED_MODERATION` portfolios return `0` rows -> uniform `404 RESOURCE_NOT_FOUND`.

### 1.2 Endpoint Summary Table (Public Resolution, Shared Links & Internal Revalidation)

| Method & Path | `operationId` | Caller & Auth | Success | Tables / Cache Accessed |
|---|---|---|---|---|
| `GET /api/v1/public/portfolios/resolve` | `publishing_resolve_public_portfolio` | `Next.js` SSR / Public (`rl:public:resolve`) | `200 OK` / `304 Not Modified` | Redis `pub:slug:*` / `pub:host:*` -> PG `slug_reservations`, `custom_domains`, `portfolios`, `published_versions` |
| `GET /api/v1/workspaces/{workspace_id}/shared-links` | `publishing_list_shared_links` | `workspace:read` (`OQ-PUB-05`) | `200 OK` | `shared_access_links` |
| `POST /api/v1/workspaces/{workspace_id}/shared-links` | `publishing_create_shared_link` | `portfolio:publish` / `resume:write` (`OQ-PUB-05`) + `Idempotency-Key` | `201 Created` | `shared_access_links`, `audit_logs` |
| `DELETE /api/v1/workspaces/{workspace_id}/shared-links/{link_id}` | `publishing_revoke_shared_link` | `portfolio:publish` / `resume:write` | `204 No Content` | `shared_access_links`, `audit_logs` |
| `POST /api/v1/public/shared/{raw_token}/unlock` | `publishing_unlock_shared_link` | Public + Passphrase (`rl:auth:login`) | `200 OK` (`Set-Cookie: __Host-pb_shared_access`) | `shared_access_links` (`Argon2id` verify) |
| `GET /api/v1/public/shared/{raw_token}` | `publishing_get_shared_presentation` | Public Token (+ `__Host-pb_shared_access` if passphrase-gated) | `200 OK` (`Cache-Control: private, no-store`) | `shared_access_links`, `published_versions` / `resume_versions` (`FR-PUB-05`) |
| `POST /api/internal/revalidate` *(Hosted on `nextjs-web`)* | `internal_nextjs_revalidate_tags` | `FastAPI` / `ARQ` (`X-Internal-Service-Key` HMAC) | `200 OK` | Purges `Next.js` ISR Data Cache tags (`site:{portfolio_id}`) |

### 1.3 Detailed Resolver Request, Response & Redirect Contracts

#### Request Parameters (`GET /api/v1/public/portfolios/resolve`)
- `mode`: `"PATH" | "SUBDOMAIN" | "CUSTOM_DOMAIN"` (required)
- `slug`: `string` (`^[a-z0-9]([a-z0-9-]{1,38}[a-z0-9])?$`, required when `mode` is `PATH` or `SUBDOMAIN`)
- `hostname`: `string` (lowercase RFC 1123 hostname `<= 253` chars, required when `mode` is `CUSTOM_DOMAIN`)
- Optional Header: `If-None-Match: "sha256:e3b0c442..."` (returns `304 Not Modified` in `< 1 ms` when snapshot checksum matches)

#### Case A: Active Published Portfolio Resolved (`200 OK`)

**Response Headers:** `ETag: "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"` | `Cache-Control: public, max-age=0, s-maxage=60, stale-while-revalidate=300` | `X-Cache-Tags: site:0193df60-0100-7000-8000-000000000100,slug:kabir`

```json
{
  "resolution_outcome": "RESOLVED",
  "portfolio_id": "0193df60-0100-7000-8000-000000000100",
  "published_version_id": "0193df85-5555-7000-8000-000000000555",
  "renderer_key": "portfolio/developer-minimal@v1",
  "semver_string": "1.0.0",
  "canonical_url": "https://www.kabir.dev",
  "robots_directive": "index, follow",
  "site_beacon_token": "v1.0193df60-0100.0193df85-5555.CUSTOM_DOMAIN.1797693600.9f2a8b1c",
  "snapshot": {
    "schema_version": 1,
    "portfolio_id": "0193df60-0100-7000-8000-000000000100",
    "version_number": 3,
    "published_at": "2026-12-19T15:05:00Z",
    "template": {
      "template_id": "0193df70-0001-7000-8000-000000000001",
      "template_version_id": "0193df70-0002-7000-8000-000000000002",
      "semver": "1.0.0",
      "renderer_key": "portfolio/developer-minimal@v1",
      "theme_tokens": {
        "schema_version": 1,
        "palette_preset_id": "slate-indigo",
        "accent_hex": "#3B5BDB",
        "heading_font_id": "inter",
        "body_font_id": "inter",
        "density": "COMFORTABLE",
        "color_mode": "SYSTEM"
      }
    },
    "seo": {
      "meta_title": "Kabir Verma - Staff Distributed Systems Engineer",
      "meta_description": "Distributed systems and Python platform architectures.",
      "og_public_cdn_url": "https://media.portfoliobuilder.example/snapshots/0193df50/9f86d081.webp",
      "robots_index": true,
      "canonical_url_mode": "CUSTOM_DOMAIN",
      "include_person_json_ld": true
    },
    "identity": {
      "full_name": "Kabir Verma",
      "headline": "Staff Distributed Systems Engineer",
      "avatar_public_cdn_url": "https://media.portfoliobuilder.example/snapshots/0193df50/a1b2c3d4.webp",
      "location_label": "Bengaluru, IN (Hybrid)",
      "contact": {
        "public_email": null,
        "phone": null,
        "availability_status": "SELECTIVE",
        "cta_label": "View GitHub",
        "cta_url": "https://github.com/kabir-example"
      },
      "social_links": [
        { "platform": "GITHUB", "label": "GitHub", "url": "https://github.com/kabir-example" }
      ]
    },
    "sections": [],
    "public_media_manifest": []
  }
}
```

#### Case B: Slug Rename Cooldown or Apex-to-WWW Redirect (`200 OK`, `resolution_outcome = "REDIRECT"`)
When `slug_reservations.status == 'COOLDOWN_REDIRECT'` (`OQ-PUB-02`) or `custom_domains.domain_role == 'APEX_REDIRECT'` (`OQ-PUB-04`), FastAPI returns:
```json
{
  "resolution_outcome": "REDIRECT",
  "http_redirect_status": 308,
  "redirect_target_url": "https://www.kabir.dev"
}
```
`Next.js` immediately emits `HTTP 308 Permanent Redirect` (`Location: https://www.kabir.dev`).

#### Internal `FastAPI -> Next.js` Tag Revalidation Contract (`POST /api/internal/revalidate`)

**Request (`POST http://nextjs-web.internal:3000/api/internal/revalidate`, `X-Internal-Service-Key: <AWS Secrets Manager rotated secret>`):**

```json
{
  "cache_tags": [
    "site:0193df60-0100-7000-8000-000000000100",
    "slug:kabir",
    "host:www.kabir.dev"
  ],
  "reason": "PORTFOLIO_UNPUBLISHED",
  "triggered_at": "2026-12-19T15:10:00Z"
}
```

---

## 2. `SlugReservation` & `CustomDomain` Lifecycle APIs (`publishing` Module)

### 2.1 Endpoint Summary Table

| Method & Path | `operationId` | Permission / Auth | Rate Bucket | Success | Tables Accessed (`DOC-P4-02` Sec. 6.4-6.5) |
|---|---|---|---|---|---|
| `GET /api/v1/workspaces/{workspace_id}/slugs/check` | `publishing_check_slug_availability` | `workspace:read` | `rl:studio:read` | `200 OK` | `system_reserved_handles`, `slug_reservations` |
| `GET /api/v1/workspaces/{workspace_id}/slugs` | `publishing_list_workspace_slugs` | `workspace:read` | `rl:studio:read` | `200 OK` | `slug_reservations` |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug` | `publishing_claim_or_rename_slug` | `domain:manage` + `Idempotency-Key` | `rl:studio:write` | `200 OK` | `system_reserved_handles`, `slug_reservations`, `audit_logs` |
| `PATCH /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug` | `publishing_update_slug_modes` | `domain:manage` + `If-Match` | `rl:studio:write` | `200 OK` | `slug_reservations`, `audit_logs` + cache purge |
| `DELETE /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug` | `publishing_release_slug` | `domain:manage` | `rl:studio:write` | `204 No Content` | `slug_reservations` (`COOLDOWN_REDIRECT` / `RELEASED`), `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/domains` | `publishing_list_custom_domains` | `workspace:read` | `rl:studio:read` | `200 OK` | `custom_domains` |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/domains` | `publishing_register_custom_domain` | `domain:manage` + `Idempotency-Key` | `rl:studio:write` | `201 Created` | `custom_domains`, `audit_logs` (`EntitlementServicePort` gated) |
| `GET /api/v1/workspaces/{workspace_id}/domains/{domain_id}` | `publishing_get_custom_domain` | `workspace:read` | `rl:studio:read` | `200 OK` | `custom_domains`, `domain_verification_attempts` (latest) |
| `GET /api/v1/workspaces/{workspace_id}/domains/{domain_id}/verification-attempts` | `publishing_list_domain_attempts` | `workspace:read` | `rl:studio:read` | `200 OK` (`CursorPage`) | `domain_verification_attempts` |
| `POST /api/v1/workspaces/{workspace_id}/domains/{domain_id}/verify` | `publishing_trigger_domain_verify` | `domain:manage` | `rl:domain:verify` (`5 / 5m`) | `202 Accepted` | `custom_domains` (`VERIFYING`) + `ARQ` `verify_custom_domain_dns` |
| `DELETE /api/v1/workspaces/{workspace_id}/domains/{domain_id}` | `publishing_remove_custom_domain` | `domain:manage` | `rl:studio:write` | `204 No Content` | `custom_domains` (`REVOKED`), `audit_logs` + `ARQ` ACM cert GC & cache purge |
| `GET /internal/v1/domains/tls-allow` | `internal_check_tier2_tls_allow` | `InternalClusterSecret` (Private VPC SG Only) | Internal `10k/m` | `200 OK` / `403 Forbidden` | `custom_domains` (`uq_custom_domains_active_host` Index-Only Scan) |

### 2.2 Slug Availability Check (`GET /api/v1/workspaces/{workspace_id}/slugs/check?slug=admin`)

**Response (`200 OK`, never leaks which tenant owns an unavailable slug):**

```json
{
  "requested_slug": "admin",
  "normalized_slug": "admin",
  "is_available": false,
  "reason_code": "RESERVED_SYSTEM_HANDLE",
  "suggested_alternatives": ["admin-profile", "admin-studio-portfolio"]
}
```
*(Valid `reason_code` values: `"AVAILABLE" | "INVALID_FORMAT" | "RESERVED_SYSTEM_HANDLE" | "ALREADY_CLAIMED_OR_COOLDOWN"`.)*

### 2.3 Custom Domain Registration, Cryptographic DNS Challenge & ACM Quota Flow (`ADR-006`, `ADR-009`)

```mermaid
sequenceDiagram
    autonumber
    actor Owner as Workspace Owner (WS_OWNER)
    participant API as FastAPI Publishing Module
    participant PG as RDS PostgreSQL
    participant Wrk as Python ARQ Worker
    participant DNS as Public Authoritative DNS
    participant ACM as AWS ACM + CloudFront Multi-Tenant

    Owner->>API: POST /api/v1/workspaces/{wsId}/portfolios/{portId}/domains<br/>{"hostname": "www.vikramstudio.com", "domain_role": "PRIMARY_WWW"}
    API->>PG: Check EntitlementServicePort("CUSTOM_DOMAIN_ENABLED");<br/>Reject reserved suffixes & active hostname claims;<br/>INSERT custom_domains(status='PENDING_DNS', txt_challenge_value='pb-verify=...')
    Note over API,ACM: ZERO ACM API calls made before TXT + CNAME verification (Protects ACM 2,500 Quota!)
    API-->>Owner: 201 Created (DNS TXT & CNAME instructions)

    Owner->>DNS: Configure _portfoliobuilder-verify TXT & www CNAME -> domains.{platform}
    Owner->>API: POST /api/v1/workspaces/{wsId}/domains/{domainId}/verify
    API->>Wrk: Enqueue verify_custom_domain_dns(_job_id="dns:{domainId}:{bucket}")
    API-->>Owner: 202 Accepted (status: "VERIFYING")

    Wrk->>DNS: Query TXT _portfoliobuilder-verify.www.vikramstudio.com & CNAME
    Wrk->>PG: INSERT domain_verification_attempts; UPDATE custom_domains SET status='PROVISIONING_TLS', verified_at=now()
    Wrk->>ACM: Request isolated per-tenant ACM cert (Tier 1) & attach to CloudFront Tenant
    Wrk->>PG: UPDATE custom_domains SET status='ACTIVE', tls_issued_at=now() + AuditLog
```

#### Custom Domain Registration Response (`201 Created`)
```json
{
  "id": "0193df86-8888-7000-8000-000000000888",
  "portfolio_id": "0193df60-0100-7000-8000-000000000100",
  "hostname": "www.vikramstudio.com",
  "domain_role": "PRIMARY_WWW",
  "tls_tier": "TIER1_CLOUDFRONT_ACM",
  "status": "PENDING_DNS",
  "dns_records_required": [
    {
      "record_type": "TXT",
      "host": "_portfoliobuilder-verify.www.vikramstudio.com",
      "value": "pb-verify=7d9f8e1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e",
      "purpose": "OWNERSHIP_VERIFICATION"
    },
    {
      "record_type": "CNAME",
      "host": "www.vikramstudio.com",
      "value": "domains.portfoliobuilder.example",
      "purpose": "TRAFFIC_ROUTING"
    }
  ],
  "verified_at": null,
  "tls_issued_at": null,
  "last_checked_at": null,
  "failure_reason_code": null,
  "version": 1,
  "created_at": "2026-12-19T15:15:00Z"
}
```
*(Once `status` reaches `PROVISIONING_TLS` on Tier 1, if AWS ACM requires an additional `_acme-challenge` / ACM validation CNAME record, `dns_records_required` appends `purpose: "TLS_CERTIFICATE_VALIDATION"` derived from `acm_validation_cname_jsonb`.)*

### 2.4 Tier 2 On-Demand ACME TLS SNI Allowlist Endpoint (`GET /internal/v1/domains/tls-allow`)

Called exclusively over the private VPC network by the stateless `ECS Fargate` `Caddy`/`Envoy` On-Demand TLS gateway (`DOC-P3-04` Sec. 3.2) before completing an ACME certificate handshake:
- **Request:** `GET /internal/v1/domains/tls-allow?domain=www.scale-customer.com` with `X-Internal-Service-Key`.
- **Verification Rule:** Returns `200 OK` `{ "hostname": "www.scale-customer.com", "allow_tls": true }` **only** when `custom_domains` contains a row with `hostname_normalized = 'www.scale-customer.com'`, `tls_tier = 'TIER2_NLB_ACME'`, `verified_at IS NOT NULL`, and `status IN ('PROVISIONING_TLS', 'ACTIVE', 'DEGRADED')`.
- **Rejection:** Returns `403 Forbidden` `{ "allow_tls": false }` in `< 1 ms` for all unknown, unverified (`PENDING_DNS`), or `REVOKED` hostnames, blocking certificate-issuance DoS attacks.

---

## 3. Cookieless Privacy-Safe Analytics APIs (`analytics` Module, `FR-ANL-01`)

### 3.1 Endpoint Summary Table

| Method & Path | `operationId` | Auth / Guard | Rate Bucket | Success | Tables Accessed (`DOC-P4-02` Sec. 11.1) |
|---|---|---|---|---|---|
| `POST /api/v1/public/analytics/events` | `analytics_ingest_public_beacon` | Public + Signed `site_beacon_token` | `rl:public:beacon` (`60 / 60s` per IP HMAC) | `202 Accepted` | `analytics_events` (monthly partitioned) |
| `GET /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/analytics/summary` | `analytics_get_portfolio_summary` | `workspace:read` | `rl:studio:read` | `200 OK` | `portfolio_analytics_daily` |

### 3.2 Cookieless Public Beacon Ingestion (`POST /api/v1/public/analytics/events`)

Designed for `navigator.sendBeacon(...)` with **zero cookies**, **zero localStorage visitor IDs**, **zero raw IP persistence**, and **zero browser fingerprinting** (`NFR-PRIV-01`, `FR-ANL-01`, `OQ-OPS-01`):
1. **Anti-Spoofing Token:** `site_beacon_token` is an HMAC-signed tuple `{portfolio_id}.{published_version_id}.{url_mode}.{exp_epoch}.{sig}` embedded by `Next.js` SSR from `publishing_resolve_public_portfolio`. Forged or expired tokens are dropped (`400 VALIDATION_ERROR`) so external bots cannot pollute arbitrary workspace metrics.
2. **Ephemeral Header Classification:** FastAPI classifies `CloudFront-Viewer-Country` -> `2-char ISO country_code`, `User-Agent` -> `DESKTOP | MOBILE | TABLET` (dropping known search-crawler bots), and `Referer` -> `DIRECT | SEARCH | SOCIAL | PROFESSIONAL_NETWORK | EXTERNAL_REFERRAL` in memory, then discards all request headers and client IP addresses before inserting into `analytics_events`.

**Request (`POST /api/v1/public/analytics/events`):**

```json
{
  "site_beacon_token": "v1.0193df60-0100.0193df85-5555.CUSTOM_DOMAIN.1797693600.9f2a8b1c",
  "event_type": "PROJECT_CLICK",
  "target_item_id": "0193df73-0001-7000-8000-000000000055"
}
```

**Response (`202 Accepted`, zero `Set-Cookie` headers):**

```json
{
  "accepted": true
}
```

### 3.3 Workspace Portfolio Engagement Summary (`GET .../portfolios/{portfolio_id}/analytics/summary`)

Queries pre-aggregated `portfolio_analytics_daily` rows (`from_date`..`to_date`, max `366` days per query):
```json
{
  "portfolio_id": "0193df60-0100-7000-8000-000000000100",
  "from_date": "2026-11-20",
  "to_date": "2026-12-19",
  "totals": {
    "page_views": 1420,
    "project_clicks": 318,
    "social_clicks": 195,
    "contact_cta_clicks": 64
  },
  "by_url_mode": {
    "PATH": 210,
    "SUBDOMAIN": 390,
    "CUSTOM_DOMAIN": 820
  },
  "by_referrer_category": {
    "PROFESSIONAL_NETWORK": 640,
    "DIRECT": 480,
    "SEARCH": 215,
    "SOCIAL": 85
  },
  "top_countries": [
    { "country_code": "IN", "page_views": 890 },
    { "country_code": "US", "page_views": 310 },
    { "country_code": "DE", "page_views": 95 }
  ],
  "daily_series": [
    {
      "metric_date": "2026-12-19",
      "page_views": 74,
      "project_clicks": 19,
      "social_clicks": 11,
      "contact_cta_clicks": 4
    }
  ]
}
```
