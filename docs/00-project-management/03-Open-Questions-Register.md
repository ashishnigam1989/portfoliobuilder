# Open Questions Register

**Project:** Portfolio Builder (`ashishnigam1989/portfoliobuilder`)  
**Last Updated:** 2026-12-20  
**Governance Rule:** Any item marked `Open` requires an explicit decision from the Engineering Lead before code, database migrations, or irreversible design commitments depend on it. Agents and contributors must **never** silently guess or hardcode answers to `Open` questions.  
**Phase 2 Traceability:** Detailed Phase 2 requirement seams, impact analysis, and recommended options for Engineering Lead review are mapped in [`docs/02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md`](../02-product-requirements/05-Non-Functional-Requirements-and-Traceability.md#3-open-questions-impact-analysis-and-phase-gate-decision-guide).  
**Phase 4 Schema Seams:** Non-destructive physical PostgreSQL schema seams keeping all unresolved `Open` items configurable without table rewrites are mapped in [`docs/04-database-design/01-Domain-ERD-and-Schema-Architecture.md`](../04-database-design/01-Domain-ERD-and-Schema-Architecture.md#5-configurable-schema-seams-for-open-questions-zero-silent-closures).  
**Phase 5 API Seams:** Runtime-configurable `/api/v1` endpoint, policy, and payload seams preserving previously registered `Open` items without breaking contract changes are mapped in [`docs/05-api-design/06-Endpoint-Catalog-and-Traceability-Matrix.md`](../05-api-design/06-Endpoint-Catalog-and-Traceability-Matrix.md#4-configurable-api-seams-for-unresolved-open-questions-zero-silent-closures).  
**Phase 6 UX Seams:** Screen, token, and component seams for every `Open` item, including new `OQ-UX-01`..`OQ-UX-04`, are mapped in [`docs/06-ui-ux/02-Design-System-Tokens-and-Accessible-Components.md`](../06-ui-ux/02-Design-System-Tokens-and-Accessible-Components.md#2-open-ux-questions-zero-silent-closures) and [`docs/06-ui-ux/07-Screen-to-Endpoint-Traceability.md`](../06-ui-ux/07-Screen-to-Endpoint-Traceability.md#6-open-question-seams-preserved-by-the-ui).  
**Phase 7 Planning Seams:** Milestone, package, test, and workflow seams that keep every `Open` item configurable are mapped in [`docs/07-development-planning/06-Traceability-Matrix.md`](../07-development-planning/06-Traceability-Matrix.md#4-open-questions-carried-forward). Phase 7 changes no status in this register.

---

## Status Legend

| Status | Meaning |
|---|---|
| `Open` | Unresolved; requires Engineering Lead / Product sign-off at or before the target phase gate. |
| `Confirmed` | Formally answered and recorded in ADRs or approved phase specs. |
| `Superseded by ADR-002 (Greenfield)` | Legacy-CMS question rendered obsolete by the 2026-12-19 greenfield baseline decision (`ADR-002`). |

---

## 23.1 Product Scope & Positioning (`OQ-PROD`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-PROD-01` | What is the final public brand/product name and primary production domain (for example, `portfoliobuilder.com` or an alternative brand domain)? | Phase 2 / 3 | `Open` | Impacts URL examples, emails, and subdomain routing config. Parameterized via `{platform-domain}` in `FR-PUB-02`, `FR-PUB-03` (`DOC-P2-01`, `DOC-P2-04`). |
| `OQ-PROD-02` | Which exact capabilities belong strictly in B2C MVP vs Phase-2+ fast-follow releases (for example, custom domains in MVP vs fast-follow, B2B admin portal in MVP vs post-MVP)? | Phase 2 | `Open` | Core architecture supports all confirmed concepts; proposed release phasing mapped in `DOC-P2-05` Sec. 2 (`FR-PUB-04`, `FR-ORG-01..04`). |
| `OQ-PROD-03` | Should public user discovery / directory search of published profiles or portfolios exist, or are published URLs strictly direct-link / search-engine indexed per user opt-in? | Phase 2 | `Open` | Impacts SEO controls, privacy settings, and indexing rules. Per-portfolio `index`/`noindex` modeled in `FR-PORT-04`, `NFR-SEO-01` (`DOC-P2-01`, `DOC-P2-05`). |
| `OQ-PROD-04` | Which locales, languages, and regional formatting conventions (dates, phone numbers, currencies) are required at launch vs post-MVP? | Phase 2 | `Open` | Impacts profile schema validation and template rendering. UTF-8 and ISO `YYYY-MM` date readiness specified in `DOC-P2-04` Sec. 2 and `NFR-A11Y-02`. |

---

## 23.2 Account, Identity & Workspace Cardinality (`OQ-WS`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-WS-01` | Which authentication methods are required for MVP (email + password, magic link, Google OAuth, GitHub OAuth, LinkedIn OAuth, SSO/SAML for B2B)? | Phase 2 / 3 | `Open` | Impacts `Identity` module and external OAuth setup. Pluggable auth factor seam specified in `FR-IDN-01`, `FR-IDN-02`, `UJ-01`, modeled in `user_credentials` + `oauth_accounts` (`DOC-P4-02` Sec. 2), and exposed via `/api/v1/auth/oauth/{provider}/*` (`DOC-P5-02` Sec. 3.3). |
| `OQ-WS-02` | Can an individual B2C user create multiple personal workspaces, or is each B2C user restricted to one personal workspace (while optionally joining B2B org workspaces)? | Phase 2 / 4 | `Open` | Impacts workspace switcher UX and schema constraints. Scoped behind policy seam in `FR-WS-01`, `FR-WS-02` (`DOC-P2-01`), `1:N` `workspaces.owner_user_id` FK (`DOC-P4-01` Sec. 5, `DOC-P4-02` Sec. 3.1), and `POST /api/v1/workspaces` (`DOC-P5-02` Sec. 4.1). |
| `OQ-WS-03` | Does a single `Workspace` contain exactly one `Professional Profile` (1:1) or multiple `Professional Profiles` (1:N, for example in B2B or agency scenarios)? | Phase 2 / 4 | `Open` | Critical foreign-key cardinality decision before Phase 4 DB design. Traced in `FR-WS-01`, `FR-PROF-01`, `DOC-P2-04` Sec. 2; modeled via partial `UNIQUE (workspace_id) WHERE is_primary = TRUE` on `professional_profiles` (`DOC-P4-02` Sec. 4.1) and `/profile` + `/profiles` endpoints (`DOC-P5-03` Sec. 1.1). |
| `OQ-WS-04` | Can an individual workspace invite collaborators/reviewers (for example mentors, career coaches, or editors), and with what permissions? | Phase 2 | `Open` | Impacts `WorkspaceMembers` role taxonomy. `WS_EDITOR` and `WS_REVIEWER` modeled conditionally in `FR-AUTHZ-03`, `DOC-P2-03`, `UJ-09`, `workspace_memberships`, `workspace_invitations`, `cms_review_comments` (`DOC-P4-02` Sec. 3.2-3.3, 5.3), and `/invitations` + `/review-comments` APIs (`DOC-P5-02` Sec. 4.2-4.3). |

---

## 23.3 Legacy Intern CMS Technical Discovery (`OQ-CMS`)

On 2026-12-19, Engineering Lead Ashish Nigam confirmed (`ADR-002`) that Portfolio Builder starts greenfield in `ashishnigam1989/portfoliobuilder` without importing the legacy intern CMS. All Section 23.3 legacy-CMS audit questions are preserved below for historical traceability and marked superseded.

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-CMS-01` | What frontend, backend, and database stack does the existing intern CMS use? | Phase 1 | `Superseded by ADR-002 (Greenfield)` | Legacy intern CMS skipped; greenfield baseline established in `ashishnigam1989/portfoliobuilder`. |
| `OQ-CMS-02` | Which existing CMS modules, auth mechanisms, or database tables are reusable vs replaceable? | Phase 1 | `Superseded by ADR-002 (Greenfield)` | Zero legacy code imported; see `docs/01-existing-system-analysis/01-Greenfield-Baseline-Record.md`. |
| `OQ-CMS-03` | How does the legacy CMS currently store, render, and publish templates and user content? | Phase 1 | `Superseded by ADR-002 (Greenfield)` | Template and publishing engines will be designed cleanly in Phases 3-5. |
| `OQ-CMS-04` | Does any legacy user data exist that requires migration into the new platform? | Phase 1 | `Superseded by ADR-002 (Greenfield)` | Confirmed greenfield start with no legacy data migration dependency. |

---

## 23.4 Template System (`OQ-TPL`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-TPL-01` | How many starter templates and which persona categories (developer, designer, student, fresher, consultant, freelancer, business owner, general) must ship in MVP? | Phase 2 / 6 | `Open` | Guides Phase 6 UI/UX and template token scope. Persona categories defined in `FR-TPL-01`, `DOC-P2-04` Sec. 3.1. Phase 6 renders the catalog and does not set a count (`DOC-P6-02` Sec. 4, `DOC-P6-05` Sec. 2). |
| `OQ-TPL-02` | How are templates authored and packaged internally (structured JSON/schema + first-party component renderers vs sandboxed custom HTML/CSS templates)? | Phase 3 | `Open` | Security and rendering performance depend on avoiding untrusted script execution (`FR-TPL-02`, `NFR-SEC-04`). |
| `OQ-TPL-03` | What level of visual customization is exposed to end users (curated color/font presets vs granular spacing/section/custom CSS controls)? | Phase 2 / 6 | `Open` | Balances brand flexibility against visual quality guarantees. Token contract modeled in `FR-TPL-02`, `DOC-P2-04` Sec. 3.1. Phase 6 theme UI edits only `ThemeTokensPayloadV1` fields present on the template schema (`DOC-P6-02` Sec. 4). |
| `OQ-TPL-04` | When a template receives a minor bugfix vs a breaking layout update, are published portfolios auto-upgraded on minor versions or strictly pinned until user republish? | Phase 3 / 4 | `Open` | Impacts `TemplateVersions` and `PublishedVersions` schema (`FR-TPL-03`, `FR-ADM-01`); both `template_id` and immutable `template_version_id` (`semver`) stored in `portfolios` and `published_versions` (`DOC-P4-02` Sec. 5.2, 6.1, 6.3). |

---

## 23.5 Professional Profile Model (`OQ-PROF`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-PROF-01` | What is the exact canonical field list, required vs optional rules, and validation constraints for each profile entity (`Experience`, `Education`, `Skill`, `Project`, `Certification`, `Achievement`, custom sections)? | Phase 2 / 4 | `Open` | Proposed complete cross-industry field taxonomy documented in `DOC-P2-04` Sec. 2 (`FR-PROF-01`, `FR-PROF-02`) and normalized across `19` `profile_*` tables in `DOC-P4-02` Sec. 4. |
| `OQ-PROF-02` | Should users be able to import initial profile data from an existing resume PDF/DOCX upload or structured import, and if so, does imported text go through a user review step before saving? | Phase 2 | `Open` | Staged user-reviewed import workflow specified in `FR-PROF-04` and `UJ-02` (`DOC-P2-01`, `DOC-P2-02`) and backed by `profile_import_stagings` (`DOC-P4-02` Sec. 4.8). |
| `OQ-PROF-03` | How should portfolio-specific or resume-specific text overrides relate to canonical `Professional Profile` fields (linked reference + presentation override vs prompt to update canonical profile)? | Phase 2 / 4 | `Open` | Non-destructive override precedence and "Promote to Canonical" contract proposed in `FR-PROF-05`, `DOC-P2-04` Sec. 1.2, and `portfolio_copy_overrides` / `resume_copy_overrides` (`DOC-P4-02` Sec. 6.2, 7.2; `DOC-P4-04` Sec. 3.3). |
| `OQ-PROF-04` | Are rich-text fields stored as structured blocks (for example JSON AST / Markdown subset) or sanitized HTML? | Phase 3 / 4 | `Open` | Impacts cross-rendering into both web portfolios and PDF/DOCX resumes (`FR-CMS-02`, `NFR-SEC-04`); constrained XSS-safe `RichTextDocV1` `JSONB` AST specified in `DOC-P4-04` Sec. 3.1. |

---

## 23.6 Resume Presentation & Export Formats (`OQ-RES`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-RES-01` | Which resume export/output formats are required in MVP (ATS-friendly PDF, DOCX, shareable hosted web resume URL, or multiple)? | Phase 2 / 3 | `Open` | Impacts server-side document generation stack in Phase 3 (`FR-RES-04`, `UJ-06`); `resume_export_artifacts.export_format` supports `PDF` and `DOCX` (`DOC-P4-02` Sec. 7.2). |
| `OQ-RES-02` | How many distinct resume templates/layouts are required in MVP, and what page-fitting / ATS-compatibility rules apply? | Phase 2 / 6 | `Open` | ATS structural integrity rules specified in `FR-RES-02` and `DOC-P2-04` Sec. 4.1. Phase 6 layout picker renders `template_kind = RESUME` rows and does not set a count (`DOC-P6-06` Sec. 2). |
| `OQ-RES-03` | Are saved `ResumeVersions` immutable snapshots of selected profile data at save time, live-linked views of current profile data, or user-selectable per version? | Phase 2 / 4 | `Open` | Immutable historical snapshot baseline proposed in `FR-RES-03`, `DOC-P2-04` Sec. 4.1, and `resume_versions` (`ResumeSnapshotV1`, `DOC-P4-02` Sec. 7.2, `DOC-P4-04` Sec. 3.5). |
| `OQ-RES-04` | Is AI job-description tailoring (pasting a target job description to suggest bullet prioritization/phrasing without fabricating skills) in MVP or post-MVP (`Future`)? | Phase 2 | `Open` | Grounded anti-fabrication tailoring contract modeled conditionally in `FR-AI-04`, `UJ-06`, and `DOC-P2-04` Sec. 5.1. |

---

## 23.7 AI Provider, Models, Prompts & Quotas (`OQ-AI`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-AI-01` | Which external LLM/AI provider(s) and model tiers will back the provider-agnostic `AI` interface initially (for example OpenAI, Anthropic, Google Gemini, Azure OpenAI, AWS Bedrock)? | Phase 3 | `Confirmed` | Confirmed on 2026-12-19 (`ADR-010`, `DOC-P3-05`): Provider-agnostic `AIGatewayPort` in FastAPI `AI` module backed by `OpenAI` primary adapter + `Anthropic` circuit-breaker fallback adapter (`ADR-005`, `FR-AI-01`). |
| `OQ-AI-02` | Which exact fields and workflows support AI assistance in MVP (bio/headline rewrite, experience bullet improvement, project summary polish, skill extraction, grammar/tone tuning)? | Phase 2 | `Open` | Proposed day-one capability catalog (`Headline`, `Summary`, `Experience`, `Project`) specified in `FR-AI-01` and `DOC-P2-04` Sec. 5.1. |
| `OQ-AI-03` | What per-user / per-workspace rate limits, token budgets, and abuse safeguards apply on free vs paid vs B2B tiers? | Phase 2 / 3 | `Open` | Quota enforcement and `AIUsage` metering hooks specified in `FR-AI-05`, `FR-BILL-01`, `NFR-OBS-01`. |
| `OQ-AI-04` | How long are pending/rejected/approved `AISuggestions` and prompt/response metadata retained for auditability vs privacy minimization? | Phase 3 / 4 | `Open` | Coordinates `AISuggestion` state machine (`FR-AI-02`, `DOC-P2-04` Sec. 5.2) with privacy rules (`OQ-OPS-02`, `NFR-PRIV-01..03`); configurable `ai_suggestions.expires_at` and retention schedule defined in `DOC-P4-02` Sec. 8.2 and `DOC-P4-06` Sec. 3. |

---

## 23.8 Publishing, Domains & Snapshots (`OQ-PUB`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-PUB-01` | Can a single workspace/profile publish multiple concurrent portfolios on different URLs/domains, or one live portfolio in MVP with multi-portfolio gated by plan/phase? | Phase 2 | `Open` | 1:N portfolio model preserved behind entitlement policy seam in `FR-PORT-01`, `FR-BILL-01`, and `portfolios` + `plan_entitlements` (`DOC-P4-02` Sec. 6.1, 10.1). |
| `OQ-PUB-02` | What username/slug rules apply for `platform.com/{username}` and `{username}.platform.com` (character rules, cooldown/redirects on rename, reserved words list)? | Phase 2 / 5 | `Open` | Reserved system paths/subdomains and handle consistency rules specified in `FR-PUB-02`, `FR-PUB-03`, `DOC-P2-04` Sec. 3.3, `slug_reservations` (`COOLDOWN_REDIRECT`), `system_reserved_handles` (`DOC-P4-02` Sec. 6.4, 11.2; `DOC-P4-06` Sec. 4), and `/slugs/*` + `/public/portfolios/resolve` (`DOC-P5-04` Sec. 1-2). |
| `OQ-PUB-03` | When a user edits canonical `Professional Profile` data, do already-published portfolios stay pinned to the last published snapshot until explicit `Republish`? | Phase 2 / 4 | `Open` | Explicit `PublishedVersion` snapshot isolation baseline defined in `INV-05`, `FR-PUB-01`, `UJ-05`, and immutable `published_versions` (`PublishedPortfolioSnapshotV1`, `DOC-P4-02` Sec. 6.3, `DOC-P4-04` Sec. 3.4). |
| `OQ-PUB-04` | For custom domains (`www.username.com` and apex `username.com`), which TLS/edge strategy will handle automated certificate issuance, renewal, and host routing? | Phase 3 / 12 | `Open` | AWS `CloudFront` + `ALB` + `ACM` foundation confirmed (`ADR-009`); concrete two-tier custom-domain TLS quota strategy and DNS challenge flow specified in `DOC-P3-04` and persisted in `custom_domains` (`tls_tier`, `domain_role`, `DOC-P4-02` Sec. 6.5). |
| `OQ-PUB-05` | Are password-protected or unlisted/token-shared portfolios and resumes supported in addition to strictly `Draft (Private)` and `Published (Public)`? | Phase 2 | `Open` | Server-verified restricted sharing seam specified in `FR-PUB-05`, `DOC-P2-03` (`SHARED_LINK_VIEWER`), and `shared_access_links` (`DOC-P4-02` Sec. 6.5). |

---

## 23.9 B2B Organization Model (`OQ-B2B`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-B2B-01` | When a college, university, or company onboards a user, does the user retain lifelong personal ownership of their `Professional Profile` after graduating or leaving the organization? | Phase 2 / 4 | `Open` | Personal profile portability and org boundary modeled in `FR-ORG-03`, `UJ-08`, `DOC-P2-03` Sec. 4.2, and detachable `cohort_placements` (`detached_at` leaving personal `workspaces` intact, `DOC-P4-02` Sec. 3.8, `DOC-P4-06` Sec. 5.3). |
| `OQ-B2B-02` | What capabilities do `Organization Administrators` have (bulk CSV/SSO invite, cohort grouping, template branding, aggregate completion analytics, portfolio review/approval gates)? | Phase 2 | `Open` | `ORG_ADMIN` and `ORG_REVIEWER` boundaries specified in `FR-ORG-02`, `FR-ORG-04`, `DOC-P2-03` Sec. 2.2 & 3. |
| `OQ-B2B-03` | Can B2B organizations enforce custom institutional domains/subdomains (for example `portfolios.college.edu/student`) or co-branded templates? | Phase 2 / 3 | `Open` | Scoped in `FR-ORG-03`, `DOC-P2-03` Sec. 3, and `DOC-P2-05` Sec. 2. |
| `OQ-B2B-04` | Is B2B organizational onboarding included in initial launch or scheduled immediately post-B2C MVP while preserving B2B-ready workspace/org data structures in Phase 4? | Phase 2 | `Open` | MVP tenancy foundation (`FR-ORG-01`) + `Phase-Next` B2B portal phasing proposed in `DOC-P2-05` Sec. 2. |

---

## 23.10 Billing, Plans & Payment Gateway (`OQ-BILL`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-BILL-01` | What are the exact free vs paid B2C plan tiers and feature entitlements (number of portfolios/resumes, custom domains, premium templates, AI monthly credits, watermark removal)? | Phase 2 | `Open` | **Do not implement commercial paywalls before approval.** Isolated behind declarative `EntitlementServicePort` seam (`FR-BILL-01`, `DOC-P3-05`) and data-driven `billing_plans` + `plan_entitlements` rows (`DOC-P4-02` Sec. 10.1, requiring zero DDL changes when closed). |
| `OQ-BILL-02` | How is B2B priced and billed (per-active-seat subscription, annual cohort package, invoice/PO billing vs self-serve card/UPI checkout)? | Phase 2 | `Open` | Impacts `Billing` commercial plans (`FR-BILL-01`, `FR-BILL-02`); kept strictly `Open` behind `EntitlementServicePort` and data-driven `plan_entitlements` (`DOC-P4-02` Sec. 10.1). |
| `OQ-BILL-03` | Which payment gateway(s) and currencies must be supported (for example Razorpay for India + Stripe for global, GST/tax invoicing requirements)? | Phase 3 / 5 | `Confirmed` | Confirmed on 2026-12-19 (`ADR-011`, `DOC-P3-05`, `DOC-P5-05` Sec. 3): Provider-agnostic dual `PaymentGatewayPort` with `Razorpay` adapter (India UPI/cards/GST) + `Stripe` adapter (global SaaS subscriptions & B2B invoicing) and raw-body HMAC webhooks (`/api/v1/webhooks/razorpay`, `/api/v1/webhooks/stripe`); commercial pricing remains `Open` in `OQ-BILL-01..02`. |

---

## 23.11 Technology Stack & Cloud Infrastructure (`OQ-TECH`)

| ID | Question | Target Phase | Status | Notes & Phase 2/3 Traceability |
|---|---|---|---|---|
| `OQ-TECH-01` | Which primary backend language/framework and frontend framework will power the modular monolith (for example Next.js/TypeScript full-stack vs React/Next.js + ASP.NET Core vs alternative)? | Phase 3 | `Confirmed` | Confirmed on 2026-12-19 (`ADR-007`, `DOC-P3-01..02`): `Next.js` (TypeScript, App Router) frontend + `Python FastAPI` 16-module monolith backend over typed OpenAPI 3.1 contracts (zero direct DB access from Next.js). Code scaffolding remains gated until Phase 8. |
| `OQ-TECH-02` | Which primary relational database engine (for example PostgreSQL vs SQL Server) and ORM/query layer will be used? | Phase 3 | `Confirmed` | Confirmed on 2026-12-19 (`ADR-008`, `DOC-P3-01..03`): `PostgreSQL 16+` (`Amazon RDS`) + `SQLAlchemy 2.0` async (`asyncpg`) + `Alembic` migrations unifying schema and domain ownership in Python. |
| `OQ-TECH-03` | Which caching, rate-limiting, and background job mechanism will be used (for example Redis + worker queue vs database-backed queue)? | Phase 3 | `Confirmed` | Confirmed on 2026-12-19 (`ADR-008`, `DOC-P3-01..02`): `Redis 7+` (`Amazon ElastiCache`) for caching, sliding-window rate limits, and queues + Python `ARQ` async worker & cron scheduler from the same monolith codebase. |
| `OQ-TECH-04` | Which cloud provider, compute runtime, object storage, and CDN/edge network will host staging and production environments? | Phase 3 / 12 | `Confirmed` | Confirmed on 2026-12-19 (`ADR-009`, `DOC-P3-04,06`): `AWS` native (`ECS Fargate` for `web`/`api`/`worker`, `RDS PostgreSQL`, `ElastiCache Redis`, `S3` presigned URLs, `CloudFront` + `ALB` + `ACM` + custom-domain TLS quota strategy). |
| `OQ-TECH-05` | Which transactional email provider will handle verification, password reset, org invitations, and domain alerts? | Phase 3 / 5 | `Open` | Abstracted behind `EmailDeliveryPort` (`Amazon SES` `Proposed` in `DOC-P3-01`, decoupled from `/api/v1/auth/*` and `/invitations` HTTP contracts in `DOC-P5-02`, `DOC-P5-06` Sec. 4) awaiting Engineering Lead confirmation before Phase 8 wiring. |
| `OQ-TECH-06` | Which observability stack (logs, metrics, traces, error tracking) will be standardized across environments? | Phase 3 / 8 | `Open` | Vendor-neutral `OpenTelemetry` + redacted structured JSON logging + `Amazon CloudWatch` baseline specified in `DOC-P3-06` (`NFR-OBS-01`); optional external APM/Sentry tooling remains `Open` for Phase 3/8 confirmation. |

---

## 23.12 Operations, Privacy & Compliance (`OQ-OPS`)

| ID | Question | Target Phase | Status | Notes & Phase 2 Traceability |
|---|---|---|---|---|
| `OQ-OPS-01` | Which data protection and privacy regulations govern initial launch markets (for example India DPDP Act, GDPR, CCPA, FERPA considerations for educational institutions)? | Phase 2 / 3 | `Open` | Impacts consent capture, portability (`FR-WS-03`, `NFR-PRIV-02`), and erasure (`NFR-PRIV-03`). |
| `OQ-OPS-02` | What are the exact account deletion, workspace archival, published-URL takedown, and AI log retention SLAs when a user requests data erasure? | Phase 2 / 4 | `Open` | Cascade requirements modeled in `FR-IDN-04`, `FR-WS-03`, `FR-MED-02`, `NFR-PRIV-03`, and two-phase GDPR/DPDP erasure & retention schedule in `DOC-P4-06` Sec. 3 & 5.2. |
| `OQ-OPS-03` | What abuse-prevention and content-moderation controls are required on public portfolios (spam/phishing reporting, prohibited content takedown, automated link scanning)? | Phase 2 / 12 | `Open` | Emergency URL suspension and audited moderation workflow specified in `FR-ADM-02`, `UJ-10`, and `moderation_cases` (`DOC-P4-02` Sec. 11.2). |
| `OQ-OPS-04` | What target RTO (Recovery Time Objective), RPO (Recovery Point Objective), and uptime SLO apply for public portfolio serving vs authoring dashboard? | Phase 3 / 12 | `Open` | Proposed baseline SLOs (`99.9%` public / `99.5%` studio, `RPO <= 1h`, `RTO <= 4h`) documented in `NFR-REL-02..03` for confirmation. |

---

## 23.13 UI/UX Design System (`OQ-UX`)

Phase 6 adds these questions. Each stays `Open`. Screen and token seams are in `DOC-P6-02` Sec. 2 and `DOC-P6-07` Sec. 6. Closing one of them does not require a schema migration or an `/api/v1` break.

| ID | Question | Target Phase | Status | Notes & Phase 6 Traceability |
|---|---|---|---|---|
| `OQ-UX-01` | What is the locked studio and marketing visual brand (wordmark, accent color, and type pairing) after the product name is confirmed? | Phase 6 | `Open` | Depends on `OQ-PROD-01`. Phase 6 names semantic studio tokens and contrast floors only (`DOC-P6-02` Sec. 3). Sample colors are non-normative. |
| `OQ-UX-02` | Which accessible headless component library will bind the Phase 6 behavior contracts in Phase 8 (for example React Aria, Radix, or Base UI)? | Phase 6 / 8 | `Open` | Keyboard, name, role, and focus behavior are specified in `DOC-P6-02` Sec. 6. The library binding is not selected. |
| `OQ-UX-03` | What default studio color mode (`LIGHT`, `DARK`, or `SYSTEM`) and density (`COMFORTABLE` or `COMPACT`) apply to a first-run user? | Phase 6 | `Open` | Both modes and both densities are user-selectable (`DOC-P6-02` Sec. 3). Public portfolio `color_mode` stays on `ThemeTokensPayloadV1` and is independent of this default. |
| `OQ-UX-04` | Which decorative motion and illustration treatments ship on public templates beyond the WCAG reduced-motion floor? | Phase 6 | `Open` | `prefers-reduced-motion` support is required (`NFR-A11Y-01`, `DOC-P6-02` Sec. 7). Decorative motion remains unset. |
