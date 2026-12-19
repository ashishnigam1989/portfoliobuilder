# Phase 3: AWS Cloud Topology, CI/CD, Security, Secrets, DR, and Observability

**Document ID:** `DOC-P3-06`  
**Phase:** Phase 3 - System Architecture Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-009`; Submitted for Phase 3 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-009`](../00-project-management/01-Architecture-Decision-Log.md#adr-009-aws-native-cloud-topology-and-scalable-3-mode-custom-domain-tls-architecture), [`.cursor/rules/03-security-rules.mdc`](../../.cursor/rules/03-security-rules.mdc), [`05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md)

---

## 1. AWS Native Cloud & Multi-AZ Network Topology (`Confirmed` via `ADR-009`)

Portfolio Builder runs on a **100% managed, serverless-container AWS native architecture** across isolated `staging` and `production` environments (plus Docker Compose parity for `local` developer setups).

### 1.1 VPC Subnet & Security Group Isolation

```mermaid
flowchart TB
    subgraph GlobalEdge["AWS Global Edge (us-east-1 Control Plane)"]
        R53["Amazon Route 53<br/>(Platform DNS Zone)"]
        WAF["AWS WAFv2<br/>(OWASP Rules, Rate Limits, Bot Control)"]
        CF["Amazon CloudFront<br/>(Platform Wildcard + Multi-Tenant Custom Domains)"]
        ACM_EDGE["AWS ACM (us-east-1)<br/>(Wildcard + Per-Tenant Custom Domain Certs)"]
    end

    subgraph VPC["Regional Production VPC (Multi-AZ: AZ-a & AZ-b)"]
        subgraph PubSub["Public Subnets (AZ-a / AZ-b)"]
            ALB["Application Load Balancer (ALB)<br/>(Accepts CloudFront Prefix List + X-Origin-Verify Only)"]
            NAT["Managed NAT Gateways<br/>(Outbound HTTPS to OpenAI/Anthropic/Razorpay/Stripe)"]
        end

        subgraph AppSub["Private Application Subnets (ECS Fargate - Zero Public IPs)"]
            ECS_WEB["ECS Fargate Service: nextjs-web<br/>(SSR/ISR & Studio UI)"]
            ECS_API["ECS Fargate Service: fastapi-api<br/>(16-Module Python Monolith)"]
            ECS_WRK["ECS Fargate Service: arq-worker<br/>(Async Queue & Cron Runner)"]
        end

        subgraph DataSub["Private Isolated Data Subnets (No Internet / No NAT Route)"]
            RDS[("Amazon RDS PostgreSQL 16<br/>(Multi-AZ, KMS Encrypted, PITR)")]
            REDIS[("Amazon ElastiCache Redis 7<br/>(Multi-AZ Failover, TLS + Auth)")]
        end

        subgraph VPCE["Private VPC Endpoints"]
            EP["S3 Gateway Endpoint + Interface Endpoints<br/>(ECR, Secrets Manager, KMS, CloudWatch Logs)"]
        end
    end

    subgraph StorageAndSec["Regional AWS Managed Storage & Security"]
        S3_PRIV[("S3 Private Bucket<br/>(BlockPublicAccess=True, KMS)")]
        S3_PUB[("S3 Published Media Bucket<br/>(BlockPublicAccess=True, CloudFront OAC)")]
        SECRETS["AWS Secrets Manager + AWS KMS CMKs"]
        CW["Amazon CloudWatch + X-Ray / OTLP"]
    end

    R53 --> CF
    WAF --- CF
    ACM_EDGE --- CF
    CF --> ALB
    CF -->|"OAC"| S3_PUB

    ALB --> ECS_WEB
    ALB --> ECS_API
    ECS_WEB -->|"Internal Service Discovery / Internal ALB"| ECS_API

    ECS_API & ECS_WRK -->|"SG: 5432 Only from API/Worker"| RDS
    ECS_API & ECS_WRK -->|"SG: 6379 TLS Only from API/Worker"| REDIS
    ECS_API & ECS_WRK --> EP
    ECS_API & ECS_WRK --> NAT
    EP --> S3_PRIV & S3_PUB & SECRETS & CW
```

### 1.2 Security Group Least-Privilege Matrix

| Resource | Inbound Allowed From | Port / Protocol | Outbound Policy |
|---|---|---|---|
| **`ALB`** | AWS CloudFront Managed Prefix List (`com.amazonaws.global.cloudfront.origin-facing`) | `443 / HTTPS` | Only to `nextjs-web` and `fastapi-api` target ports |
| **`nextjs-web` (Fargate)** | `ALB` Security Group | `3000 / TCP` | Only to `fastapi-api` (internal endpoint) + VPC Endpoints (`CloudWatch`, `ECR`, `Secrets Manager`) |
| **`fastapi-api` (Fargate)** | `ALB` SG + `nextjs-web` SG | `8000 / TCP` | `RDS` (`5432`), `Redis` (`6379`), VPC Endpoints, and `443` via NAT for external AI/Billing/OAuth APIs |
| **`arq-worker` (Fargate)** | **None** (`0` inbound ports open) | None | `RDS` (`5432`), `Redis` (`6379`), DNS (`53`/DoH for domain verification), `ACM` API, VPC Endpoints, and `443` via NAT |
| **`RDS PostgreSQL`** | `fastapi-api` SG + `arq-worker` SG (never `nextjs-web`!) | `5432 / TCP` (TLS enforced) | None |
| **`ElastiCache Redis`** | `fastapi-api` SG + `arq-worker` SG (never `nextjs-web`!) | `6379 / TCP` (TLS + AUTH) | None |

Notice how the VPC network firewall physically reinforces `ADR-007`: `nextjs-web` tasks are **blocked at the AWS Security Group level** from reaching `RDS PostgreSQL` or `ElastiCache Redis`.

### 1.3 ECS Fargate Autoscaling Strategy (`Proposed`)

| ECS Service | Baseline Tasks (`Staging` / `Prod`) | Scaling Metric | Scaling Bounds |
|---|---|---|---|
| `nextjs-web` | `1` / `2` (Multi-AZ) | Target CPU `65%` & ALB RequestCountPerTarget | `2..20` tasks |
| `fastapi-api` | `1` / `2` (Multi-AZ) | Target CPU `60%` & ALB `TargetResponseTime` | `2..20` tasks |
| `arq-worker` | `1` / `2` (Multi-AZ) | Custom CloudWatch metric `ARQQueueDepth` (`> 25` jobs per worker) + CPU `70%` | `2..16` tasks |

---

## 2. CI/CD Pipeline Blueprint (GitHub Actions -> AWS ECR & ECS)

To enforce `AGENTS.md` Section 6 (Definition of Done) automatically on every PR from Phase 8 onward:

```mermaid
flowchart LR
    PR["Pull Request / Push"] --> Lint["Stage 1: Static & Boundary Gates<br/>- Ruff + Mypy/Pyright (Python)<br/>- Import-Linter 16-Module DAG Check<br/>- ESLint + tsc (Next.js)<br/>- OpenAPI Schema Drift Check<br/>- Secret & Dependency Scan"]

    Lint --> Tests["Stage 2: Automated Test Gates<br/>(Ephemeral Postgres 16 + Redis 7)<br/>- Unit & Integration Tests<br/>- Mandatory Workspace Isolation Negative Suite<br/>- Mandatory AI Approval & Anti-Fabrication Suite<br/>- Mandatory Publishing Snapshot & Domain Suite<br/>- Playwright Critical Journey Smoke"]

    Tests -->|"Merge to main"| Build["Stage 3: Immutable Build (GitHub OIDC)<br/>- Build web & backend Docker images (SHA-tagged)<br/>- Container vulnerability scan<br/>- Push to Amazon ECR (Zero static AWS keys)"]

    Build --> Stg["Stage 4: Staging Deploy & Smoke<br/>- Run Alembic migration one-off ECS task<br/>- Update ECS services (Rolling + Circuit Breaker)<br/>- Automated health & E2E smoke check"]

    Stg -->|"Engineering Lead Gate (Prod)"| Prod["Stage 5: Production Release<br/>- Backward-compatible Alembic expand migration<br/>- ECS Rolling Deploy + Auto-Rollback on 5xx/Health Fail"]
```

### 2.1 Zero-Downtime Database Migration Rule (`Alembic`)
Because rolling ECS deployments briefly run `vN` and `vN+1` tasks concurrently, all Phase 8+ `Alembic` migrations follow the **Expand -> Migrate -> Contract** discipline:
- Never rename or drop a live column in the same release that deploys code removing references to it.
- Pre-deploy ECS migration tasks acquire an explicit PostgreSQL `lock_timeout = '5s'` and `statement_timeout = '60s'` so migrations never stall production traffic behind long table locks.

---

## 3. Security, Secrets Management, KMS, and Media Hardening (`NFR-SEC-01..05`)

### 3.1 Secrets & Encryption (`AWS Secrets Manager` + `AWS KMS`)
1. **Zero Plaintext Secrets in Repo or Images (`Confirmed`):** Database URLs, Redis auth tokens, session/CSRF signing keys, `X-Origin-Verify` shared secrets, `OpenAI` / `Anthropic` API keys, and `Razorpay` / `Stripe` API + webhook secrets reside exclusively in **`AWS Secrets Manager`** encrypted with customer-managed **`AWS KMS` keys (`CMKs`)**.
2. **Task-Scoped IAM Roles:**
   - `nextjs-web` task role has **zero** access to DB, AI, or payment secrets.
   - `fastapi-api` and `arq-worker` read only their environment-scoped secret ARNs (`arn:aws:secretsmanager:{region}:{acct}:secret:pb/{env}/*`).
3. **Encryption Everywhere:**
   - **At Rest:** KMS encryption enabled on `RDS PostgreSQL` volumes, automated RDS snapshots, `ElastiCache Redis` RDB backups, both `S3` buckets (`SSE-KMS` / `SSE-S3`), and `CloudWatch` log groups.
   - **In Transit:** `HTTPS` (`TLS 1.2+` / `TLS 1.3`, `Strict-Transport-Security` HSTS) enforced at CloudFront, ALB, RDS (`rds.force_ssl = 1`), and ElastiCache (`TransitEncryptionEnabled = true`).

### 3.2 Edge WAF, Rate Limiting, and HTTP Security Headers
- **AWS WAFv2 at CloudFront:** AWS Managed Common Rule Set (SQLi/XSS), Known Bad Inputs, IP reputation lists, and edge rate-based throttling protecting `/api/v1/auth/*`, `/api/v1/public/*`, and `/api/v1/webhooks/*`.
- **Application-Aware Redis Rate Limiting:** Granular per-user and per-workspace sliding-window limits inside FastAPI (for example login attempts per IP/email, AI generation requests per workspace, custom-domain verify triggers per workspace).
- **Strict Response Headers:**
  - Studio UI: tight `Content-Security-Policy` (`script-src 'self'` with nonce, `object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'self'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`.
  - User Media (`S3` / `CloudFront`): served from a dedicated asset origin (`media.{platform-domain}`) separate from the authenticated cookie host (`app.{platform-domain}`), blocking any cookie sharing or script execution (`Content-Security-Policy: sandbox` + strict raster/PDF MIME allowlist).

---

## 4. Backups, Disaster Recovery, and Privacy Erasure Architecture

### 4.1 Resilience & Recovery Posture (`NFR-REL-02..03`, Supporting `OQ-OPS-04`)

| Data Store | Backup & High-Availability Mechanism | Recovery Capability (`Proposed` Pending `OQ-OPS-04`) |
|---|---|---|
| **`RDS PostgreSQL`** | Multi-AZ synchronous standby + automated daily snapshots (`35-day` prod retention) + continuous transaction log (`WAL`) archiving to S3 (`PITR`) | Automatic AZ failover `< 60-120s`; Point-in-Time Recovery to any second supporting **`RPO <= 5 min` (well within `<= 1h` target)** and **`RTO <= 2-4h`**. |
| **`Amazon S3`** | Bucket Versioning enabled + server-side encryption + lifecycle rules purging incomplete multipart uploads (`7d`) and noncurrent deleted versions per compliance window | `99.999999999%` (`11 nines`) object durability; protects against accidental overwrite. |
| **`ElastiCache Redis`** | Multi-AZ automatic failover + daily RDB snapshots | Cache/session warm-rebuild tolerant; critical billing webhooks and published snapshots remain durably backed by PostgreSQL. |
| **`Infrastructure`** | Reproducible IaC (`infrastructure/aws/`) + ECR immutable image tags | Full environment reconstruction from Git + RDS PITR snapshot; restore drills executed prior to Phase 12 go-live. |

### 4.2 Right-to-Erasure & Takedown Execution (`NFR-PRIV-03`, `OQ-OPS-02`)
When `WS_OWNER` confirms workspace/account deletion (`FR-WS-03`, `FR-IDN-04`):
1. **Immediate Synchronous Step (`< 1s`):** Marks `Workspace` / `Portfolios` unpublished, detaches `SlugReservation` and `DomainMapping` routing, deletes Redis snapshot keys, and triggers urgent CloudFront cache invalidation (`< 5 min` takedown target).
2. **Asynchronous Governed Purge (`ARQ`):** Deletes `S3` private workspace media, published snapshot media copies, exported resume PDFs, ACM custom-domain certificates, and tenant rows per the retention grace window confirmed in `OQ-OPS-02`, while recording an anonymized compliance tombstone in `AuditLog`.

---

## 5. Observability, OpenTelemetry, Structured Logging, and Alarms (`NFR-OBS-01`)

While keeping optional third-party SaaS APM tooling (`Sentry` / `Datadog`) open under `OQ-TECH-06`, the core application standardizes on **vendor-neutral `OpenTelemetry` (`OTel`) + structured JSON logging + `Amazon CloudWatch`**:

### 5.1 Distributed Tracing & Correlation Propagation
- Every edge request receives or preserves a W3C `traceparent` header and `X-Request-ID` UUID.
- `Next.js` OpenTelemetry SDK -> propagates trace headers on every typed OpenAPI request -> `FastAPI` OTel ASGI instrumentation -> `SQLAlchemy` async query spans -> `Redis` spans -> `httpx` external adapter spans (`OpenAI`, `Anthropic`, `Razorpay`, `Stripe`) -> `ARQ` job metadata (`traceparent` serialized into `TenantJobEnvelope` so async workers link back to the originating user action).

### 5.2 Redacted Structured Logging (`NFR-SEC-05`)
- `structlog` (Python) and `pino` (Next.js) emit single-line JSON logs containing `timestamp`, `level`, `service`, `env`, `request_id`, `trace_id`, `workspace_id` (when verified), `module`, `event`, and `duration_ms`.
- A mandatory **Log Redaction Processor** scrubs `password`, `token`, `secret`, `authorization`, `cookie`, `set-cookie`, `x-csrf-token`, `stripe-signature`, `x-razorpay-signature`, presigned URL query strings (`X-Amz-Signature`), and raw user email/phone fields before writing to `stdout` / `CloudWatch Logs`.

### 5.3 Operational Metrics & CloudWatch Alarm Matrix (`Proposed`)

| Category | Key Metric | Warning Threshold (P2) | Critical Page Threshold (P1) |
|---|---|---|---|
| **Public Portfolio SLO** | Public resolver `5xx` error rate & `p95` TTFB | `5xx > 0.5%` or `p95 > 300ms` (`5m`) | `5xx > 2.0%` or health check failure (`2m`) |
| **Studio API Health** | `/api/v1/*` `5xx` rate & `p95` latency (non-AI) | `5xx > 1.0%` or `p95 > 400ms` (`5m`) | `5xx > 3.0%` (`3m`) or RDS CPU/Connections `> 85%` |
| **Tenant Security** | Cross-workspace `403`/`401` spike or WAF block surge | `> 5x` baseline per IP/session (`5m`) | Sustained credential-stuffing or IDOR probe pattern |
| **AI Gateway & Spend** | Primary `OpenAI` fallback rate & daily workspace/global token spend | Fallback to `Anthropic > 15%` (`10m`) or `80%` daily cost budget | Both `OpenAI` & `Anthropic` failing (`> 20%` total AI error rate) |
| **Async `ARQ` Workers** | Queue lag (`oldest_job_age_sec`) & exhausted-retry dead letters | Queue lag `> 60s` | Any billing webhook dead-letter (`>= 1`) or PDF export lag `> 300s` |
| **Custom Domains & ACM** | `ACMQuotaUtilizationPct` & stuck `PROVISIONING_TLS` domains | ACM quota `>= 60%` (`Request quota bump`) | ACM quota `>= 80%` (`Enable Tier 2`) or cert renewal `< 14d` remaining |
