# Phase 6: Onboarding, Staging-First Import, and the 18-Section Profile Editor

**Document ID:** `DOC-P6-03`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`03-Profile-Template-Portfolio-and-Resume-APIs.md`](../05-api-design/03-Profile-Template-Portfolio-and-Resume-APIs.md), [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md), [`02-Personas-and-User-Journeys.md`](../02-product-requirements/02-Personas-and-User-Journeys.md)

---

## 1. Purpose

This document specifies `UJ-01` and `UJ-02`: registration handoff into guided onboarding, a staging-first resume import that never writes canonical rows until the user commits, and the `ProfessionalProfile` editor covering all 18 career tables in `DOC-P5-03` Sec. 2.2.

`OQ-PROF-01` (exact required-field rules), `OQ-PROF-02` (whether import ships in MVP), `OQ-PROF-04` (rich-text representation), and `OQ-WS-03` (profile cardinality) stay `Open`. The screens follow the proposed taxonomy and the API. A disabled import capability hides `SCR-IMP-01` and leaves manual authoring intact.

---

## 2. Onboarding (`UJ-01`)

Onboarding runs at `/onboarding` after `POST /api/v1/auth/register` or OAuth callback has created the user, the personal workspace, and an empty primary profile. The user may skip at every step. Skip lands on `SCR-STU-02` with nothing published (`INV-05`).

| Step | Screen | Fields and actions | API |
|---|---|---|---|
| 1 | `SCR-ONB-01` Career context | Single choice: Student / Fresher, Working professional, Developer / Designer, Freelancer / Consultant, Business owner. Stored as `career_stage` / `primary_persona`. The choice reorders suggested sections. It does not delete sections. | `PATCH .../profile` with `If-Match` |
| 2 | `SCR-ONB-02` Start path | Two actions: "Enter the basics" or "Import a resume". Import is hidden when the import capability is off (`OQ-PROF-02`). | - |
| 2a | `SCR-ONB-02` Basics | `display_name` (required to continue this step), `headline` (optional here, required later to publish), short summary. At least one of education, experience, project, or skill is encouraged and skippable. | `PATCH .../profile` plus one section `POST` |
| 2b | `SCR-IMP-01` then `SCR-IMP-02` | Staging flow in Sec. 3. Commit returns to step 3. | Import endpoints |
| 3 | `SCR-ONB-03` Handle preview | Slug field with live `GET .../slugs/check`. Shows `reason_code` in plain language and `suggested_alternatives`. Does not claim the slug until the user confirms. Claiming is optional during onboarding. | `publishing_check_slug_availability`, optional `publishing_claim_or_rename_slug` |
| 4 | `SCR-ONB-04` Checklist landing | Same completeness component as the dashboard. Links into the section rail. | `GET .../profile/completeness` |

Duplicate email on register uses the API validation message. Slug collisions use `reason_code` (`INVALID_FORMAT`, `RESERVED_SYSTEM_HANDLE`, `ALREADY_CLAIMED_OR_COOLDOWN`) and never reveal which account holds a slug (`DOC-P5-04` Sec. 2.2).

Career-context suggestions (`Proposed`, overridable):

| Context | Sections placed first in the rail |
|---|---|
| Student / Fresher | Education, Projects, Skills, Experience |
| Working professional | Experience, Skills, Education, Certifications |
| Developer / Designer | Projects, Experience, Skills, Education |
| Freelancer / Consultant | Services, Projects, Experience, Testimonials |
| Business owner | Experience (founder), Services, Projects, Achievements |

---

## 3. Staging-First Import (`UJ-02`, `OQ-PROF-02`)

Import writes `profile_import_stagings` only until the user commits. Canonical `profile_*` rows stay unchanged through `QUEUED`, `PARSING`, and `PENDING_USER_REVIEW` (`DOC-P5-03` Sec. 2.4).

```mermaid
flowchart TD
    upload[Upload PDF or DOCX] --> intent[POST media upload-intent]
    intent --> s3[Browser PUT to presigned URL]
    s3 --> complete[POST media complete]
    complete --> stage["POST /profile/imports"]
    stage --> poll[Poll GET import until PENDING_USER_REVIEW or FAILED]
    poll --> review[SCR-IMP-02 curate and edit]
    review --> commit["POST /imports/id/commit APPEND_NEW"]
    review --> discard[DELETE import]
    commit --> profile[Canonical rows created]
    discard --> untouched[Canonical rows unchanged]
```

### 3.1 Upload (`SCR-IMP-01`)

1. Accept `application/pdf` and DOCX (`RESUME_IMPORT_DOC`). Reject SVG and HTML in the picker before the request (`DOC-P5-05` Sec. 2).
2. Size cap follows the presigned policy (`<= 20 MiB`). The dropzone states the limit.
3. The browser uploads to S3. File bytes do not pass through `Next.js`.
4. `POST .../profile/imports` with `import_source_type: "RESUME_PDF_MEDIA"` and `source_media_id` returns `202` and `staging_id`.
5. The UI polls `GET .../imports/{staging_id}` while status is `QUEUED` or `PARSING`. A live region announces "Reading your file" and then "Review extracted items" or the failure reason.

`FAILED` shows the safe error title and offers a new upload. It does not create experiences, educations, skills, projects, or certifications.

### 3.2 Review and Commit (`SCR-IMP-02`)

The review screen lists extracted candidates grouped by section. Each row has:

- A checkbox, defaulting to checked only when the extractor marked the row unambiguous. Ambiguous rows start unchecked and show the warning text ("Dates were incomplete", "Employer name was inferred from a heading").
- Editable fields matching the target section's form (`SCR-PRF-*`).
- A stable client key so edits survive a poll refresh. The server staging payload is the source of truth on commit.

`PATCH .../imports/{staging_id}` persists the curated payload while status remains `PENDING_USER_REVIEW`.

Commit sends the selected, edited items and `merge_strategy: "APPEND_NEW"` (`DOC-P5-03` Sec. 2.4). The confirm dialog states the counts per section ("Add 3 experiences, 1 education, 6 skills"). After `200`, the UI shows `committed_counts` and the new completeness score, then opens the section rail.

Discard (`DELETE`) asks for confirmation and leaves canonical profile rows unchanged.

`APPEND_NEW` is the only merge strategy defined by the Phase 5 sequence. The screen does not offer "replace my whole profile". Another strategy waits for an API addition while `OQ-PROF-02` is `Open`.

---

## 4. Section Rail (`SCR-PRF-01`)

`/workspaces/{workspaceId}/profile` is a rail plus a panel.

| Rail group | Screen | Tables (`DOC-P5-03` Sec. 2.2) |
|---|---|---|
| Identity and contact | `SCR-PRF-02` | `professional_profiles` |
| Experience | `SCR-PRF-03` | 1 `profile_experiences`, 2 `profile_experience_highlights`, 3 `profile_experience_skills` |
| Education | `SCR-PRF-04` | 4 `profile_educations` |
| Skills | `SCR-PRF-05` | 5 `profile_skills` |
| Projects | `SCR-PRF-06` | 6 `profile_projects`, 7 `profile_project_highlights`, 8 `profile_project_skills`, 9 `profile_project_media` |
| Certifications | `SCR-PRF-07` | 10 `profile_certifications` |
| Publications | `SCR-PRF-08` | 11 `profile_publications` |
| Achievements | `SCR-PRF-09` | 12 `profile_achievements` |
| Services | `SCR-PRF-10` | 13 `profile_services` |
| Testimonials | `SCR-PRF-11` | 14 `profile_testimonials` |
| Custom sections | `SCR-PRF-12` | 15 `profile_custom_sections`, 16 `profile_custom_section_items` |
| Social links | `SCR-PRF-13` | 17 `profile_social_links` |
| Imports | `SCR-IMP-01` | 18 `profile_import_stagings` |

Each group shows a count and a completeness hint from `GET .../profile/completeness`. Groups with a `PENDING_REVIEW` suggestion show "Suggestion waiting".

`WS_REVIEWER` sees the same rail in read-only form plus comment anchors (`SCR-STU-06`). Inputs are disabled. Comment composition stays available when `review:comment` is granted.

### 4.1 Shared Editor Mechanics

1. **Load:** `GET` the collection. Forms bind `version` and send `If-Match: "v{version}"` on `PATCH` and `PUT`.
2. **Create:** `POST` with an `Idempotency-Key` held for that submit gesture so a double-click cannot duplicate a row.
3. **Save:** Explicit "Save {section}" button. Field edits do not auto-save over the canonical row. A dirty form prompts on rail change and on workspace switch.
4. **Delete:** Confirm dialog names the row (role title at organization, project title, or skill name).
5. **Reorder:** `ReorderList` then `PUT .../profile/sections/{collection}/reorder` with the full `ordered_ids` permutation (`DOC-P5-03` Sec. 2.3). On `422`, the list snaps back and announces the error.
6. **Dates:** `MonthField` for `YYYY-MM`. "I currently work here" clears the end month and sets `is_current`. The client blocks `end < start` and an end month together with current.
7. **URLs:** Inputs require `http://` or `https://`. `javascript:` and `data:` are rejected inline.
8. **Rich text:** `RichTextEditor` bound to `RichTextDocV1` (`OQ-PROF-04` stays `Open`; the editor implements the proposed AST seam).
9. **Privacy:** `show_public_email_on_web` and `show_phone_on_web` default off (`ContactPreferencesV1`). Helper text says public portfolios hide email and phone until the user turns the toggle on. The location form collects city, region, country, and remote preference. It does not collect a street address.
10. **Cross-workspace ids:** If the API returns `422 CROSS_WORKSPACE_REFERENCE_INVALID`, the field error says the selected media or skill is not in this workspace. The UI does not display the foreign record.
11. **Published portfolios:** A persistent note when any portfolio is published: "Saved profile edits update draft previews. Live pages keep the last published snapshot until you republish." (`INV-05`, `OQ-PUB-03`).

### 4.2 Identity (`SCR-PRF-02`)

Fields from `DOC-P2-04` Sec. 2.1 and `DOC-P4-04` contact payload: `display_name` (`1..120`), `headline` (`1..180`), `career_stage`, `summary` (AST text `<= 3000` characters), location, contact preferences, `avatar_media_id`.

Avatar upload uses the media intent flow with purpose `AVATAR` and MIME `image/jpeg`, `image/png`, or `image/webp`. The picker blocks SVG. The avatar stays private until a publish pins it (`FR-MED-02`).

"Improve headline" and "Improve summary" open `SCR-AI-02` (`DOC-P6-04`) and do not write the headline or summary until approval.

### 4.3 Experience (`SCR-PRF-03`)

The form includes `engagement_type` (`FULL_TIME`, `PART_TIME`, `INTERNSHIP`, `FREELANCE`, `CONSULTING`, `FOUNDER_VENTURE`, `VOLUNTEER`, `APPRENTICESHIP`), `role_title`, `organization_name`, optional URL and location, dates, summary, up to 20 highlights (`1..400` characters, stable ids), and an ordered skill picker limited to this profile's skills.

Highlight rows are individually addressable so resume curation and AI can target one bullet. "Improve bullets" sends `AI_POLISH_EXPERIENCE_BULLETS` for the saved highlights. If there are no saved notes of at least 15 characters, the button explains that a short factual note is required and does not call the API (`INV-07`).

### 4.4 Education (`SCR-PRF-04`)

`institution_name`, credential or degree, optional `field_of_study`, dates with current and expected graduation, optional `grade_or_honors` (`<= 80`) with a visibility hint, and `coursework_ast` (`<= 1500` characters).

### 4.5 Skills (`SCR-PRF-05`)

`name` (`1..80`), `category` (free text with suggested chips: Programming, Design tools, Domain expertise, Languages, Soft skills, General), optional `proficiency_level` (`BEGINNER`, `INTERMEDIATE`, `ADVANCED`, `EXPERT`), optional `years_experience`. Duplicate `name_normalized` shows the `409` message on the name field. Proficiency is optional because public templates and ATS resumes may omit badges (`DOC-P2-04` Sec. 2.5).

### 4.6 Projects (`SCR-PRF-06`)

`title`, `project_category`, `role_or_contribution`, optional client context, dates, `summary_ast`, `case_study_ast`, ordered highlights, skill ids, up to 10 `PROJECT_VISUAL` media items with captions (`<= 200`), and typed links (`LIVE_DEMO`, `SOURCE_REPO`, `CASE_STUDY_DOC`, `VIDEO_DEMO`, `PUBLICATION`, `OTHER`) with labels (`1..60`).

"Improve project description" targets `AI_POLISH_PROJECT_DESCRIPTION` against saved summary or notes.

### 4.7 Certifications, Publications, Achievements

| Screen | Required and notable fields |
|---|---|
| `SCR-PRF-07` | `name`, `issuing_organization`, optional issue and expiration months (expiration on or after issue), `credential_id`, `credential_url`, optional badge image (`CERT_BADGE`). |
| `SCR-PRF-08` | `title`, `publication_type` (journal, conference, book or chapter, patent, whitepaper, article, thesis, other), venue, month, co-authors, DOI or identifier, URL, `summary_ast`. |
| `SCR-PRF-09` | `title`, `category` (`AWARD`, `SPEAKING`, `COMPETITION`, `SCHOLARSHIP`, `LEADERSHIP`, `COMMUNITY`, `VENTURE_MILESTONE`, `OTHER`), issuer or venue, month, description, URL. |

### 4.8 Services, Testimonials, Custom, Social

| Screen | Behavior |
|---|---|
| `SCR-PRF-10` | `service_title`, `delivery_format`, `engagement_scope_summary`, `description_ast`, optional CTA label (`<= 60`) and `https` CTA URL. Supports freelancer, consultant, and founder offers (`FR-PROF-02`). |
| `SCR-PRF-11` | `author_name`, optional title or company, relationship context, `quote_text` (`<= 1000`), source URL, optional avatar (`TESTIMONIAL_AVATAR`). Helper text asks for quotes the person has permission to publish. |
| `SCR-PRF-12` | Section `title` (`<= 100`) and `section_layout_hint` (`LIST`, `CARDS`, `TIMELINE`, `RICHTEXT`). Items have title, subtitle, date label, URL, and `body_ast`. `OQ-PROF-01` stays `Open` on required-field policy. The editor stores custom sections because the API already does. |
| `SCR-PRF-13` | `platform` enum including `LINKEDIN`, `GITHUB`, `BEHANCE`, `DRIBBBLE`, `MEDIUM`, `SUBSTACK`, `YOUTUBE`, `GOOGLE_SCHOLAR`, `KAGGLE`, `X`, `CUSTOM_WEBSITE`, `OTHER`; optional label; `https` URL. |

---

## 5. Completeness and Publish Readiness

`GET .../profile/completeness` drives the checklist. The editor treats these as publish blockers when the publish API agrees, and treats other items as recommendations:

| Check | Level |
|---|---|
| `display_name` present | Required to publish (`DOC-P2-04`) |
| `headline` present | Required to publish |
| At least one public URL mode configured on the portfolio | Required at publish time, shown here as a link to `SCR-PUB-02` |
| Experience, education, project, or skill present | Recommended |
| Avatar, summary, social link | Recommended |

The checklist never publishes by itself.

---

## 6. Reviewer Comments on Sections (`UJ-09`)

When `OQ-WS-04` or `OQ-B2B-02` grants `review:comment`, each section header exposes "Add comment". Comments are `cms_review_comments` anchored to the section key and optional entity id. A reviewer cannot save profile fields, approve AI, or publish. The owner sees unresolved comments on the dashboard and on the section. Resolving a comment does not change canonical text.

---

## 7. Screen States

| State | What the user sees |
|---|---|
| Empty collection | Short explanation of who the section is for (internship, freelance, founder) and "Add {item}". |
| Loading | Skeleton rows matching the list height. |
| Validation `422` | Field messages from `validation_errors`. Focus moves to the first invalid field. |
| Conflict `409` | Reload banner plus the user's unsaved draft retained locally for that form. |
| Media quarantined or rejected | The asset row shows the API status. It cannot be selected for a project until `READY_PRIVATE`. |
| Read-only role | Forms visible, save hidden, comment action visible when permitted. |
| Import in review | Banner on the profile rail: "Imported items are not in your profile until you commit them." |
