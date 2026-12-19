# Phase 2: Personas, Audience Segments, and End-to-End User Journeys

**Document ID:** `DOC-P2-02`  
**Phase:** Phase 2 - Product Discovery & Detailed Requirements  
**Status:** `Proposed` (Submitted for Phase 2 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`01-Product-Requirements-Document.md`](01-Product-Requirements-Document.md), [`03-Roles-and-Permissions-Matrix.md`](03-Roles-and-Permissions-Matrix.md), [`04-Domain-Content-and-AI-Workflows.md`](04-Domain-Content-and-AI-Workflows.md)

---

## 1. Audience Segmentation Strategy

Portfolio Builder serves a broad cross-industry market rather than exclusively software engineers (`Confirmed`). To prevent narrow technical assumptions in schemas, templates, onboarding copy, or AI prompts, personas are structured across **B2C Individual Career Stages**, **B2B Institutional & Enterprise Buyers/Operators**, **Platform Operations**, and **External Consumers**.

### 1.1 Rollout Cohort Prioritization

| Segment Tier | Target Audiences | Epistemic Status | Strategic Rationale |
|---|---|---|---|
| **Initial Validation Cohort** | Students, Freshers / Recent Graduates, and IT / Digital Working Professionals | `Proposed` (Baseline Sec. 3) | High urgency for portfolios and role-targeted resumes; fast feedback loop on onboarding, AI phrasing polish, and path/subdomain publishing. |
| **Broad B2C Market** | Software Developers, Designers / Creatives, Non-Tech Working Professionals, Freelancers, Independent Consultants, Small Business Owners / Founders | `Confirmed` | Requires cross-domain profile sections (case studies, services, certifications, ventures, visual media) and verified custom domains (`www.username.com`). |
| **B2B Institutional & Enterprise Market** | Colleges, Universities, Training Institutes / Bootcamps, Placement Cells, Companies / Consulting Agencies, Career Coaches / Reviewers | `Confirmed` direction / `Proposed` phasing (`OQ-B2B-01..04`) | High-volume cohort onboarding, standardized institutional quality, aggregate placement/readiness tracking, and shared B2B subscriptions. |

---

## 2. Detailed Persona Catalog (`P-*`)

### 2.1 B2C Individual Personas (`P-B2C-01` .. `P-B2C-08`)

| Persona ID | Persona & Archetype | Career Context & Goals | Core Pain Points Today | Critical Portfolio Builder Capabilities |
|---|---|---|---|---|
| `P-B2C-01` | **Aarav - Final-Year College Student** | Preparing for campus placements, internships, and capstone showcases with zero full-time corporate employment history. | Blank-page anxiety; resume templates penalize lack of work history; academic projects are scattered across GitHub/slides/PDFs. | Guided onboarding without mandatory work history (`FR-PROF-02`); coursework/project/hackathon modeling; grounded AI bullet clarity (`FR-AI-01..03`); instant free URL (`platform.com/aarav`). |
| `P-B2C-02` | **Meera - Fresher / Recent Graduate** | Applying simultaneously to 3-4 adjacent entry-level roles (such as Data Analyst, Business Analyst, Associate PM). | Manually editing 5 Word files causes version chaos; generic website builders take days to style and break on mobile. | Central `ProfessionalProfile` (`FR-PROF-01`); multiple role-targeted `Resumes` + `ResumeVersions` (`FR-RES-01..03`); clean mobile-ready starter templates (`FR-TPL-01`). |
| `P-B2C-03` | **Rohan - Mid-to-Senior Working Professional** | 6+ years across operations, finance, product, or marketing; selectively exploring leadership roles while maintaining an authoritative online profile. | Outdated resume every 2 years; wants executive polish without AI inventing exaggerated metrics; needs privacy control while employed. | Canonical career timeline; grounded AI executive summary refinement (`FR-AI-02..03`); `noindex` or unlisted sharing controls (`FR-PORT-04`, `FR-PUB-05`); lossless template refresh (`FR-PORT-03`). |
| `P-B2C-04` | **Kabir - Software Developer / Technical Specialist** | Builds open-source tools, system architectures, and engineering projects; applies to specialized engineering roles. | Tired of maintaining bespoke portfolio codebases just to update one job or project; still wants crisp technical aesthetic and custom domain. | Developer-focused structured templates (`FR-TPL-01..02`); repository/demo project links; custom domain (`www.kabir.dev`) or subdomain (`kabir.platform.com`) (`FR-PUB-03..04`); ATS-clean engineering resume (`FR-RES-02`). |
| `P-B2C-05` | **Ananya - Product / Visual Designer** | Showcases visual case studies, problem-process-outcome narratives, and interactive prototypes alongside an ATS-readable resume. | Visual portfolios fail ATS parsers when exported as PDFs; maintaining separate Figma/Webflow site + Word resume causes constant drift. | Validated high-quality media galleries (`FR-MED-01..02`); rich case-study `Projects` (`FR-PROF-01`); decoupled visual `Portfolio` + clean structured `Resume` (`ADR-004`). |
| `P-B2C-06` | **Vikram - Independent Freelancer** | Pitches services (copywriting, design, full-stack dev, marketing) to prospective clients with social proof and clear inquiry CTAs. | Needs credible custom-domain web presence (`www.vikramstudio.com`) fast, plus tailored capability one-pagers/resumes per client pitch. | Service/client project highlights (`FR-PROF-02`); verified custom domain (`FR-PUB-04`); presentation-scoped copy overrides (`FR-PROF-05`). |
| `P-B2C-07` | **Priya - Domain / Management Consultant** | Advises enterprise clients across strategy, legal, healthcare, or HR; transitions from corporate executive to independent practice. | Needs understated, trustworthy executive credibility, domain branding, and tailored engagement bios/CVs for RFP responses. | Executive/consultant templates (`FR-TPL-01`); multiple `Portfolios` or `Resumes` curated per practice area (`FR-PORT-01..02`, `FR-RES-01`); strict zero-fabrication AI (`FR-AI-03`). |
| `P-B2C-08` | **Dev - Small Business Owner / Solo Founder** | Represents personal founder credibility, venture milestones, speaking/media credentials, and advisory background. | Standard resume builders assume employee-only careers; full CMS platforms are overkill to maintain. | Inclusive venture/achievement entities (`FR-PROF-02`); custom domain (`FR-PUB-04`); draft-safe updates that never break live founder page (`FR-PUB-01`). |

### 2.2 B2B, Reviewer, Operations, and Visitor Personas (`P-B2B-*`, `P-OPS-*`, `P-EXT-*`)

| Persona ID | Persona & Archetype | Role & Goals | Key Concerns | Critical Capabilities |
|---|---|---|---|---|
| `P-B2B-01` | **Dr. Nair - University / Bootcamp Placement Director** | Onboards 300-2,000 graduating students per batch; tracks portfolio/resume readiness ahead of employer drives. | Bulk invite friction; inconsistent student resume quality; ensuring students keep their profiles after graduation without leaking institutional admin privileges. | Bulk cohort onboarding (`FR-ORG-02`); readiness analytics (`FR-ORG-04`); clear personal ownership continuity (`FR-ORG-03`, `OQ-B2B-01`). |
| `P-B2B-02` | **Sonia - Consulting Firm / Agency Talent Operations Lead** | Manages standardized consultant profiles and capability resumes for client proposals across a 50-200 person company. | Slow manual CV formatting before client pitches; tenant data security; centralized seat billing. | Organization workspace boundaries (`FR-ORG-01`, `ADR-003`); branded templates (`OQ-B2B-03`); server-side tenant isolation (`FR-AUTHZ-01`). |
| `P-B2B-03` | **Neha - Career Coach / Cohort Reviewer** | Reviews student or client profiles, portfolios, and resumes to suggest improvements before publication or job applications. | Reviewing emailed PDFs is slow and disconnected; reviewers must not accidentally delete or publish a user's live identity. | Scoped reviewer permissions (`FR-AUTHZ-03`, `OQ-WS-04`, `OQ-B2B-02`); draft preview access without destructive ownership rights. |
| `P-OPS-01` | **Arjun - Platform / Support Administrator** | Operates template lifecycle, investigates custom-domain/DNS support tickets, and moderates phishing/abuse reports. | Needs diagnostic visibility without violating tenant privacy or mutating user content; requires fast emergency URL takedown. | Read-scoped audited support view (`FR-ADM-03`); template/reservation admin (`FR-ADM-01`); audited abuse suspension (`FR-ADM-02`, `FR-AUD-01`). |
| `P-EXT-01` | **Hiring Manager / Recruiter / Prospective Client** | Opens a shared portfolio link (`platform.com/meera`, `kabir.platform.com`, or `www.vikramstudio.com`) or downloads a submitted resume. | Slow-loading pages, broken mobile layouts, misleading AI-inflated claims, or unindexed/broken links. | Fast edge-ready published snapshots (`FR-PUB-01`, `NFR-PERF-01`); WCAG AA mobile-first templates (`NFR-A11Y-01`); ATS-clean exports (`FR-RES-02`). |

---

## 3. End-to-End User Journeys and Workflows (`UJ-01` .. `UJ-10`)

Every journey below traces explicit system boundaries across `Workspace`, `ProfessionalProfile`, `Portfolio`, `Resume`, and `AI`.

---

### `UJ-01`: Individual Registration, Workspace Provisioning & Guided Career Discovery

- **Classification:** `Proposed` (implementing `Confirmed` `ADR-003` & `ADR-004` boundaries)
- **Primary Actors:** `P-B2C-01..08` (All B2C Personas)
- **Linked Requirements & OQs:** `FR-IDN-01..03`, `FR-WS-01`, `FR-PROF-01..03`, `FR-CMS-01`; `OQ-WS-01..03`
- **Preconditions:** Visitor is unauthenticated on the platform registration page.

#### Main Success Flow
1. User submits registration credentials (or approved OAuth method per `OQ-WS-01`) and verifies email ownership.
2. Server atomically creates `User`, provisions a default personal `Workspace`, assigns `Workspace Owner` membership, and initializes an empty `ProfessionalProfile` scoped to that `Workspace`.
3. Guided onboarding prompts the user to select their current career context (for example `Student / Fresher`, `Working Professional`, `Developer / Designer`, `Freelancer / Consultant`, `Business Owner`) to tailor suggested sections and starter templates without restricting future changes.
4. User enters foundational career identity facts (Display Name, Headline, Short Bio/Summary, and at least 1-2 core entries such as Education, Experience, Projects, or Skills) or chooses reviewed resume import (`UJ-02`).
5. User claims or previews an available handle/slug (`username`) validated against reserved words (`FR-PUB-02..03`) and lands on the Workspace Dashboard with a live Profile Completeness checklist (`FR-PROF-03`).

#### Alternative & Failure Paths
- **Duplicate Email or Handle Collision:** Server returns structured validation feedback; handle suggestions are offered without leaking private account details.
- **Skip Guided Wizard:** User may skip directly to the Workspace Dashboard at any step; partial progress is saved in `ProfessionalProfile` without publishing anything publicly.

#### Postconditions & Invariants
- `User` owns an isolated `Workspace`; zero portfolio URLs are public until explicit `Publish` (`INV-05`).

---

### `UJ-02`: Central `ProfessionalProfile` Authoring, Media Upload & Reviewed Import

- **Classification:** `Confirmed` concept (`ADR-004`) / `Proposed` import flow (`OQ-PROF-02`)
- **Primary Actors:** `P-B2C-01..08`
- **Linked Requirements & OQs:** `FR-PROF-01..04`, `FR-CMS-02`, `FR-MED-01..02`; `OQ-PROF-01..04`
- **Preconditions:** Authenticated user holds write permission (`Workspace Owner` or authorized `Editor`) in the active `Workspace`.

#### Main Success Flow
1. User opens the `ProfessionalProfile` Editor inside their `Workspace`.
2. **Optional Import Path (`Conditional on OQ-PROF-02`):**
   - User uploads an existing PDF/DOCX resume via the `Media` upload endpoint (`FR-MED-01`).
   - System validates file MIME/magic bytes/size, extracts candidate structured entities (`Experience`, `Education`, `Skill`, `Project`, `Certification`), and displays a **Staged Import Review Screen**.
   - User edits, unchecks, or confirms extracted items; only confirmed items are written to `ProfessionalProfile`.
3. **Structured Authoring Path:**
   - User adds/edits structured entries across `Experiences`, `Educations`, `Skills`, `Projects`, `Certifications`, `Achievements`, and `SocialLinks`.
   - User uploads a profile avatar or project visual (`FR-MED-01`); asset is stored privately under workspace scope until published (`FR-MED-02`).
4. Server validates schema rules, sanitizes formatted narrative text (`FR-CMS-02`), saves canonical `ProfessionalProfile` records with stable entity IDs, and updates the completeness score.

#### Alternative & Failure Paths
- **Invalid Media Payload:** Disallowed MIME type, oversized upload, or corrupted file is rejected server-side with a clear error message.
- **Already-Published Portfolio Exists:** Saving edits to `ProfessionalProfile` updates draft previews (`UJ-04`) while leaving existing live `PublishedVersion` snapshots untouched until the user explicitly republishes (`INV-05`, `OQ-PUB-03`).

---

### `UJ-03`: AI-Assisted Content Improvement (`Suggest -> Review -> Reject / Edit / Approve`)

- **Classification:** `Confirmed` (`ADR-005`)
- **Primary Actors:** `P-B2C-01..08`
- **Linked Requirements & OQs:** `FR-AI-01..03`, `FR-AI-05`, `FR-AUD-01`; `OQ-AI-01..04`
- **Preconditions:** User has entered factual draft notes or existing text in a `ProfessionalProfile`, `Portfolio` override, or `Resume` section and has remaining workspace AI quota.

```text
[Saved User Text]
       │
       ▼  (1. Explicit User Click: "Improve with AI" + Intent e.g. Clarity / Concise / Role-Aligned)
[Server AuthZ + Quota Check + Data Minimization + Grounded Prompt]
       │
       ▼  (2. Anti-Fabrication Output Validation)
[AISuggestion Created: status = PENDING_REVIEW]
       │
       ├──► User selects [Reject]         ──► Suggestion marked REJECTED; Saved User Text UNCHANGED
       ├──► User selects [Edit + Approve] ──► User modifies suggestion ──► Saved User Text UPDATED + Audited
       └──► User selects [Approve]        ──► Suggestion marked APPROVED ──► Saved User Text UPDATED + Audited
```

#### Main Success Flow
1. User clicks **Improve with AI** on a specific field or bullet group (such as Professional Summary, Experience Role Description, or Project Summary) and optionally selects tone/intent (`Concise`, `Action-Oriented`, `Executive`, `Entry-Level Clarity`).
2. Server verifies workspace authorization and AI quota (`FR-AI-05`), extracts **only** the minimal factual fields needed (stripping unrelated PII/secrets), and invokes the provider-agnostic `AI` service (`FR-AI-01`).
3. `AI` module validates output schema and anti-fabrication rules (`FR-AI-03` - verifying no new employers, degrees, dates, or invented numeric metrics were introduced), records `AIUsage`, and persists an `AISuggestion` in `PENDING_REVIEW` state.
4. Editor renders a side-by-side comparison showing **Current Saved Text** vs **AI Suggestion** (with visual diff highlights and any factual grounding notes).
5. User chooses one of three explicit actions:
   - **`Approve`:** Applies suggestion to the target field, marks `AISuggestion` as `APPROVED`, and logs provenance.
   - **`Edit + Approve`:** User edits the suggested phrasing inline, saves edited text to the target field, and marks `AISuggestion` as `EDITED_AND_APPROVED`.
   - **`Reject`:** Dismisses suggestion (`REJECTED`); target field remains byte-for-byte identical to prior saved state.

#### Alternative & Failure Paths
- **Thin Input Facts:** If user field is empty or lacks minimal facts, system prompts user for 2-3 factual bullet points rather than fabricating placeholder achievements.
- **Provider Timeout or Quota Exhausted:** System returns a non-destructive error; user's in-progress editor state is completely preserved.
- **Navigate Away Without Deciding:** Unresolved suggestion stays in `PENDING_REVIEW` (or expires per `OQ-AI-04`); saved field is never overwritten and live publishing uses only saved/approved text.

---

### `UJ-04`: `Portfolio` Creation, Customization & Zero-Data-Loss Template Switching

- **Classification:** `Confirmed` (`ADR-004`)
- **Primary Actors:** `P-B2C-01..08`
- **Linked Requirements & OQs:** `FR-TPL-01..03`, `FR-PORT-01..04`, `FR-PROF-05`, `FR-CMS-03`; `OQ-TPL-01..04`, `OQ-PROF-03`
- **Preconditions:** Authenticated user has a `Workspace` with a `ProfessionalProfile`.

#### Main Success Flow
1. User creates a new `Portfolio` and browses the `Templates` catalog filtered by persona category (for example `Developer`, `Designer`, `Student`, `Consultant`, `Business Owner`).
2. User previews templates populated live with their own `ProfessionalProfile` data and selects Template A (pinned to its current `templateVersion`).
3. User customizes presentation settings in Draft mode:
   - Toggles section visibility and reorders sections (`Summary -> Featured Projects -> Experience -> Skills -> Education -> Contact`).
   - Unchecks older or irrelevant profile entries so only curated items appear on this portfolio (`FR-PORT-02`).
   - Adjusts schema-governed theme tokens (color palette, font pair, spacing/density) (`FR-TPL-02`).
   - Optionally writes a portfolio-specific headline/intro override without overwriting canonical `ProfessionalProfile` (`FR-PROF-05`).
4. User previews desktop, tablet, and mobile views (`FR-CMS-03`).
5. **Template Switch Verification:** Later, user switches the `Portfolio` from Template A (for example Student layout) to Template B (for example Consultant layout). All `ProfessionalProfile` items, curated item selections, SEO metadata, and standard section mappings carry over automatically with zero data loss (`INV-04`, `FR-PORT-03`).

#### Postconditions & Invariants
- Canonical `ProfessionalProfile` remains untouched; any already-published version of the portfolio remains pinned to its previous template and snapshot until user explicitly clicks `Publish` / `Republish`.

---

### `UJ-05`: Multi-Mode Portfolio Publishing & Custom Domain Verification

- **Classification:** `Confirmed` (`ADR-006`)
- **Primary Actors:** `P-B2C-01..08`
- **Linked Requirements & OQs:** `FR-PUB-01..05`, `FR-MED-02`, `FR-AUD-01`; `OQ-PROD-01..03`, `OQ-PUB-01..05`, `OQ-BILL-01`
- **Preconditions:** User has a valid `Portfolio` draft and `Workspace Owner` (or publish-authorized) permissions.

#### Main Success Flow
1. **Configure URL Mode(s):**
   - **Mode A (Path URL):** User confirms available username/slug (`platform.com/ananya`) validated against reserved paths (`FR-PUB-02`).
   - **Mode B (Platform Subdomain):** User enables platform subdomain (`ananya.platform.com`) validated against reserved subdomains (`FR-PUB-03`) and sets preferred canonical URL (`Mode A` or `Mode B`).
   - **Mode C (Custom Domain):**
     1. User enters `www.ananyadesign.com` (`FR-PUB-04`).
     2. System checks entitlement (`FR-BILL-01`), verifies domain is not active in another workspace, creates a `DomainMapping` in `Pending Verification`, and generates a unique cryptographic DNS TXT ownership token + CNAME routing target.
     3. User configures DNS records at their registrar and triggers verification (or background polling verifies DNS).
     4. Once TXT/CNAME ownership is cryptographically verified, platform provisions TLS certificate and transitions domain status to `Active`.
2. **Publish Snapshot:**
   - User clicks **Publish Portfolio**.
   - Server validates readiness, ensures no unapproved AI text is injected, creates an immutable `PublishedVersion` snapshot pinning current selected profile data, presentation overrides, `templateId + templateVersion`, and public media manifest (`FR-MED-02`), activates public routing, invalidates edge caches, and writes an `Audit` log (`FR-AUD-01`).
3. **Visitor Resolution (`P-EXT-01`):**
   - Public visitor opens `platform.com/ananya`, `ananya.platform.com`, or `www.ananyadesign.com` and receives fast, responsive, SEO-clean HTML rendered strictly from the `PublishedVersion` snapshot.
4. **Subsequent Draft Edits & Unpublish:**
   - User edits their draft or `ProfessionalProfile`; live URLs continue serving `PublishedVersion v1` until user clicks **Republish** (creating `PublishedVersion v2`).
   - If user clicks **Unpublish**, public routes immediately stop serving the portfolio (`404` / unpublished state) while preserving draft data safely in the workspace.

#### Failure & Security Paths
- **Unverified Custom Domain Request:** Requests arriving with an unverified `Host` header are rejected cleanly at the edge/router and never serve another tenant's portfolio or trigger unauthorized TLS issuance.
- **Slug Rename:** Renaming a slug follows cooldown/redirect policy (`OQ-PUB-02`) to prevent immediate squatting or link hijacking.

---

### `UJ-06`: Role-Targeted `Resume` Creation, Tailoring, Versioning & Export

- **Classification:** `Confirmed` (`ADR-004`)
- **Primary Actors:** `P-B2C-01..07`
- **Linked Requirements & OQs:** `FR-RES-01..04`, `FR-AI-02..04`, `FR-PROF-05`; `OQ-RES-01..04`
- **Preconditions:** Authenticated user has populated career facts in `ProfessionalProfile`.

#### Main Success Flow
1. User navigates to **Resume Studio** and creates a new `Resume` (for example targeting `Senior Product Analyst - FinTech`).
2. User chooses an ATS-compatible `Resume` layout (`FR-RES-02`) independent of their web portfolio template.
3. User curates which `Experiences`, `Projects`, `Skills`, `Educations`, and `Certifications` from `ProfessionalProfile` to include, reorders sections (for example `Summary -> Experience -> Skills -> Projects -> Education`), and hides unrelated side projects (`FR-RES-01`).
4. **Optional AI Role Alignment (`Conditional on OQ-RES-04`):** User pastes a target job description; AI suggests bullet ordering and truthful phrasing refinements grounded strictly in existing profile facts and surfaced via `Reject / Edit / Approve` (`FR-AI-04`).
5. User optionally saves a resume-specific bullet tweak (either keeping it as a local resume override or choosing to promote it back to `ProfessionalProfile` per `FR-PROF-05`).
6. User clicks **Save Version** (`v1 - Acme FinTech Application`), creating an immutable `ResumeVersion` snapshot (`FR-RES-03`), and exports an ATS-clean PDF (or additional formats approved in `OQ-RES-01`) (`FR-RES-04`).

#### Postconditions & Invariants
- Updating `ProfessionalProfile` six months later does not corrupt historical `v1 - Acme FinTech Application`; user can create `Resume #2` for a different role from the same `ProfessionalProfile` in minutes.

---

### `UJ-07`: Lifelong Multi-Stage Career Progression Without Rebuilding Identity

- **Classification:** `Confirmed` (Product Vision Sec. 2.3)
- **Primary Actors:** `P-B2C-01` evolving through `P-B2C-02 -> P-B2C-03 -> P-B2C-06/07`
- **Linked Requirements:** `FR-PROF-01..02`, `FR-PORT-01..03`, `FR-RES-01..03`, `FR-PUB-02..04`

#### Lifecycle Flow
1. **Year 1 (Student `P-B2C-01`):** Publishes capstone projects and education at `platform.com/meera` + campus internship resume.
2. **Year 2 (Fresher `P-B2C-02`):** Adds first internship to `ProfessionalProfile`, creates two role-targeted resumes, and enables `meera.platform.com`.
3. **Year 5 (Working Professional `P-B2C-03`):** Adds two full-time roles and certifications to the same `ProfessionalProfile`, switches `Portfolio` to an Executive template (`FR-PORT-03`) with zero data migration, hides college coursework from the portfolio while keeping degree metadata, and attaches `www.meerasharma.com` (`FR-PUB-04`).
4. **Year 9 (Independent Consultant `P-B2C-07`):** Adds advisory engagements and case studies to `ProfessionalProfile`, configures consulting-focused portfolio overrides and client capability resumes - all within one continuous career record.

---

### `UJ-08`: B2B Organization Cohort Onboarding, Readiness Governance & Alumni Continuity

- **Classification:** `Proposed` (`Phase-Next` rollout atop `MVP` tenancy foundation; `OQ-B2B-01..04`)
- **Primary Actors:** `P-B2B-01` (University Placement Admin), `P-B2B-02` (Company Admin), `P-B2C-01/02` (Cohort Members)
- **Linked Requirements & OQs:** `FR-ORG-01..04`, `FR-AUTHZ-01..02`, `FR-WS-02`; `OQ-B2B-01..04`, `OQ-BILL-02`

#### Main Success Flow
1. `Organization Administrator` provisions an `Organization` account (`Class of 2027 - Computer Science & Design`) and uploads a cohort roster or configures institutional SSO (`FR-ORG-02`).
2. Invited students accept membership, provisioning or linking workspace contexts governed by clear consent and visibility disclosures.
3. Students author their `ProfessionalProfiles`, `Portfolios`, and `Resumes` using approved starter or co-branded institutional templates (`OQ-B2B-03`).
4. `Organization Administrator` monitors aggregate cohort completion rates (for example "% of cohort with complete profile + published portfolio + reviewed resume") via the B2B dashboard (`FR-ORG-04`).
5. **Graduation / Offboarding Transition (`OQ-B2B-01`):** When the cohort graduates, institutional license seats and org-specific subdomains/badges detach cleanly while alumni retain personal access to their career history in their personal workspace (`FR-ORG-03`).

---

### `UJ-09`: Mentor / Career Coach Review & Guided Feedback

- **Classification:** `Proposed` (`Conditional on OQ-WS-04` and `OQ-B2B-02`)
- **Primary Actors:** `P-B2B-03` (Reviewer / Career Coach), `P-B2C-01..03`
- **Linked Requirements & OQs:** `FR-AUTHZ-03`, `FR-CMS-03`, `FR-ORG-04`; `OQ-WS-04`, `OQ-B2B-02`

#### Main Success Flow
1. Workspace Owner (or B2B Cohort Program) grants scoped `Reviewer` access to a mentor/career coach.
2. Reviewer inspects the draft `ProfessionalProfile`, `Portfolio` preview, and `Resume` draft without exposing billing settings, custom-domain DNS secrets, or account credentials.
3. Reviewer leaves structured section feedback (or readiness sign-off in B2B placement flows) without possessing unilateral authority to overwrite canonical career facts or force public publication.
4. Workspace Owner reviews feedback, optionally uses grounded AI refinement (`UJ-03`), and publishes when ready.

---

### `UJ-10`: Platform Operations, Custom Domain Diagnostics & Abuse Moderation

- **Classification:** `Confirmed` security principle (`ADR-003`) / `Proposed` operational workflow
- **Primary Actors:** `P-OPS-01` (`Platform Administrator`, `Support Administrator`)
- **Linked Requirements & OQs:** `FR-ADM-01..03`, `FR-AUD-01`, `FR-PUB-01..04`; `OQ-OPS-03`

#### Main Success Flow
1. **Support Troubleshooting Flow (`Support Admin`):**
   - User reports custom domain `www.vikramstudio.com` stuck in `Pending Verification`.
   - `Support Admin` opens the Support Console referencing the support ticket ID, inspects read-only domain challenge telemetry (`Expected CNAME/TXT` vs `Observed DNS`), and sends remediation instructions to the user.
   - `Support Admin` cannot edit Vikram's profile or portfolio; an immutable `Audit` event records the diagnostic read (`FR-ADM-03`, `FR-AUD-01`).
2. **Abuse Takedown Flow (`Platform Admin`):**
   - Abuse report flags a public subdomain (`phish-login.platform.com`) hosting deceptive links.
   - `Platform Admin` reviews evidence, triggers **Emergency Portfolio Suspension** with mandatory reason code, immediately disabling public routing across path/subdomain/custom-domain endpoints, purging edge caches, notifying workspace owner per policy, and recording a permanent `Audit` log (`FR-ADM-02`, `FR-AUD-01`).
