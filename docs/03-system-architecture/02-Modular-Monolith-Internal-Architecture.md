# Phase 3: Modular Monolith Internal Architecture

**Document ID:** `DOC-P3-02`  
**Phase:** Phase 3 - System Architecture Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-001`, `ADR-004`, `ADR-007`, `ADR-008`; Submitted for Phase 3 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`AGENTS.md`](../../AGENTS.md), [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md), [`01-Product-Requirements-Document.md`](../02-product-requirements/01-Product-Requirements-Document.md), [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md)

---

## 1. Modular Monolith Design Philosophy (`Confirmed` via `ADR-001` & `ADR-007`)

Portfolio Builder is architected as a **single unified Python `FastAPI` modular monolith** paired with a **`Next.js` (TypeScript, App Router) frontend** and **`ARQ` async workers** built from the same backend repository.

To achieve microservice-grade domain clarity without distributed-system overhead, the monolith enforces four structural laws:
1. **Explicit Module Encapsulation:** All 16 business capabilities mandated by `ADR-001` exist as top-level Python packages under `src/backend/app/modules/<module_name>/`.
2. **Public Contract Only (`contracts.py` / `facade.py`):** Module `A` may invoke Module `B` exclusively through `B`'s typed application facade/protocol and immutable `Pydantic`/dataclass DTOs. Module `A` must **never** import `B`'s `SQLAlchemy` ORM models, internal repositories, or private helpers.
3. **Single-Module Table Ownership:** Every PostgreSQL table is owned by exactly **one** module for writes and schema migrations. Cross-module foreign keys are allowed at the physical database level (designed in Phase 4), while application-level mutations flow strictly through the owning module's application service.
4. **Acyclic Module Dependency Graph:** Module dependencies form a strict Directed Acyclic Graph (DAG) verified automatically in CI via Python architectural import linting (`import-linter` / `tach`) starting in Phase 8 (`NFR-OBS-02`).

---

## 2. Complete Catalog of the 16 Bounded Domain Modules

| # | Module Package | Architectural Tier | Owned Domain Concepts & Tables (Logical) | Public Application Contract (`Facade` / `Ports`) | Owned `ARQ` Background Jobs |
|---|---|---|---|---|---|
| 1 | `audit` | Tier 0: Kernel | `AuditLog` (append-only security, admin, publishing, AI approval, and billing trail) | `AuditServicePort.record(AuditEventCreate)` | Async archive/retention compaction (future) |
| 2 | `identity` | Tier 1: Tenancy & Auth | `User`, `UserCredential`, `OAuthAccountLink`, `AuthSession`, `VerificationToken` | `IdentityFacade`: session validation, credential lifecycle, pluggable OAuth/SSO factor verification (`OQ-WS-01`) | Expired token/session cleanup |
| 3 | `workspace` | Tier 1: Tenancy & Auth | `Workspace`, `WorkspaceMember`, `WorkspaceInvitation`, `WorkspaceExportJob` | `WorkspaceFacade`: membership lookup, default workspace creation (`FR-WS-01`), portable data export (`FR-WS-03`) | `generate_workspace_export`, `execute_workspace_purge` |
| 4 | `organization` | Tier 1: Tenancy & Auth | `Organization`, `OrganizationMember`, `Cohort`, `CohortInvitation` | `OrganizationFacade`: B2B org membership checks, cohort sponsorship lookup, alumni offboarding (`FR-ORG-01..04`) | `process_bulk_cohort_invites` (`Phase-Next`) |
| 5 | `authorization` | Tier 1: Tenancy & Auth | Stateless policy evaluator + cached membership/permission projections | `AuthorizationFacade`: `authorize_workspace(...)`, `authorize_org(...)`, `authorize_platform_admin(...)` (`DOC-P2-03`) | None (synchronous policy engine) |
| 6 | `billing` | Tier 1/3: Entitlements & Gateways | `Plan`, `Subscription`, `EntitlementOverride`, `BillingWebhookEvent`, `InvoiceRecord` | `EntitlementServicePort` (Tier 1 read seam for all modules) + `BillingWebhookService` (`RazorpayAdapter`, `StripeAdapter`) | `process_billing_webhook`, `reconcile_subscriptions` |
| 7 | `media` | Tier 2: Core Assets & Career Truth | `MediaAsset`, `PublishedMediaBinding` | `MediaFacade`: mint upload intents, verify workspace ownership (`assert_assets_owned_by_workspace`), publish/revoke public assets | `validate_and_finalize_media`, `purge_deleted_media` |
| 8 | `templates` | Tier 2: Core Assets & Career Truth | `Template`, `TemplateVersion`, `ResumeLayout`, `ThemePreset` | `TemplatesFacade`: resolve template/layout schema, validate theme tokens & WCAG contrast, list catalog (`FR-TPL-01..03`) | None |
| 9 | `profile` | Tier 2: Core Assets & Career Truth | `ProfessionalProfile`, `Experience`, `ExperienceHighlight`, `Education`, `ProfileSkill`, `Project`, `Certification`, `Achievement`, `SocialLink`, `ProfileImportStaging` | `ProfileFacade`: canonical career CRUD, projection read DTOs for `Portfolio`/`Resume`, completeness calculation, promote-override command | `parse_staged_resume_import` (`Conditional on OQ-PROF-02`) |
| 10 | `cms` | Tier 3: Presentations & AI | Rich-text AST schema & sanitizer, workspace dashboard aggregator, preview token validator | `CMSFacade`: `sanitize_rich_text(...)`, `get_workspace_dashboard_summary(...)`, draft preview orchestration (`FR-CMS-01..03`) | None |
| 11 | `portfolio` | Tier 3: Presentations & AI | `Portfolio`, `PortfolioSectionConfig`, `PortfolioItemSelection`, `PortfolioOverride` | `PortfolioFacade`: draft configuration CRUD, lossless template switching (`FR-PORT-03`), build publishable projection | None |
| 12 | `publishing` | Tier 3: Presentations & AI | `PublishedVersion`, `SlugReservation`, `DomainMapping`, `DomainVerificationAttempt` | `PublishingFacade`: publish/republish/rollback/unpublish, 3-mode URL resolver, DNS TXT/CNAME verifier, ACM/TLS coordinator, cache invalidator | `verify_custom_domain_dns`, `poll_acm_certificate_status`, `invalidate_edge_caches` |
| 13 | `resume` | Tier 3: Presentations & AI | `Resume`, `ResumeSectionConfig`, `ResumeItemSelection`, `ResumeVersion`, `ResumeExportJob` | `ResumeFacade`: role-targeted resume CRUD, immutable `ResumeVersion` snapshot creation, export orchestration (`FR-RES-01..04`) | `render_resume_export_pdf` (+ DOCX seam `OQ-RES-01`) |
| 14 | `ai` | Tier 3: Presentations & AI | `AISuggestion`, `AIUsage`, `PromptTemplateVersion` | `AIFacade`: grounded suggestion generation (`OpenAI` + `Anthropic`), anti-fabrication validator, `Approve / Edit+Approve / Reject` state transitions | `expire_stale_ai_suggestions`, `rollup_ai_usage_metrics` |
| 15 | `analytics` | Tier 3: Presentations & AI | `PortfolioViewAggregate`, `EngagementCounter` | `AnalyticsFacade`: privacy-safe cookieless event ingestion & workspace engagement queries (`FR-ANL-01`, `Phase-Next`) | `aggregate_portfolio_views` |
| 16 | `admin` | Tier 4: Platform Operations | `ModerationCase`, `SystemReservedHandle` | `AdminFacade`: global template publishing/deprecation, emergency URL takedown (`FR-ADM-02`), read-scoped audited support diagnostics (`FR-ADM-03`) | None |

---

## 3. Acyclic Module Dependency Hierarchy (DAG)

Lower tiers never import higher tiers. Cross-cutting reads (such as `EntitlementServicePort` and `AuditServicePort`) expose narrow abstract protocols in `core/ports/` or Tier 0/1 `contracts.py` to prevent circular imports:

```mermaid
flowchart TB
    subgraph T4["Tier 4: Platform Operations"]
        ADM["admin"]
    end

    subgraph T3["Tier 3: Presentations, Publishing, AI & Insights"]
        PUB["publishing"]
        CMS["cms"]
        PORT["portfolio"]
        RES["resume"]
        AI["ai"]
        ANL["analytics"]
    end

    subgraph T2["Tier 2: Canonical Career Truth & Reusable Catalogs"]
        PROF["profile"]
        TPL["templates"]
        MED["media"]
    end

    subgraph T1["Tier 1: Identity, Tenancy, Policy & Entitlements"]
        AUTHZ["authorization"]
        WS["workspace"]
        ORG["organization"]
        IDN["identity"]
        BILL["billing (EntitlementServicePort)"]
    end

    subgraph T0["Tier 0: Cross-Cutting Kernel"]
        AUD["audit"]
        CORE["core (config, db session, security, redis, job queue port, telemetry)"]
    end

    ADM --> PUB
    ADM --> TPL
    ADM --> WS
    ADM --> AUTHZ
    ADM --> AUD

    PUB --> PORT
    PUB --> PROF
    PUB --> TPL
    PUB --> MED
    PUB --> BILL

    CMS --> PROF
    CMS --> PORT
    CMS --> RES
    CMS --> AI

    PORT --> PROF
    PORT --> TPL
    PORT --> MED
    PORT --> BILL

    RES --> PROF
    RES --> TPL
    RES --> MED
    RES --> BILL

    AI --> PROF
    AI --> PORT
    AI --> RES
    AI --> BILL

    ANL --> PUB
    ANL --> WS

    PROF --> MED
    PROF --> WS
    MED --> WS
    MED --> BILL

    AUTHZ --> WS
    AUTHZ --> ORG
    AUTHZ --> IDN
    WS --> IDN
    ORG --> IDN
    ORG --> WS
    BILL --> WS
    BILL --> ORG

    PUB & PORT & RES & AI & PROF & MED & WS & ORG & IDN & BILL & AUTHZ --> AUD
    AUD --> CORE
```

---

## 4. Internal Module Layering Pattern (Clean / Hexagonal Inside Each Module)

Every module inside `src/backend/app/modules/<module>/` follows a uniform 4-part internal layout (`Proposed` blueprint for Phase 8 scaffolding):

1. **`domain/` (Pure Python, Framework-Free):**
   - Domain entities, value objects, enums, state-transition guards (for example `AISuggestionStatus` transition table or `DomainStatus` state machine), and domain events.
   - Zero imports from `FastAPI`, `SQLAlchemy`, `Redis`, or external vendor SDKs.
2. **`application/` (Use Cases, Facades & DTOs):**
   - `contracts.py`: Public `Protocol` interface + immutable `Pydantic` DTOs exposed to sibling modules.
   - `services.py` / `commands.py` / `queries.py`: Orchestrates `AuthorizationFacade`, `UnitOfWork`, domain rules, `AuditServicePort`, and post-commit job scheduling.
3. **`infrastructure/` (Persistence & External Adapters):**
   - `orm.py`: Module-private `SQLAlchemy 2.0` mapped classes (`__tablename__` prefixed or cleanly namespaced).
   - `repositories.py`: Concrete subclasses of `WorkspaceScopedRepository` (for tenant tables) or `GlobalRepository` (for global `Templates` / `Users`).
   - `adapters/`: External vendor implementations (for example `OpenAIAdapter` and `AnthropicAdapter` inside `modules/ai/infrastructure/adapters/`; `RazorpayAdapter` and `StripeAdapter` inside `modules/billing/infrastructure/adapters/`).
4. **`api/` (FastAPI HTTP Delivery):**
   - `router.py`, `schemas.py` (HTTP OpenAPI request/response models), and route-level dependencies. Thin translation layer delegating immediately to `application/`.

---

## 5. Phase 8 Repository & Package Blueprint (`Proposed`)

**Phase 3 Constraint (`Confirmed`):** Zero files are created under `src/`, `tests/`, `infrastructure/`, or `scripts/` during Phase 3. When Phase 8 (`Engineering Foundation & Development Setup`) executes after Phase 4-7 approvals, it must instantiate the following repository topology:

```text
portfoliobuilder/
├── AGENTS.md
├── README.md
├── .cursor/rules/
├── docs/00-project-management/ .. docs/14-handover/
├── src/
│   ├── backend/                                  # Python 3.12+ FastAPI Modular Monolith + ARQ Worker
│   │   ├── pyproject.toml                        # uv / Poetry lockfile, Ruff, Mypy, Pytest, Import-Linter
│   │   ├── alembic.ini
│   │   ├── migrations/                           # Single unified Alembic migration tree (Phase 8+)
│   │   └── app/
│   │       ├── main.py                           # FastAPI app factory, lifespan, OpenAPI 3.1 config
│   │       ├── core/                             # Config, AsyncSession UoW, Redis, Security, OTel, Errors
│   │       ├── modules/
│   │       │   ├── identity/                     # {domain, application, infrastructure, api}
│   │       │   ├── authorization/
│   │       │   ├── workspace/
│   │       │   ├── organization/
│   │       │   ├── profile/
│   │       │   ├── portfolio/
│   │       │   ├── cms/
│   │       │   ├── templates/
│   │       │   ├── publishing/
│   │       │   ├── resume/
│   │       │   ├── ai/
│   │       │   ├── media/
│   │       │   ├── billing/
│   │       │   ├── analytics/
│   │       │   ├── admin/
│   │       │   └── audit/
│   │       └── worker/
│   │           ├── settings.py                   # ARQ WorkerSettings, Redis pool, retries, cron registry
│   │           └── tasks.py                      # Thin task entrypoints delegating to module services
│   │
│   └── frontend/                                 # Next.js (TypeScript, App Router) - Zero Direct DB Access
│       ├── package.json
│       ├── next.config.ts
│       └── src/
│           ├── proxy.ts                          # Host/path normalization for Mode A, Mode B, Mode C
│           ├── app/
│           │   ├── (marketing)/                  # Landing, template catalog preview
│           │   ├── (auth)/                       # Login, register, verify, password recovery
│           │   ├── (studio)/                     # Authenticated Workspace Studio (/workspaces/[wsId]/*)
│           │   ├── (admin)/                      # Platform Admin & Support Admin consoles
│           │   └── _sites/[siteKey]/             # SSR/ISR Public Portfolio renderer (Mode A/B/C)
│           ├── components/
│           │   ├── studio/                       # Profile forms, AI side-by-side diff modal, Resume Studio
│           │   └── portfolio-templates/          # First-party versioned template React Server Components
│           └── lib/
│               └── api-client/                   # Auto-generated OpenAPI 3.1 types & server/client fetchers
│
├── tests/
│   ├── backend/
│   │   ├── unit/                                 # Pure domain, anti-fabrication validator, policy tests
│   │   ├── integration/                          # Module service + PostgreSQL + Redis tests
│   │   ├── security_isolation/                   # Mandatory cross-workspace IDOR & FK negative tests
│   │   ├── ai_guardrails/                        # Mandatory Suggest->Approve/Reject & zero-fabrication tests
│   │   └── publishing_visibility/                # Mandatory draft vs PublishedVersion & DNS verification tests
│   └── frontend/
│       ├── unit/                                 # Component & template token tests
│       └── e2e/                                  # Playwright end-to-end user journey tests (UJ-01..10)
│
├── infrastructure/
│   ├── docker/                                   # Multi-stage Dockerfiles (web, api/worker) & docker-compose.yml
│   └── aws/                                      # AWS IaC (Terraform / CDK - finalized in Phase 8/12)
│
└── scripts/
    ├── export-openapi.sh                         # Deterministic FastAPI -> frontend OpenAPI type sync
    └── check-module-boundaries.sh                # Architectural import-linter verification
```

---

## 6. Transaction Boundaries, Domain Events, and Async Job Dispatch

### 6.1 Unit-of-Work (`SqlAlchemyUnitOfWork`) Boundary (`Proposed`)

1. **One HTTP Command = One Atomic Database Transaction:** A mutating request (such as approving an `AISuggestion` into `Experience.highlights` and recording an `AuditLog` entry) executes inside a single `AsyncSession` transaction managed by `SqlAlchemyUnitOfWork`.
2. **Audit Co-Commit Guarantee (`INV-02`, `FR-AUD-01`):** Sensitive mutations write their `AuditLog` row within the **same PostgreSQL transaction** as the domain state change. If the audit insert fails, the domain mutation rolls back; if the domain mutation rolls back, no phantom audit entry commits.
3. **Post-Commit Side Effects Only:** External network calls or `ARQ` job enqueues that depend on committed database rows are buffered on the `UnitOfWork` during command execution and dispatched **strictly after `session.commit()` succeeds** (or via a database-persisted job/outbox table for critical billing/publishing workflows so a transient Redis blip never loses a committed publish invalidation or webhook event).

### 6.2 Inter-Module Interaction Rules Summary

| Scenario | Approved Pattern | Prohibited Anti-Pattern |
|---|---|---|
| `Portfolio` needs canonical `Experience` & `Project` items for draft preview or publish | Call `ProfileFacade.get_profile_projection(workspace_id, profile_id)` returning immutable `ProfileProjectionDTO`. | `SELECT * FROM experiences` directly inside `modules/portfolio/`. |
| `AI` suggestion is approved by user for `ProfessionalProfile.summary` | `AIFacade.approve_suggestion(...)` transitions `AISuggestion` to `APPROVED` and invokes `ProfileFacade.apply_approved_ai_text(...)` + `AuditServicePort.record(...)` in one `UnitOfWork`. | Frontend updating `Profile` directly without transitioning `AISuggestion`, or `AI` mutating `professional_profiles` SQL table directly. |
| `Publishing` creates `PublishedVersion #N` | `PublishingFacade` requests assembled draft state from `PortfolioFacade`, template schema metadata from `TemplatesFacade`, and promotes referenced media via `MediaFacade` before inserting `PublishedVersion`. | Live public renderer reading mutable `Portfolio` draft or `ProfessionalProfile` tables directly. |
| `Profile`, `Publishing`, or `AI` checks plan limits | Call `EntitlementServicePort.check_entitlement(workspace_id, capability)` exposed by `Billing`. | Hardcoding `if plan == "FREE": max_domains = 0` inside `Publishing` or `AI`. |

---

## 7. Architectural Seams for Content, Templates, and Export Open Questions

While preserving `OQ-TPL-02`, `OQ-TPL-04`, `OQ-PROF-04`, and `OQ-RES-01` as `Open` in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md) until Engineering Lead sign-off, Phase 3 establishes safe default architectural seams:

1. **Template Packaging (`OQ-TPL-02` - `Proposed` Architecture):** First-party React Server Component (`RSC`) template renderers in `src/frontend/src/components/portfolio-templates/` paired with versioned JSON Schema token definitions in `modules/templates/`. Zero user-uploaded raw HTML/JS templates are executed, guaranteeing `NFR-SEC-04` XSS immunity and sub-300ms SSR/ISR speed (`NFR-PERF-01`).
2. **Template Version Pinning (`OQ-TPL-04` - `Proposed` Architecture):** `PublishedVersion` stores `template_id` + `template_version` (`major.minor.patch`). Major layout versions render via version-namespaced RSC entrypoints (`templates/developer-v1`, `templates/developer-v2`), while non-breaking security/accessibility patch fixes apply cleanly within the major renderer.
3. **Structured Rich-Text Storage (`OQ-PROF-04` - `Proposed` Architecture):** Narrative fields (`summary`, project `narrative`) use a constrained, schema-validated JSON AST (TipTap/ProseMirror-compatible subset: `doc`, `paragraph`, `bulletList`, `listItem`, `bold`, `italic`, `link` with `https://`/`http://`/`mailto:` allowlist) inside `modules/cms/`. This AST serializes losslessly to both React elements (for web `Portfolios`) and structured layout blocks (for PDF/DOCX `Resumes`) without raw HTML parsing vulnerabilities.
4. **Deterministic Document Export Engine (`OQ-RES-01` - `Proposed` Architecture):** Inside the `ARQ` worker (`modules/resume/infrastructure/`), `ResumeExportPort` renders ATS-clean, machine-selectable PDFs via a sandboxed HTML/CSS-to-PDF engine (`WeasyPrint` or offline headless Chromium with all network egress disabled to prevent SSRF), with a pluggable `python-docx` adapter seam ready if `DOCX` is included under `OQ-RES-01`.
