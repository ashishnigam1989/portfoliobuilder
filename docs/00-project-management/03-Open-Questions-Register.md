# Open Questions Register

**Project:** Portfolio Builder (`ashishnigam1989/portfoliobuilder`)  
**Last Updated:** 2026-12-19  
**Governance Rule:** Any item marked `Open` requires an explicit decision from the Engineering Lead before code, database migrations, or irreversible design commitments depend on it. Agents and contributors must **never** silently guess or hardcode answers to `Open` questions.

---

## Status Legend

| Status | Meaning |
|---|---|
| `Open` | Unresolved; requires Engineering Lead / Product sign-off at or before the target phase gate. |
| `Confirmed` | Formally answered and recorded in ADRs or approved phase specs. |
| `Superseded by ADR-002 (Greenfield)` | Legacy-CMS question rendered obsolete by the 2026-12-19 greenfield baseline decision (`ADR-002`). |

---

## 23.1 Product Scope & Positioning (`OQ-PROD`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-PROD-01` | What is the final public brand/product name and primary production domain (for example, `portfoliobuilder.com` or an alternative brand domain)? | Phase 2 / 3 | `Open` | Impacts URL examples, emails, and subdomain routing config. |
| `OQ-PROD-02` | Which exact capabilities belong strictly in B2C MVP vs Phase-2+ fast-follow releases (for example, custom domains in MVP vs fast-follow, B2B admin portal in MVP vs post-MVP)? | Phase 2 | `Open` | Core architecture will support all confirmed concepts, while UI/workflow rollout is phased. |
| `OQ-PROD-03` | Should public user discovery / directory search of published profiles or portfolios exist, or are published URLs strictly direct-link / search-engine indexed per user opt-in? | Phase 2 | `Open` | Impacts SEO controls, privacy settings, and indexing rules. |
| `OQ-PROD-04` | Which locales, languages, and regional formatting conventions (dates, phone numbers, currencies) are required at launch vs post-MVP? | Phase 2 | `Open` | Impacts profile schema validation and template rendering. |

---

## 23.2 Account, Identity & Workspace Cardinality (`OQ-WS`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-WS-01` | Which authentication methods are required for MVP (email + password, magic link, Google OAuth, GitHub OAuth, LinkedIn OAuth, SSO/SAML for B2B)? | Phase 2 / 3 | `Open` | Impacts `Identity` module and external OAuth setup. |
| `OQ-WS-02` | Can an individual B2C user create multiple personal workspaces, or is each B2C user restricted to one personal workspace (while optionally joining B2B org workspaces)? | Phase 2 / 4 | `Open` | Impacts workspace switcher UX and schema constraints. |
| `OQ-WS-03` | Does a single `Workspace` contain exactly one `Professional Profile` (1:1) or multiple `Professional Profiles` (1:N, for example in B2B or agency scenarios)? | Phase 2 / 4 | `Open` | Critical foreign-key cardinality decision before Phase 4 DB design. |
| `OQ-WS-04` | Can an individual workspace invite collaborators/reviewers (for example mentors, career coaches, or editors), and with what permissions? | Phase 2 | `Open` | Impacts `WorkspaceMembers` role taxonomy. |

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

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-TPL-01` | How many starter templates and which persona categories (developer, designer, student, fresher, consultant, freelancer, business owner, general) must ship in MVP? | Phase 2 / 6 | `Open` | Guides Phase 6 UI/UX and template token scope. |
| `OQ-TPL-02` | How are templates authored and packaged internally (structured JSON/schema + first-party component renderers vs sandboxed custom HTML/CSS templates)? | Phase 3 | `Open` | Security and rendering performance depend on avoiding untrusted script execution. |
| `OQ-TPL-03` | What level of visual customization is exposed to end users (curated color/font presets vs granular spacing/section/custom CSS controls)? | Phase 2 / 6 | `Open` | Balances brand flexibility against visual quality guarantees. |
| `OQ-TPL-04` | When a template receives a minor bugfix vs a breaking layout update, are published portfolios auto-upgraded on minor versions or strictly pinned until user republish? | Phase 3 / 4 | `Open` | Impacts `TemplateVersions` and `PublishedVersions` schema. |

---

## 23.5 Professional Profile Model (`OQ-PROF`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-PROF-01` | What is the exact canonical field list, required vs optional rules, and validation constraints for each profile entity (`Experience`, `Education`, `Skill`, `Project`, `Certification`, `Achievement`, custom sections)? | Phase 2 / 4 | `Open` | Needed for Phase 2 PRD and Phase 4 DB schema. |
| `OQ-PROF-02` | Should users be able to import initial profile data from an existing resume PDF/DOCX upload or structured import, and if so, does imported text go through a user review step before saving? | Phase 2 | `Open` | High-value onboarding accelerator; must respect user approval rules. |
| `OQ-PROF-03` | How should portfolio-specific or resume-specific text overrides relate to canonical `Professional Profile` fields (linked reference + presentation override vs prompt to update canonical profile)? | Phase 2 / 4 | `Open` | Core UX and data modeling detail under `ADR-004`. |
| `OQ-PROF-04` | Are rich-text fields stored as structured blocks (for example JSON AST / Markdown subset) or sanitized HTML? | Phase 3 / 4 | `Open` | Impacts cross-rendering into both web portfolios and PDF/DOCX resumes. |

---

## 23.6 Resume Presentation & Export Formats (`OQ-RES`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-RES-01` | Which resume export/output formats are required in MVP (ATS-friendly PDF, DOCX, shareable hosted web resume URL, or multiple)? | Phase 2 / 3 | `Open` | Impacts server-side document generation stack in Phase 3. |
| `OQ-RES-02` | How many distinct resume templates/layouts are required in MVP, and what page-fitting / ATS-compatibility rules apply? | Phase 2 / 6 | `Open` | Guides `Resume` rendering engine design. |
| `OQ-RES-03` | Are saved `ResumeVersions` immutable snapshots of selected profile data at save time, live-linked views of current profile data, or user-selectable per version? | Phase 2 / 4 | `Open` | Critical for historical job-application tracking. |
| `OQ-RES-04` | Is AI job-description tailoring (pasting a target job description to suggest bullet prioritization/phrasing without fabricating skills) in MVP or post-MVP (`Future`)? | Phase 2 | `Open` | Must enforce `ADR-005` anti-fabrication and user approval if included. |

---

## 23.7 AI Provider, Models, Prompts & Quotas (`OQ-AI`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-AI-01` | Which external LLM/AI provider(s) and model tiers will back the provider-agnostic `AI` interface initially (for example OpenAI, Anthropic, Google Gemini, Azure OpenAI, AWS Bedrock)? | Phase 3 | `Open` | Adapter contract remains provider-agnostic per `ADR-005`. |
| `OQ-AI-02` | Which exact fields and workflows support AI assistance in MVP (bio/headline rewrite, experience bullet improvement, project summary polish, skill extraction, grammar/tone tuning)? | Phase 2 | `Open` | Defines MVP AI endpoint and UI surface. |
| `OQ-AI-03` | What per-user / per-workspace rate limits, token budgets, and abuse safeguards apply on free vs paid vs B2B tiers? | Phase 2 / 3 | `Open` | Prevents runaway inference cost. |
| `OQ-AI-04` | How long are pending/rejected/approved `AISuggestions` and prompt/response metadata retained for auditability vs privacy minimization? | Phase 3 / 4 | `Open` | Coordinates `AI` module schema with privacy rules (`OQ-OPS-02`). |

---

## 23.8 Publishing, Domains & Snapshots (`OQ-PUB`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-PUB-01` | Can a single workspace/profile publish multiple concurrent portfolios on different URLs/domains, or one live portfolio in MVP with multi-portfolio gated by plan/phase? | Phase 2 | `Open` | Schema should support 1:N portfolios cleanly even if MVP UI/plan caps count. |
| `OQ-PUB-02` | What username/slug rules apply for `platform.com/{username}` and `{username}.platform.com` (character rules, cooldown/redirects on rename, reserved words list)? | Phase 2 / 5 | `Open` | Prevents broken links and namespace squatting. |
| `OQ-PUB-03` | When a user edits canonical `Professional Profile` data, do already-published portfolios stay pinned to the last published snapshot until explicit `Republish`? | Phase 2 / 4 | `Open` | `ADR-006` favors explicit published snapshots; confirm UX expectation. |
| `OQ-PUB-04` | For custom domains (`www.username.com` and apex `username.com`), which TLS/edge strategy will handle automated certificate issuance, renewal, and host routing? | Phase 3 / 12 | `Open` | Key infrastructure decision (for example Cloudflare for SaaS, Caddy/Let's Encrypt, AWS/Vercel/managed ingress). |
| `OQ-PUB-05` | Are password-protected or unlisted/token-shared portfolios and resumes supported in addition to strictly `Draft (Private)` and `Published (Public)`? | Phase 2 | `Open` | Useful for job applicants sharing work samples privately with recruiters. |

---

## 23.9 B2B Organization Model (`OQ-B2B`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-B2B-01` | When a college, university, or company onboards a user, does the user retain lifelong personal ownership of their `Professional Profile` after graduating or leaving the organization? | Phase 2 / 4 | `Open` | Essential trust, privacy, and workspace/account portability question. |
| `OQ-B2B-02` | What capabilities do `Organization Administrators` have (bulk CSV/SSO invite, cohort grouping, template branding, aggregate completion analytics, portfolio review/approval gates)? | Phase 2 | `Open` | Defines `Organization` module boundaries. |
| `OQ-B2B-03` | Can B2B organizations enforce custom institutional domains/subdomains (for example `portfolios.college.edu/student`) or co-branded templates? | Phase 2 / 3 | `Open` | Impacts domain routing and template theming. |
| `OQ-B2B-04` | Is B2B organizational onboarding included in initial launch or scheduled immediately post-B2C MVP while preserving B2B-ready workspace/org data structures in Phase 4? | Phase 2 | `Open` | Clarifies Phase 9 milestone sequencing. |

---

## 23.10 Billing, Plans & Payment Gateway (`OQ-BILL`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-BILL-01` | What are the exact free vs paid B2C plan tiers and feature entitlements (number of portfolios/resumes, custom domains, premium templates, AI monthly credits, watermark removal)? | Phase 2 | `Open` | **Do not implement billing gates before approval.** |
| `OQ-BILL-02` | How is B2B priced and billed (per-active-seat subscription, annual cohort package, invoice/PO billing vs self-serve card/UPI checkout)? | Phase 2 | `Open` | Impacts `Billing` module design. |
| `OQ-BILL-03` | Which payment gateway(s) and currencies must be supported (for example Razorpay for India + Stripe for global, GST/tax invoicing requirements)? | Phase 3 / 5 | `Open` | Prior mention of Razorpay was illustrative only, not yet confirmed. |

---

## 23.11 Technology Stack & Cloud Infrastructure (`OQ-TECH`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-TECH-01` | Which primary backend language/framework and frontend framework will power the modular monolith (for example Next.js/TypeScript full-stack vs React/Next.js + ASP.NET Core vs alternative)? | Phase 3 | `Open` | **Must be resolved in Phase 3 before any `src/` scaffolding.** |
| `OQ-TECH-02` | Which primary relational database engine (for example PostgreSQL vs SQL Server) and ORM/query layer will be used? | Phase 3 | `Open` | Governs Phase 4 physical schema types, JSONB usage, and indexing. |
| `OQ-TECH-03` | Which caching, rate-limiting, and background job mechanism will be used (for example Redis + worker queue vs database-backed queue)? | Phase 3 | `Open` | Needed for async PDF/DOCX exports, DNS verification polling, and AI metering. |
| `OQ-TECH-04` | Which cloud provider, compute runtime, object storage, and CDN/edge network will host staging and production environments? | Phase 3 / 12 | `Open` | Governs `infrastructure/` IaC and operational cost profile. |
| `OQ-TECH-05` | Which transactional email provider will handle verification, password reset, org invitations, and domain alerts? | Phase 3 / 5 | `Open` | Needed for `Identity`, `Organization`, and `Publishing` notifications. |
| `OQ-TECH-06` | Which observability stack (logs, metrics, traces, error tracking) will be standardized across environments? | Phase 3 / 8 | `Open` | Supports Phase 12/13 operational readiness. |

---

## 23.12 Operations, Privacy & Compliance (`OQ-OPS`)

| ID | Question | Target Phase | Status | Notes |
|---|---|---|---|---|
| `OQ-OPS-01` | Which data protection and privacy regulations govern initial launch markets (for example India DPDP Act, GDPR, CCPA, FERPA considerations for educational institutions)? | Phase 2 / 3 | `Open` | Impacts consent capture, data residency, and user export/deletion workflows. |
| `OQ-OPS-02` | What are the exact account deletion, workspace archival, published-URL takedown, and AI log retention SLAs when a user requests data erasure? | Phase 2 / 4 | `Open` | Must cascade cleanly across DB backups, media storage, and CDN caches. |
| `OQ-OPS-03` | What abuse-prevention and content-moderation controls are required on public portfolios (spam/phishing reporting, prohibited content takedown, automated link scanning)? | Phase 2 / 12 | `Open` | Protects platform domain reputation on `platform.com/*` and `*.platform.com`. |
| `OQ-OPS-04` | What target RTO (Recovery Time Objective), RPO (Recovery Point Objective), and uptime SLO apply for public portfolio serving vs authoring dashboard? | Phase 3 / 12 | `Open` | Guides backup frequency and multi-AZ / CDN caching design. |
