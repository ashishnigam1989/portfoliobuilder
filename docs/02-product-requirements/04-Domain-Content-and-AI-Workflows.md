# Phase 2: Domain Content Taxonomy, Presentation Rules, and AI Workflows

**Document ID:** `DOC-P2-04`  
**Phase:** Phase 2 - Product Discovery & Detailed Requirements  
**Status:** `Proposed` (Submitted for Phase 2 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Governance:** [`ADR-004`](../00-project-management/01-Architecture-Decision-Log.md#adr-004-separation-of-professional-profile-source-of-truth-from-portfolio-and-resume-presentations), [`ADR-005`](../00-project-management/01-Architecture-Decision-Log.md#adr-005-day-one-ai-assistance-with-provider-abstraction-and-mandatory-user-approval), [`ADR-006`](../00-project-management/01-Architecture-Decision-Log.md#adr-006-multi-mode-portfolio-publishing-path-url-subdomain-custom-domain)

---

## 1. Domain Separation, Reference Architecture, and Override Semantics (`ADR-004`)

Portfolio Builder enforces a strict three-layer separation between **Canonical Career Facts** (`ProfessionalProfile`), **Visual Web Presentations** (`Portfolio` + `Templates` + `PublishedVersion`), and **Role-Targeted Document Presentations** (`Resume` + `ResumeVersion`).

### 1.1 Canonical Data Flow and Presentation Projection

| Concern | `ProfessionalProfile` (Source of Truth) | `Portfolio` (Web Presentation) | `Resume` (Document Presentation) |
|---|---|---|---|
| **Primary Purpose** | Authoritative, presentation-agnostic structured record of career history and identity. | Interactive, branded web presence across path, subdomain, and custom domain URLs. | Concise, role-targeted, ATS-readable professional document with version history. |
| **Owned Data** | Identity, contact preferences, headline, bio, experiences, educations, skills, projects, certifications, achievements, social links. | `templateId`, `templateVersion`, theme tokens, section order/visibility, selected profile entity IDs, optional portfolio-scoped text overrides, SEO settings, URL/domain bindings. | `resumeLayoutId`, target role metadata, section order, curated profile entity/bullet IDs, optional resume-scoped text overrides, export preferences. |
| **Mutability vs Snapshots** | Mutable canonical workspace draft. | Mutable `Portfolio` draft + immutable `PublishedVersion` snapshots on explicit publish (`ADR-006`, `OQ-PUB-03`). | Mutable working `Resume` configuration + immutable `ResumeVersion` snapshots on explicit version save (`OQ-RES-03`). |
| **Effect of Template / Layout Switch** | Zero impact on `ProfessionalProfile`. | Re-renders selected profile items + compatible overrides under new `Template` with zero data loss (`INV-04`). | Re-renders selected profile items + overrides under new `Resume` layout with zero data loss (`INV-04`). |

### 1.2 Presentation Override Precedence Contract (`Proposed` Baseline, Coordinated with `OQ-PROF-03`)

To allow tailoring a `Portfolio` (for example conversational narrative) or `Resume` (for example dense role-specific phrasing) without corrupting canonical career facts:

1. **Default Inheritance:** By default, every selected item in a `Portfolio` or `Resume` reads its fields directly from `ProfessionalProfile` by entity ID.
2. **Scoped Override:** When a user customizes a headline, summary, or item description inside a specific `Portfolio` or `Resume`, the editor offers an explicit choice (`OQ-PROF-03`):
   - **Keep as Presentation Override (Default Safe Behavior):** Saves override metadata only on that `PortfolioSection` / `ResumeSection`; canonical `ProfessionalProfile` remains unchanged.
   - **Promote to Canonical Profile:** Explicitly updates the underlying `ProfessionalProfile` field when the improvement is universally true across presentations.
3. **Reset to Canonical:** Users can clear any presentation override at any time to restore live inheritance from `ProfessionalProfile`.

---

## 2. Canonical `ProfessionalProfile` Entity and Field Taxonomy (`Proposed` for `OQ-PROF-01`)

All entities below are scoped to `workspaceId` (`INV-01`). Physical column types, JSON/AST formatting (`OQ-PROF-04`), and workspace-to-profile cardinality (`OQ-WS-03`) will be finalized in Phase 4 Database Design following Engineering Lead review of `OQ-PROF-01..04`.

### 2.1 Profile Root (`ProfessionalProfile`)

| Logical Field | Cardinality / Type | Requirement | Validation & Privacy Rules |
|---|---|---|---|
| `fullName` / `displayName` | Single string (`1..120` chars) | Required to publish | Trimmed, control characters stripped; supports international Unicode names (`OQ-PROD-04`). |
| `headline` | Single string (`1..180` chars) | Recommended (Required to publish) | Concise professional identity line (for example "Final-Year CS Student & ML Researcher" or "Independent Brand Strategist"). |
| `careerStage` / `primaryPersona` | Enum / tag | Optional | Guides completeness hints and template recommendations (`Student`, `Fresher`, `Professional`, `Developer`, `Designer`, `Freelancer`, `Consultant`, `Founder`, `Other`). |
| `summary` / `bio` | Structured rich text / plain text (`<= 3,000` chars) | Optional | Sanitized against XSS (`FR-CMS-02`). |
| `location` | Structured (`city`, `region`, `country`, `remotePreference`) | Optional | Public visibility toggleable per presentation so street addresses are never inadvertently published. |
| `contactPreferences` | Structured (`publicEmail`, `phone`, `preferredContactMethod`, `availabilityStatus`, `ctaLabel`, `ctaUrl`) | Optional | `phone` and `publicEmail` default to private/hidden on public web portfolios unless explicitly toggled visible by the user. |
| `avatarMediaId` | Reference to `MediaAsset` | Optional | Must belong to the same `Workspace` (`FR-MED-01`). |

### 2.2 Work, Internship, Freelance & Venture Experience (`Experience`)

Designed inclusively so internships, freelance practices, consulting engagements, leadership roles, and founded ventures fit cleanly alongside full-time employment (`FR-PROF-02`).

| Logical Field | Type | Requirement | Validation Rules |
|---|---|---|---|
| `engagementType` | Enum (`FullTime`, `PartTime`, `Internship`, `Freelance`, `Consulting`, `FounderVenture`, `Volunteer`, `Apprenticeship`) | Required | Prevents employee-only assumptions across student, freelancer, consultant, and founder personas. |
| `roleTitle` | String (`1..140` chars) | Required | Non-empty trimmed string. |
| `organizationName` | String (`1..160` chars) | Required | Employer, client category/name, institution, or venture name. |
| `organizationUrl` / `location` | URL / String | Optional | Validated `https://` or `http://` scheme only. |
| `startDate` / `endDate` / `isCurrent` | Year-Month (`YYYY-MM`) + boolean | `startDate` required | If `isCurrent = true`, `endDate` must be null; otherwise `endDate >= startDate`. |
| `summary` | Sanitized narrative (`<= 1,500` chars) | Optional | Context of role, mandate, or practice. |
| `highlights` | Ordered list of bullet strings (`0..20` items, `<= 400` chars each) | Optional | Individual bullet IDs preserved so `Resumes` can cherry-pick top bullets per role. |
| `skillIds` | References to `ProfileSkill` | Optional | Must belong to same `Workspace`. |

### 2.3 Education & Academic Training (`Education`)

| Logical Field | Type | Requirement | Validation Rules |
|---|---|---|---|
| `institutionName` | String (`1..160` chars) | Required | College, university, school, or training academy. |
| `credentialType` / `degree` | String (`1..140` chars) | Required | Degree, diploma, bootcamp program, or fellowship. |
| `fieldOfStudy` | String (`1..140` chars) | Optional | Major, specialization, or discipline. |
| `startDate` / `endDate` / `isCurrent` | Year-Month (`YYYY-MM`) + boolean | Optional / Recommended | Supports expected graduation dates for current students (`P-B2C-01`). |
| `gradeOrHonors` | String (`<= 80` chars) | Optional | GPA, percentage, classification, or academic distinction; optional visibility per presentation. |
| `courseworkAndActivities` | Ordered list / text (`<= 1,500` chars) | Optional | Enables students and freshers to showcase relevant coursework, labs, societies, and thesis topics. |

### 2.4 Projects, Case Studies & Client Engagements (`Project`)

| Logical Field | Type | Requirement | Validation Rules |
|---|---|---|---|
| `title` | String (`1..160` chars) | Required | Project, case study, research work, design artifact, or client engagement title. |
| `projectCategory` | Enum (`Software`, `DesignCaseStudy`, `AcademicCapstone`, `Research`, `ClientEngagement`, `BusinessCase`, `CreativeWork`, `Other`) | Optional | Adapts labels across developers, designers, students, consultants, and freelancers. |
| `roleOrContribution` | String (`<= 140` chars) | Optional | Clarifies individual responsibility in team or client projects. |
| `Problem / Approach / Outcome` or `summary` + `highlights` | Structured narrative + ordered bullets | Recommended | Supports both concise developer/student cards and deep designer/consultant case studies. |
| `links` | Typed URLs (`LiveDemo`, `SourceRepo`, `CaseStudyDoc`, `VideoDemo`, `Publication`) | Optional | Strict scheme allowlist (`https://`, `http://`); blocks `javascript:`/`data:` URIs. |
| `mediaAssetIds` | Ordered list of `MediaAsset` IDs (`0..10`) | Optional | Same-workspace check enforced server-side. |
| `skillIds` / `startDate` / `endDate` | References + dates | Optional | Chronological validation when dates provided. |

### 2.5 Skills (`Skill` / `ProfileSkill`), Certifications (`Certification`), Achievements (`Achievement`), and Social Links (`SocialLink`)

| Entity | Canonical Fields | Key Validation & Presentation Rules |
|---|---|---|
| `ProfileSkill` | `name` (`1..80` chars), `category` (for example `Programming`, `Design Tools`, `Domain Expertise`, `Languages`, `Soft Skills`), `proficiencyLevel` (optional enum), `yearsExperience` (optional), `sortOrder` | Case-insensitive deduplication within a profile; proficiency badges optional on portfolios and typically omitted or grouped cleanly on ATS resumes. |
| `Certification` | `name` (`1..160` chars), `issuingOrganization` (`1..160` chars), `issueDate`, `expirationDate` (optional), `credentialId` (optional), `credentialUrl` (optional), `badgeMediaId` (optional) | `expirationDate >= issueDate` when present; `credentialUrl` restricted to valid `https://`/`http://`. |
| `Achievement` | `title` (`1..160` chars), `category` (`Award`, `Publication`, `Patent`, `Speaking`, `Competition`, `Scholarship`, `Leadership`, `Community`), `issuerOrVenue`, `date`, `description` (`<= 800` chars), `url` | Supports cross-industry credibility (academic awards, patents, conference talks, hackathon wins, press features). |
| `SocialLink` | `platform` (`LinkedIn`, `GitHub`, `Behance`, `Dribbble`, `Medium`, `Substack`, `YouTube`, `GoogleScholar`, `Kaggle`, `X`, `CustomWebsite`, `Other`), `label`, `url`, `sortOrder` | Strict URL validation (`https://`/`http://`); safe `rel="noopener noreferrer"` rendering on public templates. |

---

## 3. `Portfolio`, Versioned `Templates`, and Publishing Workflows (`ADR-004`, `ADR-006`)

### 3.1 Starter Template Categories & Schema Contract (`Proposed` for `OQ-TPL-01..04`)

Templates are schema-driven presentation packages rather than bespoke per-user codebases:

1. **Audience Persona Coverage (`OQ-TPL-01`):** Template catalog categorizes layouts across `Student & Fresher`, `Software Developer`, `Product & Visual Designer`, `Working Professional & Executive`, `Freelancer & Agency`, `Consultant & Advisor`, `Business Owner / Founder`, and `Minimal General`.
2. **Standardized Section Slot Contract:** Every template declares support for canonical slots (`Hero`, `About/Summary`, `Experience`, `Projects/CaseStudies`, `Skills`, `Education`, `Certifications`, `Achievements`, `Contact/CTA`, `SocialFooter`).
3. **Zero-Data-Loss Template Switching (`INV-04`):** Because section slots bind to canonical `ProfessionalProfile` entity IDs and normalized override payloads, switching `templateId` remaps all canonical sections deterministically without dropping user records.
4. **Theme Token Guardrails (`OQ-TPL-03`):** Customizations bind to structured tokens (`colorPaletteId`, `accentColor` contrast-checked, `headingFontId`, `bodyFontId`, `layoutDensity`, `colorMode`) rather than raw user-injected CSS/JS.

### 3.2 Draft vs Immutable `PublishedVersion` Lifecycle (`Confirmed` via `ADR-006`)

```text
[ProfessionalProfile] + [Portfolio Draft Config] + [Pinned Template vX.Y.Z]
                               │
                               ▼  (Explicit User Action: Publish / Republish)
       [Server Validation: AuthZ + Slug/Domain Active + Zero Pending AI Text]
                               │
                               ▼
       [PublishedVersion #N Created (Immutable JSON/Projection Snapshot)]
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
platform.com/{slug}    {slug}.platform.com     www.{custom-domain}
                                              (Requires Verified DNS + Active TLS)
```

### 3.3 Multi-Mode URL Resolution & Reservation Rules (`Confirmed` via `ADR-006`)

| URL Mode | Pattern | Activation Prerequisites | Security & Collision Controls |
|---|---|---|---|
| **Mode A: Path URL** | `https://{platform-domain}/{slug}` | Validated unique `slug` + active `PublishedVersion` | Lowercase alphanumeric + single internal hyphens (`3..40` chars proposed, `OQ-PUB-02`); strict server blocklist for system routes (`www`, `api`, `app`, `admin`, `auth`, `login`, `signup`, `register`, `logout`, `dashboard`, `workspace`, `workspaces`, `profile`, `portfolios`, `resumes`, `templates`, `static`, `assets`, `media`, `cdn`, `docs`, `blog`, `pricing`, `support`, `status`, `health`, `webhooks`, `terms`, `privacy`, `abuse`, `.well-known`, `robots.txt`, `sitemap.xml`, `favicon.ico`). |
| **Mode B: Platform Subdomain** | `https://{slug}.{platform-domain}` | Validated unique `slug` + wildcard TLS + active `PublishedVersion` | Shares namespace with Mode A `slug` (`Proposed` 1:1 handle consistency to prevent impersonation across `platform.com/alice` vs `alice.platform.com`, confirmable in `OQ-PUB-02`); blocks reserved infrastructure subdomains (`www`, `api`, `app`, `admin`, `auth`, `static`, `cdn`, `mail`, `smtp`, `imap`, `docs`, `status`, `staging`, `dev`, `preview`, `billing`, `support`). |
| **Mode C: Custom Domain** | `https://www.{custom-domain}` (and/or apex per `OQ-PUB-04`) | Entitlement check (`OQ-BILL-01`) + Cryptographic DNS TXT ownership verification + CNAME/A routing check + Provisioned TLS + active `PublishedVersion` | Unique workspace-scoped verification challenge token (`_portfoliobuilder-verify.{domain}`); rejects platform-owned suffixes; blocks activation while unverified; revokes routing/TLS immediately on domain detachment to prevent subdomain takeover (`ADR-006`). |

---

## 4. `Resume` Presentation, Layout, and Versioning Workflows (`ADR-004`)

### 4.1 Independent Resume Presentation Model
A `Resume` is a role-specific career document configuration owned by a `Workspace` and backed by `ProfessionalProfile`:
- **Curated Subset Selection:** Users select only relevant `Experiences`, individual `Experience.highlights` bullets, `Projects`, `Skills`, `Educations`, `Certifications`, and `Achievements` for a target role (`FR-RES-01`).
- **Independent Section Ordering:** A student resume can place `Education -> Projects -> Skills -> Experience`, whereas a senior professional resume derived from the same profile places `Summary -> Experience -> Skills -> Certifications -> Education`.
- **ATS-First Structural Integrity (`FR-RES-02`):** Resume layouts avoid multi-column floating tables, skill progress-bar graphics that confuse parsers, or rasterized text images, ensuring reliable parsing by enterprise ATS platforms (`OQ-RES-02`).
- **Immutable `ResumeVersion` History (`FR-RES-03`, `OQ-RES-03`):** Saving a `ResumeVersion` freezes the exact rendered field values, layout version, and role label (for example `"v3 - Staff Backend Role - Dec 2026"`) so historical job application records never mutate silently when the user later updates their `ProfessionalProfile`.

---

## 5. Day-One AI Capabilities, State Machine, and Safety Guardrails (`ADR-005`)

### 5.1 Supported Day-One & Extensible AI Capabilities (`Proposed` Mapping for `OQ-AI-02`, `OQ-RES-04`)

| Capability Key | Target Domain Entity | Grounded Input Context Sent to Provider Adapter | Expected Output Structure | Proposed Tier |
|---|---|---|---|---|
| `AI_IMPROVE_HEADLINE` | `ProfessionalProfile.headline` / `Portfolio` override | Current headline, `careerStage`, top skills, most recent role/degree title | 1-3 concise candidate headlines (`<= 180` chars) | `MVP` |
| `AI_IMPROVE_SUMMARY` | `ProfessionalProfile.summary` / `Portfolio` or `Resume` summary | Current draft summary + selected factual titles, skills, education, and project headlines | Structured candidate summary matching requested tone (`Concise`, `Professional`, `Entry-Level`, `Executive`) | `MVP` |
| `AI_POLISH_EXPERIENCE_BULLETS` | `Experience.highlights` / `Experience.summary` | Specific `Experience` record (`roleTitle`, `organizationName`, `engagementType`, existing user-written bullets/notes) | Improved action-oriented bullets preserving strictly supplied facts + optional non-saved coaching hints | `MVP` |
| `AI_POLISH_PROJECT_DESCRIPTION` | `Project` narrative / highlights | Specific `Project` record (`title`, `projectCategory`, `roleOrContribution`, user notes, linked skills) | Clear problem-approach-contribution phrasing grounded in user input | `MVP` |
| `AI_TAILOR_RESUME_TO_ROLE` | `Resume` selection & bullet overrides | User-pasted target role/job description + workspace `ProfessionalProfile` items | Grounded item relevance ranking + truthful bullet phrasing suggestions + explicit missing-skill gap advisory | `Conditional on OQ-RES-04` |

### 5.2 Formal `AISuggestion` State Machine (`Confirmed` via `ADR-005`)

Every AI generation operation executes through explicit server-persisted states:

| State | Entry Condition | Allowed Transitions | Invariant Guarantee |
|---|---|---|---|
| `REQUESTED` | Authorized workspace user triggers AI action and passes rate/quota check. | `-> PENDING_REVIEW` (on valid grounded output)<br>`-> FAILED` (on provider error, timeout, or anti-fabrication rejection) | Target `ProfessionalProfile` / `Portfolio` / `Resume` field is untouched. |
| `PENDING_REVIEW` | Provider response passes schema and anti-fabrication validators; `AIUsage` recorded. | `-> APPROVED` (user accepts suggestion verbatim)<br>`-> EDITED_AND_APPROVED` (user modifies suggestion and accepts)<br>`-> REJECTED` (user dismisses)<br>`-> SUPERSEDED` / `EXPIRED` (new suggestion requested on same target or TTL elapsed per `OQ-AI-04`) | **Never** rendered on public `Portfolios`, **never** exported in `Resumes`, and **never** overwrites saved user text while in `PENDING_REVIEW`. |
| `APPROVED` | User explicitly clicks `Approve`. | Terminal state for this `AISuggestion`. | Target draft field updated atomically inside user's `Workspace`; `AuditLog` / provenance recorded. |
| `EDITED_AND_APPROVED` | User edits suggested text in review UI and clicks `Save & Approve`. | Terminal state for this `AISuggestion`. | User-edited text persisted to target draft field; both suggested text and final approved delta recorded per retention policy (`OQ-AI-04`). |
| `REJECTED` | User clicks `Reject` / `Discard`. | Terminal state for this `AISuggestion`. | Target field remains strictly unchanged. |
| `FAILED` | Provider timeout, upstream error, or post-generation anti-fabrication check failure. | Terminal state. | Safe error returned; zero mutation to user records; failed validation reason logged internally for tuning. |

### 5.3 Strict Zero-Fabrication Guardrails (`Confirmed` via `ADR-005`)

To guarantee `INV-07` (AI never invents qualifications, employers, degrees, certifications, projects, skills, or metrics):

1. **Pre-Call Fact Requirement:** AI improvement actions require non-empty user-supplied source facts (for example existing bullet notes, role title, or project summary). "Generate a complete fake work history" or empty-context generation requests are rejected at input validation.
2. **Grounded System Instructions:** Prompt templates inside the `AI` module explicitly instruct the model to treat the supplied JSON snapshot of user facts as a closed world, prohibiting introduction of unstated company names, institutions, credentials, technologies, dates, team sizes, percentages, currency figures, or awards.
3. **Post-Generation Anti-Fabrication Validator:** Before an output can enter `PENDING_REVIEW`, deterministic server-side validation checks:
   - **Numeric / Metric Hallucination Check:** Any newly introduced numbers, percentages (`%`), multipliers (`2x`, `10x`), or currency amounts not present in the source input are rejected or stripped unless formatted explicitly inside a separate non-persisted `Coaching Tip` (such as *"Tip: If you measured latency reduction, consider adding the exact metric you achieved"*).
   - **Named Credential / Entity Check:** Blocks ungrounded insertion of degrees, certifications, or employer titles absent from the source context.
   - **Schema & Length Bounds:** Enforces strict structured output schemas and field character limits.
4. **Prompt Injection & Data Minimization Hygiene:**
   - User-provided strings and pasted job descriptions are delimited as untrusted data blocks so prompt-injection payloads cannot override anti-fabrication rules or exfiltrate system prompts.
   - Only fields strictly necessary for the single field/section operation are sent to the external AI provider; passwords, tokens, private phone numbers, billing metadata, and other workspaces' data are never included (`FR-AI-05`).
5. **Metering & Quota Hooks (`AIUsage`):** Every provider invocation logs `workspaceId`, `userId`, `capabilityKey`, `promptTemplateVersion`, `providerKey`, `modelId`, `inputTokens`, `outputTokens`, `latencyMs`, and `outcomeStatus` to enforce workspace quotas (`OQ-AI-03`) and track unit economics (`BO-08`).
