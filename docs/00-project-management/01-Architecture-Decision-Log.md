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
