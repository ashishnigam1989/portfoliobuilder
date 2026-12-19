# Portfolio Builder - Complete Project Handoff Baseline

**Document Type:** Product, Architecture, and Engineering Baseline  
**Project:** Portfolio Builder (`ashishnigam1989/portfoliobuilder`)  
**Status:** Phase 0 Governance Established; Greenfield Baseline Confirmed (`ADR-002`); Phase 2 Detailed Product Requirements Next  
**Last Updated:** 2026-12-19  
**Audience:** Engineering Lead, developers, interns, product stakeholders, QA, and AI coding agents

---

## 1. Purpose of This Document

This document is the canonical Git-versioned project handoff baseline for **Portfolio Builder**. It consolidates:

- Product vision, market positioning, and business objectives.
- Target audiences and dual B2C + B2B business model.
- Confirmed product and architectural decisions (including the 2026-12-19 greenfield baseline decision recorded in `ADR-002`).
- Core domain concepts (`User`, `Workspace`, `Professional Profile`, `Portfolio`, `Resume`).
- Expected user roles, permission principles, and end-to-end user journeys.
- CMS capabilities, template-system direction, and multi-mode portfolio publishing requirements.
- Day-one AI assistance capabilities and non-negotiable user-approval and anti-fabrication safeguards.
- Modular monolith application architecture direction and proposed domain modules.
- Proposed logical database entities and API domains (subject to Phases 3-5 validation).
- Security, server-side workspace isolation, custom-domain protection, and privacy requirements.
- Phased delivery roadmap (Phases 0-14), Definition of Done, Open Questions Register summary, and the ChatGPT + Cursor + Git operating model.

This document is an authoritative baseline rather than a claim that proposed technical components have already been coded.

### 1.1 Epistemic Classification Rules

| Classification | Meaning |
|---|---|
| `Confirmed` | Explicitly discussed, approved by the Engineering Lead, and recorded as a project constraint. |
| `Proposed` | Recommended design or implementation direction, subject to formal review and phase gate approval. |
| `Verified` | Directly inspected and proven in the repository, schema, automated tests, or infrastructure. |
| `Inferred` | Logically derived from confirmed constraints, requiring explicit validation before irreversible commitment. |
| `Open` | Decision has not yet been made; tracked in `03-Open-Questions-Register.md`. Must not be silently assumed. |
| `Future` | Outside initial MVP implementation scope, retained to preserve clean architectural seams. |

---

## 2. Product Vision

### 2.1 Product Direction (`Confirmed`)
Portfolio Builder is an **AI-powered career development and professional identity platform** built from a clean greenfield SaaS foundation (`ADR-002`).

Users maintain their structured career information centrally and project it into multiple tailored professional outputs:

- Personal and professional portfolio websites.
- Structured online professional profiles.
- General and role-targeted resumes.
- Project and case-study showcases.
- Professional biographies and executive summaries.
- Additional career presentation formats introduced over time (`Future`).

### 2.2 Product Positioning (`Confirmed`)
Unlike generic drag-and-drop website builders centered only on static pages, Portfolio Builder centers on **career identity lifecycle management**:

- Maintaining a structured, reusable `Professional Profile`.
- Improving clarity, impact, and role alignment with human-approved AI assistance.
- Generating both `Portfolios` and `Resumes` from the same canonical career data.
- Managing multiple presentation variants without duplicating underlying facts.
- Supporting both self-serve individuals (B2C) and institutions/employers (B2B).

### 2.3 Long-Term Vision (`Confirmed`)
Provide a unified platform where an individual maintains one evolving professional identity from student to fresher, working professional, freelancer, consultant, or business owner without rebuilding their profile from scratch at every career transition.

---

## 3. Target Audience

- **Confirmed Primary Audience (`Confirmed`):** Everyone who needs a professional identity or career presentation, including students, freshers/recent graduates, working professionals, software developers, designers, freelancers, consultants, business owners, and domain specialists across industries (not restricted exclusively to software engineers).
- **Suggested Initial Validation Cohort (`Proposed`):** Students, freshers, and IT/digital professionals for early onboarding feedback.
- **Organizational Audience (`Confirmed` direction / `Open` workflows):** Colleges, universities, training institutes, placement cells, companies, and talent programs provisioning career tools for cohorts or teams.

---

## 4. Business Model

- **Dual Business Model (`Confirmed`):** Both **B2C** and **B2B** are first-class business targets.
- **B2C Scope (`Confirmed` direction):** Self-serve account registration, personal workspace provisioning, structured profile authoring, portfolio creation, resume creation, AI-assisted content refinement, and URL/domain publishing.
- **B2B Scope (`Proposed`):** Organization accounts, organization administrators, cohort/member invitations, shared subscriptions and billing, organization-level reporting, and clear separation between organizational membership and personal career data ownership.
- **Monetization & Packaging (`Open`):** Free vs paid plan entitlements, AI usage quotas, custom domain plan gating, premium template tiers, B2B seat vs cohort pricing, and payment gateway selection remain `Open` in `03-Open-Questions-Register.md`. **Do not hardcode billing gates before Engineering Lead approval.**

---

## 5. Confirmed Product and Architecture Decisions

| Area | Confirmed Decision | Status / Reference |
|---|---|---|
| Target audience | Broad cross-industry audience: students, freshers, professionals, freelancers, consultants, business owners | `Confirmed` |
| Positioning | AI-powered career development and professional identity platform | `Confirmed` |
| Business model | Dual B2C and B2B support | `Confirmed` |
| Repository baseline | Initialize greenfield in `ashishnigam1989/portfoliobuilder`; skip legacy intern CMS | `Confirmed` (`ADR-002`, 2026-12-19) |
| Architecture style | Start as a modular monolith with strict internal module boundaries | `Confirmed` (`ADR-001`) |
| Tenancy & ownership | `Workspace` is the server-side enforced ownership and authorization boundary | `Confirmed` (`ADR-003`) |
| Canonical career data | `Professional Profile` is the central structured source of truth | `Confirmed` (`ADR-004`) |
| Portfolio model | `Portfolio` is a separate visual web presentation derived from profile data | `Confirmed` (`ADR-004`) |
| Resume model | `Resume` is a separate document/role presentation derived from profile data | `Confirmed` (`ADR-004`) |
| AI capability | AI assistance is a core day-one capability behind a provider-agnostic interface | `Confirmed` (`ADR-005`) |
| AI user control | All AI output is a suggestion requiring explicit user review (`Reject / Edit / Approve`) | `Confirmed` (`ADR-005`) |
| AI data integrity | AI must never fabricate qualifications, employers, degrees, projects, or achievements | `Confirmed` (`ADR-005`) |
| Publishing URLs | Support path-based URLs, platform subdomains, and verified custom domains | `Confirmed` (`ADR-006`) |
| Application tech stack | Intentionally `Open` until Phase 3 System Architecture Design review gate | `Open` (`OQ-TECH-01`) |

---

## 6. Core Product Concepts (`Confirmed`)

1. **User:** An authenticated person on the platform. A user may own one or more personal workspaces and/or hold memberships in organizational workspaces (exact cardinality rules tracked in `OQ-WS-01..04` for Phase 2/4 confirmation).
2. **Workspace:** The mandatory server-side ownership, tenancy, and authorization container holding professional profiles, portfolios, resumes, media uploads, domain mappings, AI usage records, and workspace settings (`ADR-003`).
3. **Professional Profile:** The canonical structured career record containing personal/professional identity, headline, summary/bio, contact preferences, skills, work experiences, education entries, projects, certifications, achievements, and social links (`ADR-004`).
4. **Portfolio:** A visual web presentation configured atop `Professional Profile` data, defining template choice, theme tokens, section selection and ordering, portfolio-specific presentation copy/overrides, draft state, published snapshots, and domain routing (`ADR-004`, `ADR-006`).
5. **Resume:** A structured career document presentation configured atop `Professional Profile` data, defining resume layout, target role focus, curated item selection, section ordering, version snapshots, and export artifacts (`ADR-004`). A resume is never treated as a raw screenshot or print dump of a portfolio website.

---

## 7. User Roles and Permission Principles

### 7.1 Candidate Role Taxonomy (`Proposed` - Final Matrix in Phase 2/5)
- `Individual User` / `Workspace Owner`
- `Workspace Member` / `Collaborator` (if multi-member workspaces are enabled)
- `Organization Administrator` (B2B cohort/company management)
- `Platform Administrator` (global platform configuration, template catalog, abuse moderation)
- `Support Administrator` (read-scoped, audited tenant troubleshooting)

### 7.2 Mandatory Authorization Principles (`Confirmed`)
- Validate authentication and workspace authorization **server-side** on every request.
- Verify active workspace membership and role permissions before reading or mutating any workspace-scoped entity.
- Strictly isolate data across workspaces so no user can enumerate or access another workspace's private data.
- Separate `Platform Administrator` / `Support Administrator` capabilities from normal workspace roles, with immutable audit trails for privileged operations.
- Never rely on frontend UI hiding or client-held flags for access control.

---

## 8. Target User Workflows

### 8.1 Individual Registration & Onboarding (`Proposed` Flow)
1. User registers and authenticates.
2. Platform provisions a default personal `Workspace` and empty `Professional Profile`.
3. Guided onboarding or dashboard editor collects core career sections (headline, summary, experience, education, skills, projects).
4. Optional AI-assisted phrasing improvements are offered as side-by-side suggestions requiring user approval.
5. User creates a `Portfolio`, chooses a `Template`, previews desktop/mobile rendering, and publishes to an initial URL.

### 8.2 Professional Profile Management (`Confirmed` Concept)
- Structured CRUD over career entities (`Experience`, `Education`, `Skill`, `Project`, `Certification`, `Achievement`, social links, media).
- Edits to canonical profile records are cleanly decoupled from live published portfolio snapshots until republished or synced per user preference (`OQ-PUB-03`).

### 8.3 Portfolio Creation & Editing (`Confirmed` Concept)
- Select a versioned template and customize visual tokens (palette, typography, spacing, section order, item visibility).
- Preview changes safely in draft mode without mutating the currently live published portfolio.

### 8.4 Portfolio Publishing (`Confirmed` Concept)
- Publish an approved portfolio configuration to a live immutable or versioned snapshot.
- Support unpublishing, slug updates, subdomain binding, and verified custom domain attachment.

### 8.5 Resume Creation & Versioning (`Confirmed` Concept)
- Create one or more resumes linked to the `Professional Profile` (for example, generalist vs role-specific resumes).
- Curate relevant experiences, projects, and skills; order sections; save immutable resume versions; export to approved formats (`OQ-RES-01`).

### 8.6 AI-Assisted Content Improvement (`Confirmed` Guardrail)
- **Mandatory Lifecycle:** `Existing User Data -> Explicit User AI Request -> Generated Suggestion -> User Action (Reject | Edit | Approve) -> Persist Approved Text`.
- AI never invents degrees, employers, roles, dates, metrics, certifications, or projects, and never overwrites saved fields without user confirmation.

### 8.7 Publishing URL Modes (`Confirmed` via `ADR-006`)
- **Mode A - Path-based URL:** `platform.com/username`
- **Mode B - Platform Subdomain:** `username.platform.com`
- **Mode C - Custom Domain:** `www.username.com` (and/or apex domain per Phase 3/5 routing design)

### 8.8 Organizational Onboarding (`Proposed` / `Future`)
- Organization admin provisions an organization account, invites students or employees, manages seats/billing, and views aggregate readiness while preserving clarity around individual profile ownership (`OQ-B2B-01..05`).

---

## 9. Greenfield Baseline Decision (Historical Legacy CMS Context)

Earlier pre-initiation discussions referenced auditing and reusing an intern-built legacy CMS if technically viable. On **19 December 2026 (IST)**, Engineering Lead **Ashish Nigam** formally decided (`ADR-002`) to:

1. Work **exclusively** in `https://github.com/ashishnigam1989/portfoliobuilder`.
2. **Skip the legacy intern CMS** entirely rather than importing or migrating prototype code.
3. Establish a **clean greenfield SaaS baseline** starting at Phase 0, formally closing Phase 1 (`docs/01-existing-system-analysis/01-Greenfield-Baseline-Record.md`), and advancing next to Phase 2 (Product Discovery & Requirements).

All evidence-based engineering principles from the original handoff remain active: once designs and code are committed in Phases 2+, contributors must inspect actual repository artifacts before proposing changes.

---

## 10. Target CMS Scope & Functional Modules (`Proposed` Scope for Phase 2 Validation)

1. **Workspace Dashboard:** Overview of profile completeness, portfolios, resumes, publishing status, domain health, and AI suggestion activity.
2. **Professional Profile Editor:** Structured forms, validation, ordering, and media attachments for all canonical career sections.
3. **Portfolio Builder & CMS Editor:** Template picker, section visibility/ordering controls, portfolio-specific copy overrides, responsive preview.
4. **Media Asset Manager:** Validated image/document uploads scoped to workspaces with public vs private delivery rules.
5. **Template Catalog:** Browsable, categorized, versioned templates decoupling data schema from visual rendering.
6. **Publishing & Domain Manager:** Draft vs published controls, username/slug reservation, subdomain routing, custom-domain DNS verification and TLS status.
7. **Resume Studio:** Role-targeted resume builder, layout selector, version history, and document export.
8. **Platform Administration:** Template management, tenant support diagnostics, abuse/domain moderation, and audit log viewer.

---

## 11. Template System Direction (`Confirmed` Principles / `Proposed` Mechanics)

- **Strict Data-Presentation Separation:** Switching templates must never corrupt or discard `Professional Profile` data.
- **Target Audience Categories (`Proposed`):** Developer, Designer, Student, Fresher, Consultant, Freelancer, Business Owner, Executive/General.
- **Configurable Tokens (`Proposed`):** Section visibility, section order, color themes, typography pairings, and layout density controlled via structured schema metadata rather than per-template hardcoded codebases.
- **Template Versioning (`Proposed`):** Published portfolios pin a specific template version so upstream template updates do not unexpectedly break live user sites.

---

## 12. AI Capability & Safety Architecture (`Confirmed` Guardrails)

- **Provider-Agnostic Service Layer (`Confirmed`):** Application modules invoke an internal `AI` service contract (`GenerateSectionSuggestion`, `ImproveSummary`, `TailorResumeBullets`, etc.) so underlying LLM vendors/models remain swappable without rewriting product workflows.
- **Safety & Quality Pipeline (`Confirmed`):**
  1. Server-side workspace auth and quota/rate-limit check.
  2. Data minimization (strip unrelated workspace data and secrets).
  3. Grounded prompt execution constrained strictly to user-provided facts + prompt/model version logging.
  4. Output schema validation and anti-fabrication guardrails.
  5. Persistence as a pending suggestion awaiting `Reject`, `Edit`, or `Approve`.
  6. Usage metering (`AIUsage`) for cost visibility and plan enforcement.

---

## 13. Application Architecture Direction

- **Architectural Pattern (`Confirmed` via `ADR-001`):** **Modular Monolith** with clean domain boundaries (`Identity`, `Authorization`, `Workspace`, `Organization`, `Profile`, `Portfolio`, `CMS`, `Templates`, `Publishing`, `Resume`, `AI`, `Media`, `Billing`, `Analytics`, `Admin`, `Audit`).
- **Technology Stack (`Open` - `OQ-TECH-01..06`):** Prior exploratory conversations mentioned candidates such as React/Next.js, ASP.NET Core or Node/TypeScript, PostgreSQL or SQL Server, Redis, object storage + CDN (for example AWS S3/CloudFront), background queues, and Razorpay/Stripe. **None of these are confirmed yet.** Stack selection will be evaluated and approved explicitly in **Phase 3 (System Architecture Design)**.

---

## 14. Proposed Logical Database Entities (`Proposed` - Subject to Phase 4 Design)

Core logical entities to be refined and normalized in Phase 4 (`docs/04-database-design/`):

- **Identity & Tenancy:** `Users`, `Workspaces`, `WorkspaceMembers`, `Organizations`, `OrganizationMembers`
- **Canonical Profile:** `ProfessionalProfiles`, `Experiences`, `Educations`, `Skills`, `ProfileSkills`, `Projects`, `Certifications`, `Achievements`, `SocialLinks`
- **Portfolio & Publishing:** `Templates`, `TemplateVersions`, `Portfolios`, `PortfolioSections`, `PublishedVersions`, `DomainMappings`
- **Resume:** `Resumes`, `ResumeSections`, `ResumeVersions`
- **AI, Media, Billing & Governance:** `AISuggestions`, `AIUsage`, `MediaAssets`, `Plans`, `Subscriptions`, `AuditLogs`

---

## 15. Proposed API Domains (`Proposed` - Subject to Phase 5 Design)

Illustrative logical API surface to be formalized in Phase 5 (`docs/05-api-design/`):

- `/api/auth/*` - Registration, login, session/token refresh, password/account recovery
- `/api/workspaces/*` - Workspace creation, membership, settings, context switching
- `/api/workspaces/{workspaceId}/profile` & sub-resources (`experiences`, `educations`, `skills`, `projects`, `certifications`, `achievements`, `links`)
- `/api/templates/*` - Catalog listing, category filtering, version schemas
- `/api/workspaces/{workspaceId}/portfolios/*` - Draft CRUD, section config, preview, `publish`, `unpublish`
- `/api/workspaces/{workspaceId}/domains/*` - Slug/subdomain reservation, custom domain registration, DNS challenge verification
- `/api/workspaces/{workspaceId}/resumes/*` - Resume CRUD, version snapshots, export generation
- `/api/workspaces/{workspaceId}/ai/*` - Scoped AI suggestion generation and `approve` / `edit-approve` / `reject` transitions
- `/api/workspaces/{workspaceId}/media/*` - Signed/validated asset upload and lifecycle management
- `/api/admin/*` - Audited platform administration endpoints

---

## 16. Security, Tenancy, Privacy, and Data Isolation (`Confirmed` Principles)

1. **Mandatory Server-Side Workspace Isolation:** Every query and mutation filters by verified server-side workspace authorization.
2. **Transport & Storage Encryption:** TLS everywhere in transit; encrypted database/storage volumes and hashed credentials at rest.
3. **Secret Hygiene:** Zero secrets in Git; strict environment/vault injection and log redaction.
4. **Media Validation:** Strict MIME/magic-byte validation, size caps, safe content-disposition headers, and scoped access controls.
5. **Custom Domain & Takeover Defense:** Mandatory DNS ownership verification before routing traffic or provisioning certificates; reserved system subdomains and paths; automatic cleanup on domain release.
6. **AI Privacy & Consent:** Transparent user initiation, data minimization before external API calls, and configurable retention policies (`OQ-OPS-02`).

---

## 17. Non-Functional Requirements (`Proposed` Targets for Phase 3/12 Confirmation)

- **Performance:** Fast public portfolio edge/cached rendering; responsive editor interactions; bounded async timeouts on AI calls.
- **Scalability:** Stateless web/application tier inside the modular monolith; read-optimized public portfolio resolution across path, subdomain, and custom-domain lookups.
- **Reliability & Backups:** Automated point-in-time database backups, durable object storage for media, idempotent background jobs.
- **Observability:** Structured request logging with correlation IDs, latency/error metrics, AI provider latency/cost telemetry, and domain verification health monitoring.
- **Accessibility & Responsiveness:** Mobile-first public portfolios and keyboard/screen-reader accessible authoring interfaces.

---

## 18. End-to-End Delivery Phases (Phases 0-14)

Full gate criteria are maintained in [`02-Delivery-Roadmap-and-Gates.md`](02-Delivery-Roadmap-and-Gates.md):

- **Phase 0:** Project Initiation (Governance, `AGENTS.md`, `.cursor/rules/`, ADRs, `docs/00..14` scaffold)
- **Phase 1:** Existing System Analysis (Closed via `ADR-002` Greenfield Baseline Record)
- **Phase 2:** Product Discovery & Detailed PRD
- **Phase 3:** System Architecture Design & Tech Stack Selection
- **Phase 4:** Database Schema & Tenancy Data Design
- **Phase 5:** API & Integration Contract Design
- **Phase 6:** UI/UX Architecture & Wireframes
- **Phase 7:** Development Planning & Sequenced Backlog
- **Phase 8:** Engineering Foundation, Repo Tooling & CI/CD Setup
- **Phase 9:** Iterative Feature Implementation
- **Phase 10:** QA, Security & Tenant-Isolation Testing
- **Phase 11:** User Acceptance Testing (UAT)
- **Phase 12:** Production Readiness & Deployment
- **Phase 13:** Post-Launch Stabilization & Operations
- **Phase 14:** Final Documentation & Team Handover

---

## 19. Minimum Viable Product (MVP) Scope Guidance (`Proposed` - To Confirm in Phase 2)

Candidate MVP focus for Phase 2 confirmation:
- Individual self-serve authentication and personal `Workspace` creation (preserving B2B schema extensibility).
- Complete structured `Professional Profile` editor.
- Portfolio creation with an initial curated set of responsive templates, draft preview, and publishing (path URL + subdomain; custom domain phasing confirmed in Phase 2).
- Core `Resume` builder and clean export from profile data.
- Day-one AI content improvement for profile summaries/experience bullets with mandatory `Reject / Edit / Approve` workflow.
- Foundational platform admin and audit logging.

---

## 20. Project Governance & Review Gates (`Confirmed`)

- Every phase from Phase 0 through Phase 14 concludes with an explicit **Engineering Lead review gate**.
- No contributor or AI agent may begin coding Phase 8/9 implementation deliverables until Phases 2, 3, 4, and 5 have approved artifacts in Git.
- Architectural changes that alter a `Confirmed` ADR require a new superseding ADR reviewed and approved by the Engineering Lead.

---

## 21. Repository & Documentation Structure (`Confirmed`)

- Root governance: `README.md`, `AGENTS.md`, `.gitignore`
- Cursor guardrails: `.cursor/rules/00-project-context.mdc` through `04-documentation-rules.mdc`
- Lifecycle documentation: `docs/00-project-management/` through `docs/14-handover/`
- Future implementation roots (empty placeholders in Phase 0): `src/`, `tests/`, `infrastructure/`, `scripts/`

---

## 22. Working Model: ChatGPT + Cursor + Git Synchronization (`Confirmed`)

Detailed workflow in [`04-Working-Model-and-Definition-of-Done.md`](04-Working-Model-and-Definition-of-Done.md):
- **ChatGPT:** Strategic product discovery, trade-off exploration, PRD/architecture drafting, and review preparation with the Engineering Lead.
- **Git (`ashishnigam1989/portfoliobuilder`):** Single persistent source of truth. Decisions discussed in chat only take effect once committed and merged into Git documentation/ADRs.
- **Cursor / Cloud Agents:** Repository-grounded authoring, design validation, code implementation (Phases 8+), automated testing, and PR creation governed by `AGENTS.md` and `.cursor/rules/*.mdc`.

---

## 23. Open Questions Requiring Explicit Decisions

All unresolved questions across 12 categories (Product, Workspace Cardinality, Superseded Legacy CMS Audit, Templates, Profile, Resume, AI, Publishing/Domains, B2B Organizations, Billing/Monetization, Tech Stack/Cloud, and Operations/Compliance) are tracked with unique IDs in [`03-Open-Questions-Register.md`](03-Open-Questions-Register.md). Agents must never guess answers to `Open` items.

---

## 24. Key Project Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Blurring `Profile`, `Portfolio`, and `Resume` models | Data duplication, broken template switching, sync bugs | Enforce `ADR-004` canonical data separation in Phase 4 schema and Phase 5 APIs |
| Cross-workspace data leakage | Severe security and trust breach | Enforce `ADR-003` server-side workspace checks and mandatory negative isolation tests |
| AI hallucinating credentials or overwriting user text | User reputational harm and data loss | Enforce `ADR-005` grounded prompts and mandatory `Reject / Edit / Approve` state machine |
| Custom domain hijacking or subdomain takeover | Phishing/impersonation vulnerability | Require cryptographic TXT/CNAME verification before routing/TLS (`ADR-006`) |
| Premature microservices or unapproved stack sprawl | Slow delivery and high operational overhead | Enforce `ADR-001` modular monolith and Phase 3 stack selection gate |

---

## 25. Definition of Done (`Confirmed`)

Every deliverable must satisfy the complete checklist in [`04-Working-Model-and-Definition-of-Done.md`](04-Working-Model-and-Definition-of-Done.md): documented requirement, acceptance criteria met, server-side workspace auth + negative isolation tests, validation and structured error handling, AI approval state tests, draft/public publishing visibility tests, updated Git docs/ADRs, and passed code/security review.

---

## 26. Immediate Next Steps

1. Review and merge the **Phase 0 Project Initiation** Pull Request into `main`.
2. Conduct **Phase 2 (Product Discovery & Requirements)** to resolve Phase-2-blocking open questions (`OQ-PROD-*`, `OQ-WS-*`, `OQ-PROF-*`, `OQ-RES-*`, `OQ-PUB-*`) and publish the approved PRD in `docs/02-product-requirements/`.
3. Proceed sequentially into **Phase 3 (System Architecture Design)** to select and approve the application technology stack.

---

## 27. Non-Negotiable Project Baseline (18 Core Statements)

1. Portfolio Builder is an AI-powered career development and professional identity platform, not just a portfolio website builder.
2. Target audience spans students, freshers, working professionals, developers, designers, freelancers, consultants, and business owners.
3. The platform supports both B2C and B2B business models.
4. Development starts cleanly from the confirmed greenfield baseline in `ashishnigam1989/portfoliobuilder` (`ADR-002`, skipping the legacy intern CMS).
5. All future architectural and code modifications must be grounded in inspected repository evidence and approved phase specifications.
6. Portfolio publishing supports path-based URLs, platform subdomains, and verified custom domains (`ADR-006`).
7. AI assistance is a core day-one capability behind a provider-agnostic abstraction (`ADR-005`).
8. Every AI-generated output must be presented as a suggestion and explicitly approved (`Reject / Edit / Approve`) by the user (`ADR-005`).
9. AI must never invent or fabricate professional qualifications, achievements, employers, degrees, certifications, or experience (`ADR-005`).
10. The system starts as a modular monolith with strict internal module boundaries (`ADR-001`).
11. `Workspace` is the foundational ownership and authorization boundary (`ADR-003`).
12. Tenant and workspace isolation are enforced strictly on the server (`ADR-003`).
13. `Professional Profile`, `Portfolio`, and `Resume` are distinct domain concepts (`ADR-004`).
14. `Professional Profile` is the canonical structured source of truth for career information (`ADR-004`).
15. `Portfolios` and `Resumes` are separate, configurable presentations derived from `Professional Profile` data (`ADR-004`).
16. Database schema, API structure, and technology stack are finalized only through approved Phase 2-5 design gates.
17. Execution proceeds sequentially through documented Phases 0-14 and Engineering Lead review gates.
18. Approved Git repository documentation is the shared source of truth synchronizing ChatGPT, Cursor, and the engineering team.
