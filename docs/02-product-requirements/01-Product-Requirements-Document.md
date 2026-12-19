# Phase 2: Product Requirements Document (PRD)

**Document ID:** `DOC-P2-01`  
**Phase:** Phase 2 - Product Discovery & Detailed Requirements  
**Status:** `Proposed` (Submitted for Phase 2 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`AGENTS.md`](../../AGENTS.md), [`00-Project-Handoff-Baseline.md`](../00-project-management/00-Project-Handoff-Baseline.md), [`01-Architecture-Decision-Log.md`](../00-project-management/01-Architecture-Decision-Log.md), [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md)

---

## 1. Document Purpose, Governance, and Epistemic Discipline

This Product Requirements Document (PRD) translates the Portfolio Builder baseline handoff (`DOC-P0-00`) and confirmed Architecture Decision Records (`ADR-001` through `ADR-006`) into structured, testable product requirements across all 16 modular monolith domains.

### 1.1 Epistemic Classification Applied in This Specification

Every requirement and product boundary in this document carries an explicit epistemic classification per `AGENTS.md`:

| Tag | Meaning in Phase 2 Specifications |
|---|---|
| `Confirmed` | Grounded directly in an approved baseline guardrail or `ADR-001`..`ADR-006`. |
| `Verified` | Directly confirmed against repository state (`01-Greenfield-Baseline-Record.md`). |
| `Proposed` | Recommended Phase 2 product specification awaiting Engineering Lead sign-off at the Phase 2 gate. |
| `Inferred` | Logically required consequence of a `Confirmed` architectural or security invariant. |
| `Open` | Governed by an unresolved question in [`03-Open-Questions-Register.md`](../00-project-management/03-Open-Questions-Register.md); designed as a configurable seam rather than hardcoded. |
| `Future` | Post-MVP roadmap capability whose domain boundaries are preserved without premature implementation. |

### 1.2 Priority and Release Classification

Each functional requirement (`FR-*`) is assigned one release priority:

- **`MVP` (`Proposed`):** Essential for the initial B2C self-serve launch and foundational B2B-ready tenancy architecture.
- **`Phase-Next` (`Proposed`):** Fast-follow capability sequenced immediately after core B2C MVP stabilization (such as full B2B cohort administration portals or advanced analytics).
- **`Conditional on Open Question` (`Open`):** Functional contract defined so downstream architecture (Phase 3), schema (Phase 4), and API (Phase 5) designs preserve clean support, while exact launch inclusion or entitlement limits await Engineering Lead resolution of the linked `OQ-*` item.

### 1.3 Stack-Neutral Constraint (`Confirmed` via `ADR-002`, `Open` via `OQ-TECH-01..06`)

All requirements in Phase 2 are strictly **technology-stack-neutral**. No requirement assumes a specific frontend framework, backend runtime, relational database engine, cloud host, AI vendor, or payment gateway. Concrete technology selections are deferred to **Phase 3 (System Architecture Design)**.

---

## 2. Product Vision, Positioning, and Strategic Value Proposition

### 2.1 Vision Statement (`Confirmed`)

Portfolio Builder is an **AI-powered career development and professional identity platform** that enables individuals (B2C) and institutions/organizations (B2B) to maintain one canonical, structured **Professional Profile** across an entire career lifecycle - from student and fresher to working professional, specialist, freelancer, consultant, or business owner - and project that truth into multiple tailored **Portfolios** and **Resumes**.

### 2.2 Market Positioning: Career Identity Platform vs Static Website Builder (`Confirmed`)

| Dimension | Generic Website / Page Builder | Static Resume Generator | Portfolio Builder (`Confirmed` Positioning) |
|---|---|---|---|
| **Source of Truth** | Unstructured text embedded inside visual page blocks | Isolated single-document form or file | Central structured `ProfessionalProfile` reusable across outputs (`ADR-004`) |
| **Template Switching** | Breaks layout or requires manual copy-pasting across blocks | Often coupled to one rigid PDF template | Lossless switching across versioned `Templates` without mutating career facts |
| **Multi-Output Coherence** | Website only; no role-targeted resume modeling | Document only; no multi-domain web portfolio | Distinct `Portfolio` (web) and `Resume` (role-specific document) projections |
| **AI Role & Integrity** | Generic copy generation that overwrites blocks or hallucinates claims | Unreviewed bullet spinning with high fabrication risk | Grounded day-one AI coach with mandatory `Suggest -> Review -> Reject / Edit / Approve` workflow (`ADR-005`) |
| **Audience Span** | Primarily designers or marketing pages | Active job seekers only | Cross-industry lifelong identity for students, freshers, professionals, freelancers, consultants, founders, and B2B cohorts |
| **Tenancy & Governance** | Single-user consumer accounts or agency web hosting | Individual accounts only | Server-enforced `Workspace` boundary (`ADR-003`) supporting both B2C self-serve and B2B institutional governance |

### 2.3 Strategic Business Objectives (`BO-*`)

| Objective ID | Business Objective | Target Segment | Classification | Success Indicator Direction (`Proposed`) |
|---|---|---|---|---|
| `BO-01` | Eliminate repetitive profile rebuilding across career stages by anchoring user value in a reusable `ProfessionalProfile`. | B2C & B2B | `Confirmed` | High ratio of users generating both a `Portfolio` and at least one `Resume` from one profile. |
| `BO-02` | Deliver rapid time-to-first-published-identity for students, freshers, and professionals with zero coding or design expertise. | B2C (Initial Validation Cohort) | `Proposed` | High onboarding-to-first-publish completion rate via path or subdomain URLs. |
| `BO-03` | Differentiate on trustworthy, grounded AI career assistance that improves clarity and impact without fabricating credentials. | B2C & B2B | `Confirmed` (`ADR-005`) | High user `Approve` / `Edit + Approve` rate on AI suggestions with zero silent overwrites. |
| `BO-04` | Support professional personal branding from entry-level URLs (`platform.com/username`, `username.platform.com`) to verified custom domains (`www.username.com`). | B2C & B2B | `Confirmed` (`ADR-006`) | Seamless progression from platform URLs to verified custom domains without broken links. |
| `BO-05` | Enable role-specific career targeting through curated, versioned `Resumes` derived from canonical profile data. | B2C & B2B | `Confirmed` (`ADR-004`) | Users maintain multiple targeted resume versions without duplicating or corrupting base profile records. |
| `BO-06` | Unlock institutional B2B adoption (colleges, universities, bootcamps, companies, agencies) atop a unified workspace tenancy foundation. | B2B | `Confirmed` direction / `Proposed` phasing | Zero schema re-architecture required when enabling B2B cohort onboarding, analytics, and shared billing. |
| `BO-07` | Maintain enterprise-grade tenant isolation, custom-domain takeover defense, and privacy compliance from day one. | Platform-Wide | `Confirmed` (`ADR-003`, `ADR-006`) | 100% pass rate on server-side negative workspace-isolation, AI-approval, and domain-verification tests. |
| `BO-08` | Preserve sustainable unit economics via provider-agnostic AI metering and modular monolith operational simplicity. | Platform-Wide | `Confirmed` (`ADR-001`, `ADR-005`) | Bounded AI cost per workspace via `AIUsage` tracking and single-deployment operational efficiency. |

### 2.4 Explicit Product Non-Goals (`Confirmed` / `Proposed`)

1. **Not an arbitrary freeform canvas or code hosting IDE (`Confirmed`):** Users configure structured career content, curated layouts, and theme tokens rather than writing raw untrusted JavaScript or arbitrary pixel-positioned DOM trees.
2. **Not a social networking feed or messaging platform (`Proposed`):** Portfolio Builder focuses on authoritative professional identity, portfolios, and resumes; social engagement timelines, direct messaging, and job-board scraping are out of scope.
3. **Not an autonomous AI agent that applies to jobs or fabricates credentials (`Confirmed` via `ADR-005`):** Every AI action is user-triggered, grounded strictly in user-supplied facts, and gated by human approval.
4. **Not a multi-service distributed system at launch (`Confirmed` via `ADR-001`):** All domains operate inside a well-factored modular monolith.

---

## 3. Conceptual Domain Model and Core Product Invariants

Detailed field schemas and state transitions are specified in [`04-Domain-Content-and-AI-Workflows.md`](04-Domain-Content-and-AI-Workflows.md). All product workflows must uphold the following seven invariants:

```text
User (Authenticated Global Identity)
 │
 ├── belongs to (via WorkspaceMember with server-verified Role)
 ▼
Workspace (Mandatory Ownership, Tenancy & Authorization Boundary - ADR-003)
 │   [Optionally affiliated with an Organization in B2B contexts - OQ-B2B-01..04]
 │
 ├── 1. ProfessionalProfile (Canonical Structured Career Source of Truth - ADR-004)
 │       ├── Identity, Headline, Summary, Contact Preferences, Social Links
 │       ├── Experiences, Educations, Skills, Projects, Certifications, Achievements
 │       └── Scoped MediaAsset references
 │
 ├── 2. Portfolios (0..N Visual Web Presentations - ADR-004, ADR-006)
 │       ├── References canonical ProfessionalProfile entities + presentation overrides
 │       ├── Pins a versioned Template + Theme Configuration + Section Ordering/Visibility
 │       ├── Mutable Draft State  ---[Explicit Publish]--->  Immutable PublishedVersion Snapshot
 │       └── Bound to URL Modes: Path (/username) | Subdomain (username.*) | Verified Custom Domain
 │
 ├── 3. Resumes (0..N Role-Targeted Document Presentations - ADR-004)
 │       ├── References selected ProfessionalProfile entities/bullets + role-targeted ordering
 │       ├── Applies Resume Layout Schema (independent of web Portfolio Template)
 │       └── Saves ResumeVersion history + generates approved document exports (OQ-RES-01..03)
 │
 └── 4. AI Assistance & Governance Records (ADR-005)
         ├── AISuggestion (Pending Review -> Approved | Edited+Approved | Rejected)
         ├── AIUsage (Token, request, prompt/model version metering)
         └── AuditLog (Immutable security, publishing, domain, and admin event trail)
```

### 3.1 Non-Negotiable Domain Invariants (`Confirmed`)

| Invariant ID | Invariant Rule | Governing ADR |
|---|---|---|
| `INV-01` | **Workspace Tenancy Boundary:** Every domain entity (`ProfessionalProfile`, `Portfolio`, `Resume`, `MediaAsset`, `DomainMapping`, `AISuggestion`, `AIUsage`) belongs to exactly one owning `Workspace`. No orphan or user-only tenant records may exist. | `ADR-003` |
| `INV-02` | **Server-Side Authorization:** Every read, write, publish, export, media upload, domain verification, and AI operation resolves authenticated `User` identity and verifies active `Workspace` (or `Platform Admin` / `Support Admin`) permission on the server. | `ADR-003` |
| `INV-03` | **Single Career Source of Truth:** `ProfessionalProfile` is the canonical owner of structured career facts. Neither `Portfolio` nor `Resume` acts as the master record of career history. | `ADR-004` |
| `INV-04` | **Lossless Template Switching:** Changing a `Portfolio` template or `Resume` layout re-projects canonical `ProfessionalProfile` data and compatible presentation selections without deleting or corrupting profile entities. | `ADR-004` |
| `INV-05` | **Draft vs Published Isolation:** Editing `ProfessionalProfile` records or `Portfolio` draft settings never mutates a live public portfolio without an explicit publish snapshot transition (subject to `OQ-PUB-03` sync UX). Unapproved or unpublished drafts are never publicly readable. | `ADR-006` |
| `INV-06` | **Human-Approved AI State Gate:** AI outputs are persisted solely as `AISuggestion` candidates until the authorized user explicitly selects `Approve` or `Edit + Approve`. `Reject` discards/archives the suggestion without touching saved fields. | `ADR-005` |
| `INV-07` | **Zero Fabrication Guarantee:** AI pipelines may reorganize, clarify, condense, or align phrasing strictly from user-supplied profile inputs (and user-supplied target role context), and must never invent employers, job titles, dates, degrees, institutions, certifications, skills, projects, or metrics. | `ADR-005` |

---

## 4. Functional Requirements Catalog (`FR-*`) by Modular Monolith Domain

Requirements are organized by the 16 internal modules mandated in `ADR-001`. Each requirement defines a stable ID for downstream traceability across Phases 3-10.

---

### 4.1 `Identity` Module (`FR-IDN-*`)

Owns user registration, authentication credentials, session lifecycle, account recovery, and identity verification.

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-IDN-01` | **Self-Serve Account Registration & Verification:** Allow prospective users to register a unique platform identity with verified contact email and secure credential storage. | `Confirmed` direction / `Proposed` detail | `MVP` | `OQ-WS-01` | 1. Duplicate email registrations are rejected with non-enumerating safe responses.<br>2. Email verification token expires after a bounded window and marks email verified upon redemption.<br>3. Credentials/secrets are never logged or returned in payloads. |
| `FR-IDN-02` | **Extensible Authentication Methods:** Support primary credential sign-in at launch while isolating external OAuth/OIDC and B2B SSO providers behind pluggable `Identity` adapters. | `Proposed` | `Conditional on Open Question` | `OQ-WS-01` | 1. Core `User` identity supports linking multiple auth factors/providers (`email+password`, magic link, OAuth, future SAML/OIDC) without duplicating `User` records.<br>2. Exact MVP provider list gated on `OQ-WS-01`. |
| `FR-IDN-03` | **Session Lifecycle & Revocation:** Issue secure server-verifiable sessions/tokens with explicit sign-out, current-device listing, and global session revocation on password/credential reset. | `Inferred` (`ADR-003`) | `MVP` | - | 1. Signing out invalidates the active session server-side.<br>2. Credential reset revokes all other active sessions for that `User` and writes an `Audit` event. |
| `FR-IDN-04` | **Account Recovery & Lifecycle Controls:** Provide self-serve password/access recovery and authenticated account-deletion request initiation. | `Proposed` | `MVP` | `OQ-OPS-01`, `OQ-OPS-02` | 1. Recovery tokens are single-use, cryptographically random, rate-limited, and time-bounded.<br>2. Account deletion initiation requires re-authentication and triggers governed workspace/URL takedown rules (`OQ-OPS-02`). |

---

### 4.2 `Authorization` Module (`FR-AUTHZ-*`)

Owns centralized server-side policy evaluation across workspace, organization, and platform administrative scopes (`ADR-003`). Full matrix in [`03-Roles-and-Permissions-Matrix.md`](03-Roles-and-Permissions-Matrix.md).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-AUTHZ-01` | **Centralized Server-Side Policy Enforcement:** Evaluate authenticated `User`, target `Workspace`, active membership status, and role permissions on the server before executing any domain command or query. | `Confirmed` (`ADR-003`) | `MVP` | - | 1. Client-supplied `workspaceId`, `userId`, or role claims are never trusted without server-side membership lookup.<br>2. Unauthorized requests fail closed (`401`/`403` or non-leaky `404` per Phase 5 API spec) with zero side effects. |
| `FR-AUTHZ-02` | **Tenant vs Platform Privilege Separation:** Enforce strict separation between tenant roles (`Workspace Owner`, `Workspace Collaborator`, `Organization Admin`) and platform operations roles (`Platform Admin`, `Support Admin`). | `Confirmed` (`ADR-003`) | `MVP` | - | 1. `Platform Admin` and `Support Admin` do not implicitly mutate user career facts during normal tenant browsing.<br>2. Every privileged cross-tenant read/action by platform staff requires explicit admin scope and emits an immutable `Audit` record. |
| `FR-AUTHZ-03` | **Delegated Workspace Collaboration Roles:** Support fine-grained collaborator/reviewer permissions within a workspace (such as career coach comment/review vs full edit/publish). | `Proposed` | `Conditional on Open Question` | `OQ-WS-04` | 1. Role evaluation distinguishes `Owner` (billing, deletion, domain ownership) from optional `Editor` or `Reviewer` roles.<br>2. Activation of multi-member personal workspaces awaits `OQ-WS-04`. |

---

### 4.3 `Workspace` Module (`FR-WS-*`)

Owns workspace provisioning, membership lifecycle, context switching, and workspace-level settings (`ADR-003`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-WS-01` | **Automatic Default Personal Workspace Provisioning:** Automatically provision an isolated personal `Workspace` and an initialized `ProfessionalProfile` shell when a new B2C user completes registration. | `Proposed` | `MVP` | `OQ-WS-02`, `OQ-WS-03` | 1. Workspace creation and owner membership assignment succeed atomically.<br>2. User lands directly in an actionable workspace context without orphan resources. |
| `FR-WS-02` | **Workspace Context Switching & Multi-Workspace Cardinality:** Allow users belonging to more than one workspace (personal + B2B organization or multiple personal workspaces) to inspect and switch active workspace context cleanly. | `Proposed` | `Conditional on Open Question` | `OQ-WS-02`, `OQ-B2B-01` | 1. Every API/UI session scopes queries strictly to one explicit `workspaceId` at a time.<br>2. Whether a B2C user can create >1 personal workspace is controlled by configuration/policy pending `OQ-WS-02`. |
| `FR-WS-03` | **Workspace Settings, Export & Archival/Deletion:** Allow `Workspace Owners` to manage workspace metadata, export canonical workspace career data in portable structured format, and archive or delete a workspace. | `Proposed` | `MVP` | `OQ-OPS-01`, `OQ-OPS-02` | 1. Workspace deletion immediately unpublishes live URLs, releases or deactivates custom domain bindings safely, and schedules asset/data purge per `OQ-OPS-02`.<br>2. Portable export includes canonical `ProfessionalProfile`, `Portfolio` configs, and `Resume` metadata. |

---

### 4.4 `Organization` Module (`FR-ORG-*`)

Owns B2B institutional accounts (colleges, universities, bootcamps, employers, agencies), cohort management, and member sponsorship while preserving clean boundaries around personal career ownership.

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-ORG-01` | **B2B-Ready Organization & Cohort Domain Seam:** Model `Organization`, `OrganizationMember`, and cohort/group associations cleanly from day one so B2C launch requires zero destructive schema changes when B2B workflows activate. | `Confirmed` (`ADR-003`) | `MVP` (Architectural Seam) / `Phase-Next` (Full Portal) | `OQ-B2B-04` | 1. Phase 3/4 designs explicitly separate `Organization` governance from individual `User` identity.<br>2. B2C personal workspaces operate with zero mandatory `Organization` dependency. |
| `FR-ORG-02` | **Member Invitation & Bulk Cohort Provisioning:** Allow `Organization Administrators` to onboard students, trainees, or employees via email invitation, bulk CSV upload, or institutional SSO, assigning them into cohorts. | `Proposed` | `Phase-Next` (`Conditional on OQ-B2B-02`, `OQ-B2B-04`) | `OQ-B2B-02`, `OQ-B2B-04`, `OQ-WS-01` | 1. Invitations validate domain/seat entitlements and bind consented users to organizational membership.<br>2. Duplicate invites are idempotent and audited. |
| `FR-ORG-03` | **Individual Profile Portability & Post-Exit Ownership:** Define clear ownership rules ensuring individuals onboarded through a college or organization can retain or port their `ProfessionalProfile` upon graduation or offboarding while detaching institutional branding/domains. | `Proposed` | `Conditional on Open Question` | `OQ-B2B-01`, `OQ-B2B-03` | 1. Removing a member from an `Organization` revokes institutional license/co-branded domain privileges without silently destroying personal career history (exact legal/ownership contract gated on `OQ-B2B-01`). |
| `FR-ORG-04` | **Institutional Readiness Analytics & Review Workflows:** Provide `Organization Administrators` and authorized placement/career reviewers with aggregate profile/portfolio completion metrics and optional review/feedback queues. | `Proposed` | `Phase-Next` (`Conditional on OQ-B2B-02`) | `OQ-B2B-02` | 1. Admins see only aggregate or explicitly authorized cohort member statuses; unauthorized cross-organization access is rejected server-side. |

---

### 4.5 `Profile` Module (`FR-PROF-*`)

Owns the canonical `ProfessionalProfile` and all structured career child entities (`ADR-004`). Field specifications in [`04-Domain-Content-and-AI-Workflows.md`](04-Domain-Content-and-AI-Workflows.md).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-PROF-01` | **Canonical Structured Profile Management:** Support create, read, update, reorder, and delete operations across all core career sections: Identity/Headline/Summary, Contact Preferences, Work Experience, Education, Skills, Projects, Certifications, Achievements, and Social Links. | `Confirmed` (`ADR-004`) | `MVP` | `OQ-PROF-01`, `OQ-WS-03` | 1. Every entity validates field types, lengths, date ordering (`startDate <= endDate` unless marked current), and workspace ownership server-side.<br>2. Updating a profile entity preserves stable entity IDs referenced by `Portfolios` and `Resumes`. |
| `FR-PROF-02` | **Inclusive Cross-Industry Career Modeling:** Support non-developer and early-career personas (academic coursework, internships, freelance engagements, client case studies, consulting practices, business milestones, creative media links, certifications, volunteer work) without requiring mandatory corporate job history. | `Confirmed` | `MVP` | `OQ-PROF-01` | 1. A student or fresher with `0` formal work experiences can still achieve a 100% publish-ready profile using Education, Projects, Skills, and Summary.<br>2. Freelancers, consultants, and business owners can represent services/engagements/ventures cleanly. |
| `FR-PROF-03` | **Profile Completeness & Guided Career Readiness Score:** Compute transparent, persona-aware profile completeness indicators and actionable next-step prompts on the workspace dashboard. | `Proposed` | `MVP` | - | 1. Completeness rules evaluate factual section presence and quality heuristics deterministically without forcing fabricated entries.<br>2. Guidance adapts to user career stage (for example student vs experienced professional). |
| `FR-PROF-04` | **Reviewed Resume/Document Profile Import:** Allow users to bootstrap or enrich their `ProfessionalProfile` by uploading an existing resume document (PDF/DOCX) or structured JSON, staging extracted entities in an explicit user review/edit screen before committing to canonical profile tables. | `Proposed` | `Conditional on Open Question` | `OQ-PROF-02` | 1. Parsed data is never auto-committed to `ProfessionalProfile` without explicit user review and confirmation.<br>2. Unrecognized or ambiguous fields are highlighted for user verification rather than guessed (`ADR-005`). |
| `FR-PROF-05` | **Canonical vs Presentation Override Semantics:** Maintain a clean link between canonical profile entities and optional presentation-specific overrides in `Portfolio` or `Resume`, allowing users either to customize presentation phrasing locally or explicitly promote edits back to `ProfessionalProfile`. | `Confirmed` (`ADR-004`) / `Open` UX detail | `MVP` | `OQ-PROF-03` | 1. Editing a portfolio/resume override never silently mutates canonical `ProfessionalProfile` fields unless the user explicitly chooses "Update canonical profile".<br>2. Clearing an override cleanly restores the canonical profile value. |

---

### 4.6 `CMS` Module (`FR-CMS-*`)

Owns the authoring experience, structured block/rich-text sanitization, draft autosave/save orchestration, and responsive preview generation across workspace editors.

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-CMS-01` | **Unified Workspace Dashboard:** Provide an authenticated landing hub displaying profile health, draft/published portfolios, active URLs/domains, saved resumes, pending AI suggestions, and recent activity. | `Proposed` | `MVP` | - | 1. Dashboard loads exclusively workspace-scoped summaries verified server-side.<br>2. Provides direct one-click entry into Profile Editor, Portfolio Builder, Publishing Manager, and Resume Studio. |
| `FR-CMS-02` | **Structured & Sanitized Rich-Text Editing:** Support controlled formatting (bold, italic, bullet lists, links) in narrative fields while storing normalized, XSS-safe structured representations compatible with both web rendering and document export. | `Proposed` | `MVP` | `OQ-PROF-04` | 1. Raw `<script>`, inline event handlers, `javascript:` URLs, and arbitrary HTML injection are stripped/rejected server-side.<br>2. Content renders cleanly across both web templates and resume layouts. |
| `FR-CMS-03` | **Multi-Device Draft Preview:** Allow users to preview their unpublished `Portfolio` draft accurately across desktop, tablet, and mobile viewports using real workspace data before publishing. | `Confirmed` | `MVP` | - | 1. Draft preview URLs/views require authenticated workspace access (or explicit preview token if enabled per `OQ-PUB-05`).<br>2. Unauthenticated public visitors cannot access draft previews. |

---

### 4.7 `Templates` Module (`FR-TPL-*`)

Owns the catalog of reusable, versioned visual portfolio templates and theme schemas (`ADR-004`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-TPL-01` | **Categorized Starter Template Catalog:** Provide a browsable catalog of first-party templates spanning key audience personas (Student/Fresher, Software Developer, Designer/Creative, Working Professional/Executive, Freelancer/Consultant, Business Owner, General). | `Confirmed` concept / `Open` count | `MVP` | `OQ-TPL-01` | 1. Users can filter templates by category/persona and preview how their own `ProfessionalProfile` renders before applying.<br>2. Exact starter template count confirmed via `OQ-TPL-01` and Phase 6 UX spec. |
| `FR-TPL-02` | **Schema-Driven Theme & Layout Customization:** Expose safe visual customization tokens (color palette presets, typography pairings, density/spacing, light/dark mode preference) governed by template schema metadata rather than per-template forked codebases. | `Confirmed` (`ADR-004`) | `MVP` | `OQ-TPL-02`, `OQ-TPL-03` | 1. Token values are validated against template schema constraints and WCAG contrast guardrails.<br>2. Templates execute zero user-supplied untrusted scripts. |
| `FR-TPL-03` | **Immutable Template Versioning:** Version every template definition (`major.minor.patch`) so published portfolios remain visually deterministic when upstream templates evolve. | `Proposed` | `MVP` | `OQ-TPL-04` | 1. Every `PublishedVersion` records the exact `templateId` and `templateVersion` used at publish time.<br>2. Breaking layout changes increment major template versions and never break existing live portfolios (`OQ-TPL-04`). |

---

### 4.8 `Portfolio` Module (`FR-PORT-*`)

Owns `Portfolio` presentation configurations, section/item curation, ordering, and lossless template switching (`ADR-004`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-PORT-01` | **Portfolio Creation & Multi-Portfolio Readiness:** Allow workspace users to create a `Portfolio` linked to their `ProfessionalProfile`, supporting 1:N portfolio configurations in the domain model (even if free-tier/MVP entitlements cap active count). | `Confirmed` (`ADR-004`) | `MVP` | `OQ-PUB-01`, `OQ-BILL-01` | 1. Creating a portfolio initializes sensible default section selections from existing profile entries.<br>2. Concurrent portfolio limits are enforced declaratively via `Billing`/entitlement policy rather than hardcoded 1:1 schema constraints. |
| `FR-PORT-02` | **Granular Section & Item Selection, Ordering, and Visibility:** Allow users to toggle whole sections (such as Projects, Certifications, Contact Form/CTA) on or off, reorder sections, and cherry-pick which specific profile items appear in a given portfolio. | `Confirmed` (`ADR-004`) | `MVP` | - | 1. Hiding an experience or project in a `Portfolio` keeps the item intact in `ProfessionalProfile` and in any `Resume`.<br>2. Section ordering persists in draft configuration without mutating live snapshots until published. |
| `FR-PORT-03` | **Lossless Template Switching:** Allow users to switch an existing `Portfolio` from Template A to Template B at any time without losing canonical profile data, item selections, or compatible presentation overrides. | `Confirmed` (`ADR-004`) | `MVP` | - | 1. Switching templates preserves all canonical `ProfessionalProfile` items and maps standard sections (`Summary`, `Experience`, `Projects`, `Education`, `Skills`, `Certifications`, `Achievements`, `Contact`) automatically.<br>2. Any template-specific unsupported slot warns the user non-destructively while retaining stored configuration metadata. |
| `FR-PORT-04` | **Portfolio SEO, Social Card & Privacy Controls:** Allow users to configure portfolio page title, meta description, OpenGraph/social preview image, and search-engine indexing directive (`index` vs `noindex`). | `Proposed` | `MVP` | `OQ-PROD-03` | 1. Published portfolios emit clean semantic metadata matching user settings.<br>2. Selecting `noindex` emits both `<meta name="robots" content="noindex">` and appropriate HTTP/sitemap exclusions. |

---

### 4.9 `Publishing` Module (`FR-PUB-*`)

Owns immutable/versioned published snapshots, visibility states, slug/subdomain management, custom domain verification, TLS lifecycle coordination, and public host/path resolution (`ADR-006`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-PUB-01` | **Draft-to-Published Snapshot Lifecycle & Unpublish:** Publish a validated `Portfolio` draft by creating an immutable, versioned `PublishedVersion` snapshot; support instant `Republish`, `Rollback` to prior snapshot, and `Unpublish`. | `Confirmed` (`ADR-006`) | `MVP` | `OQ-PUB-03` | 1. Subsequent edits to `ProfessionalProfile` or `Portfolio` draft do not leak onto the live site until explicit `Publish`/`Republish` (unless future user-configured sync mode is approved in `OQ-PUB-03`).<br>2. `Unpublish` immediately removes public access across all bound URLs and invalidates edge/public caches. |
| `FR-PUB-02` | **Mode A - Path-Based URL Publishing (`platform.com/username`):** Support publishing and resolving portfolios on canonical platform path URLs (`https://{platform-domain}/{slug}`). | `Confirmed` (`ADR-006`) | `MVP` | `OQ-PROD-01`, `OQ-PUB-02` | 1. Enforces case-normalized uniqueness, character validation, and strict server-side reservation of system paths (`api`, `app`, `admin`, `auth`, `login`, `register`, `static`, `assets`, `docs`, `status`, `settings`, `pricing`, `terms`, `privacy`).<br>2. Unpublished or non-existent slugs return safe `404` responses without leaking draft state. |
| `FR-PUB-03` | **Mode B - Platform Subdomain Publishing (`username.platform.com`):** Support publishing and resolving portfolios via wildcard platform subdomains (`https://{slug}.{platform-domain}`). | `Confirmed` (`ADR-006`) | `MVP` | `OQ-PROD-01`, `OQ-PUB-02` | 1. Blocks reserved system subdomains (`www`, `api`, `app`, `admin`, `auth`, `static`, `cdn`, `mail`, `smtp`, `docs`, `status`, `billing`, `support`, `staging`, `dev`).<br>2. Resolves incoming `Host` headers deterministically to the active `PublishedVersion` and sets canonical SEO tags to prevent duplicate-content penalties between path and subdomain modes. |
| `FR-PUB-04` | **Mode C - Verified Custom Domain Publishing (`www.username.com`):** Support attaching custom domains (subdomain `www.username.com` and/or apex per Phase 3 routing architecture) gated on cryptographic DNS ownership verification and automated TLS provisioning. | `Confirmed` (`ADR-006`) | `MVP` (Architecture & Domain Model) / `Conditional on OQ-PROD-02` (UI Rollout) | `OQ-PROD-02`, `OQ-PUB-04`, `OQ-BILL-01` | 1. Custom domain remains `Pending Verification` and never serves portfolio content or requests TLS certificates until a workspace-unique DNS TXT/CNAME ownership challenge succeeds.<br>2. Prevents cross-workspace domain claiming/hijacking and cleans up routing bindings immediately upon domain removal or workspace deletion.<br>3. Tracks certificate/DNS health states (`Pending DNS`, `Verifying`, `Provisioning TLS`, `Active`, `Degraded`, `Revoked`). |
| `FR-PUB-05` | **Restricted / Unlisted Portfolio Sharing Modes:** Support optional unlisted token links or passphrase-gated access for users who want to share portfolios privately with recruiters or clients without public indexing. | `Proposed` | `Conditional on Open Question` | `OQ-PUB-05` | 1. Gated views validate token/passphrase entirely on the server before returning portfolio payload/HTML; private data is never shipped in client bundles prior to verification. |

---

### 4.10 `Resume` Module (`FR-RES-*`)

Owns role-targeted resume configurations, independent resume layouts, section/item curation, version history, and document export pipelines (`ADR-004`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-RES-01` | **Role-Targeted Multi-Resume Creation:** Allow users to create multiple distinct `Resumes` within a workspace (for example "Backend Engineer Resume", "Full-Stack Consultant Resume", "Graduate Internship Resume"), each derived from `ProfessionalProfile`. | `Confirmed` (`ADR-004`) | `MVP` | `OQ-BILL-01` | 1. Each `Resume` stores target role title/notes, resume layout ID, section order, selected profile items/bullets, and optional resume-scoped text overrides.<br>2. Resume layouts are independent of web `Portfolio` templates; a resume is never a raw print/screenshot of a portfolio page. |
| `FR-RES-02` | **ATS-Compatible Layout & Formatting Controls:** Provide clean, scannable, single-column and structured resume layouts optimized for Applicant Tracking Systems (ATS) and human recruiters, with typography/density controls. | `Proposed` | `MVP` | `OQ-RES-02` | 1. Generated documents use selectable machine-readable text, logical reading order, standard section headings, and clean page breaks rather than rasterized images. |
| `FR-RES-03` | **Resume Version History (`ResumeVersions`):** Allow users to save named, timestamped `ResumeVersions` to preserve an exact historical record of what was submitted for a specific job application or client proposal. | `Confirmed` (`ADR-004`) | `MVP` | `OQ-RES-03` | 1. Saved immutable snapshots retain exact text and item selections even when canonical `ProfessionalProfile` is updated later (`OQ-RES-03`).<br>2. Users can duplicate or restore a historical version into a new working resume draft. |
| `FR-RES-04` | **Document Export Pipeline:** Export saved resumes reliably to approved downloadable formats (ATS-friendly PDF as primary baseline; DOCX and/or hosted shareable resume view per `OQ-RES-01`). | `Confirmed` concept / `Open` format set | `MVP` | `OQ-RES-01` | 1. Export authorization verifies workspace access server-side before generating or serving signed download artifacts.<br>2. Export outputs match previewed content deterministically. |

---

### 4.11 `AI` Module (`FR-AI-*`)

Owns the provider-agnostic LLM orchestration boundary, grounded career prompts, anti-fabrication validation, human-in-the-loop suggestion lifecycle, and usage metering (`ADR-005`). Detailed state machine in [`04-Domain-Content-and-AI-Workflows.md`](04-Domain-Content-and-AI-Workflows.md).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-AI-01` | **Provider-Agnostic Day-One AI Assistance:** Deliver AI-assisted content improvement from day one behind an internal `AI` service abstraction decoupled from vendor-specific SDKs. | `Confirmed` (`ADR-005`) | `MVP` | `OQ-AI-01`, `OQ-AI-02` | 1. Core MVP workflows cover headline generation/refinement, professional summary/bio improvement, work experience impact bullet clarity, and project description polish (`OQ-AI-02`).<br>2. Switching underlying AI models/providers requires zero changes to `Profile`, `Portfolio`, or `Resume` controllers/UI. |
| `FR-AI-02` | **Mandatory Suggestion Review State Machine (`Reject / Edit / Approve`):** Persist every AI output as a separate `AISuggestion` displaying `Original Content` alongside `Suggested Content`, requiring explicit user action (`Reject`, `Edit + Approve`, or `Approve`) before updating any saved record. | `Confirmed` (`ADR-005`) | `MVP` | `OQ-AI-04` | 1. Triggering AI never mutates `ProfessionalProfile`, `Portfolio`, or `Resume` fields directly.<br>2. `Reject` marks the suggestion rejected without modifying user content.<br>3. `Approve` or `Edit + Approve` atomically updates the target draft field and records provenance metadata.<br>4. Unapproved AI suggestions can never be published to live URLs or exported in resumes. |
| `FR-AI-03` | **Strict Anti-Fabrication & Grounding Safeguards:** Constrain prompts and post-generation validators so AI outputs rely exclusively on user-supplied facts and never invent employers, job titles, dates, degrees, institutions, certifications, projects, skills, or quantitative metrics. | `Confirmed` (`ADR-005`) | `MVP` | - | 1. When a user bullet lacks metrics, AI may improve verb clarity or optionally insert an explicit user-fillable placeholder prompt in guidance notes, but must never fabricate numbers (such as "increased revenue by 42%").<br>2. Automated output checks flag or block ungrounded entity/metric hallucinations before presenting suggestions. |
| `FR-AI-04` | **AI Role-Alignment & Job Description Tailoring:** Allow users to supply a target role or job description in Resume Studio to receive grounded recommendations on which existing profile experiences, projects, and skills to prioritize and how to align phrasing truthfully. | `Proposed` | `Conditional on Open Question` | `OQ-RES-04`, `OQ-AI-02` | 1. Highlights factual matches and truthful gaps ("Job mentions Kubernetes; not present in your profile - add to Profile only if you have real experience") rather than inserting missing skills.<br>2. Requires explicit `Reject / Edit / Approve` before applying to `Resume`. |
| `FR-AI-05` | **Data Minimization, Quota Enforcement & Usage Metering (`AIUsage`):** Strip unnecessary PII/secrets before provider calls, enforce workspace rate limits/token budgets, and record model version, prompt version, latency, and token consumption on every call. | `Confirmed` (`ADR-005`) | `MVP` | `OQ-AI-03`, `OQ-AI-04` | 1. Only the minimum scoped profile/section fields required for the requested task are transmitted.<br>2. Requests exceeding workspace rate/quota limits fail gracefully with clear user messaging before invoking external providers. |

---

### 4.12 `Media` Module (`FR-MED-*`)

Owns workspace-scoped file uploads (avatars, project screenshots/thumbnails, certification badges, resume import files) and public vs private asset delivery (`.cursor/rules/03-security-rules.mdc`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-MED-01` | **Validated Workspace-Scoped Media Uploads:** Allow authorized workspace users to upload profile avatars and project/portfolio visuals with strict server-side validation of MIME allowlists, magic bytes, image dimensions, file size caps, and workspace storage quotas. | `Confirmed` | `MVP` | `OQ-BILL-01` | 1. Executable files, active SVG scripts (unless sanitized/rasterized), and mismatched magic-byte payloads are rejected server-side.<br>2. Every `MediaAsset` is owned by a `Workspace` and scanned/sanitized against stored XSS (`Content-Disposition` / safe content types). |
| `FR-MED-02` | **Draft/Private vs Published Asset Visibility Isolation:** Serve media assets according to the visibility of their referencing presentation so private workspace uploads and unpublished portfolio images are not publicly enumerable. | `Confirmed` | `MVP` | `OQ-OPS-02` | 1. Assets attached solely to draft/unpublished portfolios or private resume imports require authenticated workspace authorization.<br>2. Only assets explicitly included in an active `PublishedVersion` are served on public CDN/delivery paths. |

---

### 4.13 `Billing` Module (`FR-BILL-*`)

Owns plan definitions, workspace/organization subscriptions, feature entitlement checks, and usage quota boundaries. **Implementation of commercial gates is strictly gated on `OQ-BILL-01..03`.**

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-BILL-01` | **Declarative Entitlement & Quota Policy Seam:** Centralize feature capability checks (max concurrent published portfolios, custom domain eligibility, AI monthly credit allowance, storage cap, B2B seat count) behind a policy interface so domain modules never hardcode pricing tiers. | `Inferred` (`ADR-001`) | `MVP` (Policy Interface Seam) | `OQ-BILL-01`, `OQ-BILL-02` | 1. Domain modules query `EntitlementService` (for example `canAttachCustomDomain(workspaceId)` or `remainingAICredits(workspaceId)`) with configurable defaults while billing remains `Open`.<br>2. Zero payment gateway SDKs or unapproved paywalls are hardcoded before `OQ-BILL-01..03` sign-off. |
| `FR-BILL-02` | **B2C & B2B Subscription Checkout and Invoicing:** Integrate approved payment gateway(s), subscription lifecycle webhooks, tax/invoice generation, and graceful downgrade handling (preserving user data if a paid subscription lapses). | `Open` | `Conditional on Open Question` | `OQ-BILL-01`, `OQ-BILL-02`, `OQ-BILL-03` | 1. Downgrade never deletes `ProfessionalProfile` or `Resume` data; premium presentation features (such as custom domains) transition gracefully per approved plan policy. |

---

### 4.14 `Analytics` Module (`FR-ANL-*`)

Owns privacy-safe engagement telemetry for published portfolios and B2B cohort readiness summaries.

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-ANL-01` | **Privacy-Safe Portfolio Engagement Insights:** Provide workspace owners with aggregate, cookieless/privacy-respecting view metrics on published portfolios (page views, referral category, top viewed project/link clicks, URL mode breakdown). | `Proposed` | `Phase-Next` | `OQ-OPS-01` | 1. Stores no invasive cross-site tracking identifiers or raw visitor PII without explicit legal basis.<br>2. Metrics are strictly scoped to the owning `Workspace`. |

---

### 4.15 `Admin` Module (`FR-ADM-*`)

Owns global platform operations, template catalog lifecycle, custom-domain/abuse moderation, and audited tenant support tooling (`ADR-003`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-ADM-01` | **Template Catalog & System Reservation Administration:** Allow `Platform Administrators` to register, deprecate, or publish new `TemplateVersions` and maintain global reserved slug/subdomain denylists. | `Proposed` | `MVP` | `OQ-PUB-02`, `OQ-TPL-04` | 1. Deprecating a template prevents new selections while keeping existing published snapshots functional.<br>2. Every admin catalog or reservation mutation writes an `Audit` log entry. |
| `FR-ADM-02` | **Abuse Moderation & Emergency Takedown:** Allow `Platform Administrators` to investigate reported public portfolios (phishing, malware links, impersonation, illegal content) and suspend a public URL/domain immediately with recorded reason codes. | `Proposed` | `MVP` | `OQ-OPS-03` | 1. Suspending a portfolio immediately blocks public serving across path, subdomain, and custom domain routes and purges caches.<br>2. Requires mandatory reason text and immutable `Audit` logging. |
| `FR-ADM-03` | **Read-Scoped Audited Support Diagnostics:** Provide `Support Administrators` with read-only diagnostic visibility into workspace publishing health, DNS verification status, and AI error states without exposing raw credentials or allowing silent mutation of user career records. | `Confirmed` (`ADR-003`) | `MVP` | - | 1. Every support inspection action requires ticket/reason context and writes an immutable `Audit` entry.<br>2. `Support Admin` role cannot edit user `ProfessionalProfile`, `Portfolio`, or `Resume` content. |

---

### 4.16 `Audit` Module (`FR-AUD-*`)

Owns append-only, tamper-evident security, administrative, publishing, AI approval, and tenancy audit records (`ADR-003`).

| ID | Requirement Title & Description | Epistemic Status | Priority | Linked OQs | Acceptance Criteria |
|---|---|---|---|---|---|
| `FR-AUD-01` | **Immutable Security & Domain Audit Trail:** Record structured, append-only audit events for authentication lifecycle changes, workspace membership/role changes, portfolio publish/unpublish actions, custom domain verification/binding changes, AI suggestion approvals, data exports/deletions, and all `Platform Admin` / `Support Admin` operations. | `Confirmed` (`ADR-003`) | `MVP` | `OQ-OPS-02` | 1. Audit entries capture timestamp (UTC), actor `userId` and role scope, target `workspaceId` and resource ID, action type, correlation ID, and sanitized metadata.<br>2. Application roles have zero update/delete permissions on persisted audit records.<br>3. Secrets, passwords, tokens, and raw unredacted prompts are never written into audit payloads. |

---

## 5. Summary of Downstream Handoffs from This PRD

1. **To Phase 3 (System Architecture Design):** Select technology stack (`OQ-TECH-01..06`) capable of serving modular monolith domain boundaries (`FR-IDN`..`FR-AUD`), three-mode host/path portfolio routing (`FR-PUB-02..04`), deterministic resume export (`FR-RES-04`), and provider-agnostic AI adapters (`FR-AI-01..05`).
2. **To Phase 4 (Database Design):** Normalize schemas around `Workspace` foreign-key scoping (`INV-01`), canonical `ProfessionalProfile` entities (`FR-PROF-01..05`), immutable `PublishedVersions` (`FR-PUB-01`) and `ResumeVersions` (`FR-RES-03`), `AISuggestions` + `AIUsage` (`FR-AI-02..05`), and append-only `AuditLogs` (`FR-AUD-01`).
3. **To Phase 5 (API Design) & Phase 6 (UI/UX):** Expose explicit endpoints and accessible review interfaces for side-by-side AI suggestion approval, lossless template switching, DNS challenge verification, and workspace-isolated authoring.
