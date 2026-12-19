# Phase 5: Core Career Profile, Templates, Portfolios, Publishing Snapshots, and Resumes APIs

**Document ID:** `DOC-P5-03`  
**Phase:** Phase 5 - API & Integration Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-003`, `ADR-004`, `ADR-006`, `ADR-007`, `ADR-008`; Submitted for Phase 5 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`01-API-Architecture-and-OpenAPI-Standards.md`](01-API-Architecture-and-OpenAPI-Standards.md), [`04-Domain-Content-and-AI-Workflows.md`](../02-product-requirements/04-Domain-Content-and-AI-Workflows.md), [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](../04-database-design/02-PostgreSQL-Schema-and-Table-Dictionary.md), [`04-JSONB-Contracts-and-Schema-Evolution.md`](../04-database-design/04-JSONB-Contracts-and-Schema-Evolution.md)

---

## 1. Domain Separation & Invariants Enforced by These APIs (`ADR-004`, `ADR-006`)

All endpoints in this specification enforce the core career-identity separation rules (`INV-01` through `INV-05`):
1. **`Workspace` Isolation (`INV-01`, `INV-02`):** Every `/api/v1/workspaces/{workspace_id}/...` route executes inside `SqlAlchemyUnitOfWork` (`TENANT` RLS mode) after `AuthorizationFacade` verifies `workspace_id` membership and role permission (`DOC-P5-02` Sec. 2). Any cross-workspace `media_asset_id`, `skill_id`, or `source_entity_id` reference is rejected with `422 CROSS_WORKSPACE_REFERENCE_INVALID` (backed by physical composite `(workspace_id, id)` foreign keys in `DOC-P4-03`).
2. **`ProfessionalProfile` as Canonical Source of Truth (`INV-03`):** All structured career history lives in `professional_profiles` and its `18` child/join/staging tables (`19` `profile_*` tables total in `DOC-P4-02` Sec. 4). Stable `UUIDv7` item and bullet IDs never change on edit or reorder.
3. **Lossless Template & Layout Switching (`INV-04`):** `Portfolio` and `Resume` configurations reference canonical profile item UUIDs and template-neutral `section_slot_key` identifiers. Switching a `Portfolio` template or `Resume` layout remaps sections deterministically with **zero mutation or deletion** of `ProfessionalProfile` records.
4. **Presentation Overrides vs Canonical Promotion (`FR-PROF-05`, `OQ-PROF-03`):** Customizing phrasing inside a `Portfolio` or `Resume` writes only to `portfolio_copy_overrides` or `resume_copy_overrides` unless the user explicitly calls the `promote` endpoint to update `ProfessionalProfile`.
5. **Immutable Snapshot Isolation (`INV-05`):** Mutating `ProfessionalProfile` or `Portfolio` draft state **never** alters live public portfolios; visitors see changes only when `POST .../publish` or `POST .../rollback` freezes a new `PublishedVersion` row (`OQ-PUB-03`).

---

## 2. Canonical `ProfessionalProfile` & All 18 Career Section Endpoints (`profile` Module)

### 2.1 Profile Root & Cardinality Seam (`OQ-WS-03`)

By default (`is_primary = TRUE`), each workspace exposes its primary profile at the convenience singleton path `/api/v1/workspaces/{workspace_id}/profile`, while also binding explicit `{profile_id}` routes (`/api/v1/workspaces/{workspace_id}/profiles/{profile_id}/...`) so `1:N` profile support (`OQ-WS-03`) requires zero breaking URL rewrites if enabled. In all paths below, `/profile` resolves the workspace's `is_primary = TRUE` `ProfessionalProfile` (and aliases `/profiles/{primary_profile_id}`).

| Method & Path | `operationId` | Permission | Success | PostgreSQL Tables (`DOC-P4-02` Sec. 4) |
|---|---|---|---|---|
| `GET /api/v1/workspaces/{workspace_id}/profile` | `profile_get_primary_aggregate` | `profile:read` | `200 OK` | `professional_profiles` + all `17` active career child/join tables |
| `PATCH /api/v1/workspaces/{workspace_id}/profile` | `profile_update_root` | `profile:write` + `If-Match` | `200 OK` | `professional_profiles`, `media_assets` (FK check) |
| `GET /api/v1/workspaces/{workspace_id}/profiles` | `profile_list_workspace_profiles` | `profile:read` | `200 OK` | `professional_profiles` (`OQ-WS-03` seam) |
| `POST /api/v1/workspaces/{workspace_id}/profiles` | `profile_create_additional` | `profile:write` (`OQ-WS-03` policy gate) | `201 Created` | `professional_profiles`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/profile/completeness` | `profile_get_completeness` | `profile:read` | `200 OK` | `professional_profiles` (`completeness_score`, `completeness_breakdown_jsonb`, `FR-PROF-03`) |

#### Profile Root Update Example (`PATCH /api/v1/workspaces/{workspace_id}/profile`)

**Request (`Headers: Cookie: __Host-pb_session=...; X-CSRF-Token: ...; If-Match: "v4"`):**

```json
{
  "version": 4,
  "full_name": "Kabir Verma",
  "headline": "Staff Distributed Systems Engineer & Cloud Architect",
  "career_stage": "DEVELOPER",
  "avatar_media_id": "0193df75-1111-7000-8000-000000000099",
  "summary_ast": {
    "schema_version": 1,
    "type": "doc",
    "content": [
      {
        "type": "paragraph",
        "content": [
          { "type": "text", "text": "Designing resilient multi-tenant cloud platforms on Python and AWS.", "marks": [] }
        ]
      }
    ]
  },
  "location": {
    "schema_version": 1,
    "city": "Bengaluru",
    "region": "Karnataka",
    "country_code": "IN",
    "remote_preference": "HYBRID",
    "show_publicly_default": true
  },
  "contact_preferences": {
    "schema_version": 1,
    "public_email": "hello@kabir.example",
    "show_public_email_on_web": false,
    "phone_e164_or_local": "+91-9876543210",
    "show_phone_on_web": false,
    "include_phone_on_resume": true,
    "availability_status": "SELECTIVE",
    "cta_label": "View GitHub",
    "cta_url": "https://github.com/kabir-example"
  }
}
```

### 2.2 Complete Endpoint Matrix Across All 18 Career Section, Join & Staging Tables

Every ordered section item uses gap-stepped `sort_order` (`1000, 2000, 3000...`), validates `YearMonthRangeRule` (`start_year_month <= end_year_month` and `end_year_month IS NULL` when `is_current = true`), sanitizes `RichTextDocV1` (`DOC-P4-04` Sec. 3.1), and recomputes `completeness_score` inside the same `SqlAlchemyUnitOfWork` transaction.

| # | Career Table (`DOC-P4-02` Sec. 4) | Sub-Resource URI (`/api/v1/workspaces/{workspace_id}/profile/...`) | Supported HTTP Operations (`operationId` suffix) | Key Validation & Domain Rules |
|---|---|---|---|---|
| 1 | `profile_experiences` | `/experiences` & `/experiences/{experience_id}` | `GET` list, `POST` create, `PATCH` update (`If-Match`), `DELETE` | Inclusive `engagement_type` (`FULL_TIME`, `PART_TIME`, `INTERNSHIP`, `FREELANCE`, `CONSULTING`, `FOUNDER_VENTURE`, `VOLUNTEER`, `APPRENTICESHIP`); optional inline `highlights` & `skill_ids` on `POST`. |
| 2 | `profile_experience_highlights` | `/experiences/{experience_id}/highlights` & `.../highlights/{highlight_id}` | `POST` add bullet, `PATCH` edit (`If-Match`), `DELETE` remove, `PUT .../highlights/reorder` | Max `20` bullets per experience (`1..400` chars each); preserves stable bullet `UUIDv7` for `Resume` per-bullet curation & `AI` targeting. |
| 3 | `profile_experience_skills` | `/experiences/{experience_id}/skills` | `PUT` replace ordered `skill_ids` | Verifies every `skill_id` belongs to `(workspace_id, profile_id)`. |
| 4 | `profile_educations` | `/educations` & `/educations/{education_id}` | `GET` list, `POST` create, `PATCH` update (`If-Match`), `DELETE` | Supports `is_current = true` / expected graduation `YYYY-MM` and `coursework_ast` for students (`P-B2C-01`). |
| 5 | `profile_skills` | `/skills` & `/skills/{skill_id}` | `GET` list, `POST` create/batch, `PATCH` update (`If-Match`), `DELETE` | Enforces case-insensitive deduplication via `name_normalized` (`409 VALIDATION_ERROR` on duplicate skill name within profile). |
| 6 | `profile_projects` | `/projects` & `/projects/{project_id}` | `GET` list, `POST` create, `PATCH` update (`If-Match`), `DELETE` | Cross-industry `project_category` (`SOFTWARE`, `DESIGN_CASE_STUDY`, `ACADEMIC_CAPSTONE`, `RESEARCH`, `CLIENT_ENGAGEMENT`, `BUSINESS_CASE`, `CREATIVE_WORK`, `OTHER`) + typed `links` (`https?://` only). |
| 7 | `profile_project_highlights` | `/projects/{project_id}/highlights` & `.../highlights/{highlight_id}` | `POST`, `PATCH` (`If-Match`), `DELETE`, `PUT .../highlights/reorder` | Stable bullet `UUIDv7` per project achievement/outcome. |
| 8 | `profile_project_skills` | `/projects/{project_id}/skills` | `PUT` replace ordered `skill_ids` | Composite `(workspace_id, skill_id)` ownership verified. |
| 9 | `profile_project_media` | `/projects/{project_id}/media` | `PUT` replace ordered `items: [{media_asset_id, caption}]` | Max `10` visuals; verifies `media_assets.status == 'READY_PRIVATE'` and `purpose == 'PROJECT_VISUAL'` in same `workspace_id`. |
| 10 | `profile_certifications` | `/certifications` & `/certifications/{certification_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | Validates `expiration_year_month >= issue_year_month` and optional `badge_media_id` ownership. |
| 11 | `profile_publications` | `/publications` & `/publications/{publication_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | `JOURNAL_PAPER`, `CONFERENCE_PAPER`, `BOOK_OR_CHAPTER`, `PATENT`, `WHITEPAPER`, `ARTICLE`, `THESIS`, `OTHER`. |
| 12 | `profile_achievements` | `/achievements` & `/achievements/{achievement_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | `AWARD`, `SPEAKING`, `COMPETITION`, `SCHOLARSHIP`, `LEADERSHIP`, `COMMUNITY`, `VENTURE_MILESTONE`, `OTHER`. |
| 13 | `profile_services` | `/services` & `/services/{service_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | Freelancer, consultant, and founder service offerings (`service_title`, `delivery_format`, `description_ast`, `cta_url`). |
| 14 | `profile_testimonials` | `/testimonials` & `/testimonials/{testimonial_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | Client/manager endorsements (`quote_text <= 1000` chars, optional `avatar_media_id`). |
| 15 | `profile_custom_sections` | `/custom-sections` & `/custom-sections/{custom_section_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | Extensible sections (`section_layout_hint`: `LIST | CARDS | TIMELINE | RICHTEXT`, `OQ-PROF-01`). |
| 16 | `profile_custom_section_items` | `/custom-sections/{custom_section_id}/items` & `.../items/{item_id}` | `POST`, `PATCH` (`If-Match`), `DELETE`, `PUT .../items/reorder` | Child entries inside a custom section (`body_ast`). |
| 17 | `profile_social_links` | `/social-links` & `/social-links/{social_link_id}` | `GET`, `POST`, `PATCH` (`If-Match`), `DELETE` | Platform enum (`LINKEDIN`, `GITHUB`, `BEHANCE`, `DRIBBBLE`, `GOOGLE_SCHOLAR`, `KAGGLE`, `X`, `CUSTOM_WEBSITE`, etc.) + strict `^https?://` check. |
| 18 | `profile_import_stagings` | `/imports`, `/imports/{staging_id}`, `/imports/{staging_id}/commit` | `POST` stage, `GET` status/diff, `PATCH` curate staged items, `POST .../commit`, `DELETE` discard | **Never** auto-writes to `profile_*` (`FR-PROF-04`, `OQ-PROF-02`); see Section 2.4 below. |

### 2.3 Atomic Bulk Reorder Contract (`PUT .../profile/sections/{collection}/reorder`)

Applies uniformly across `collection` in `experiences | educations | skills | projects | certifications | publications | achievements | services | testimonials | custom-sections | social-links` (plus sub-item `/experiences/{id}/highlights/reorder`, `/projects/{id}/highlights/reorder`, `/custom-sections/{id}/items/reorder`):

**Request (`PUT /api/v1/workspaces/{workspace_id}/profile/sections/experiences/reorder`):**

```json
{
  "ordered_ids": [
    "0193df71-0002-7000-8000-000000000022",
    "0193df71-0001-7000-8000-000000000011",
    "0193df71-0003-7000-8000-000000000033"
  ]
}
```
- **Validation:** `ordered_ids` must be a permutation of the exact active entity IDs in that collection for `(workspace_id, profile_id)` (no duplicates, no missing items, no foreign IDs); reassigns deterministic `sort_order = 1000, 2000, 3000...` and returns `200 OK` `{ "updated_count": 3, "profile_version": 5 }`.

### 2.4 Reviewed Resume/Document Profile Import Staging (`FR-PROF-04`, `OQ-PROF-02`)

```mermaid
sequenceDiagram
    autonumber
    actor User as Workspace User (WS_OWNER)
    participant API as FastAPI Profile Module
    participant Wrk as Python ARQ Worker (heavy_doc)
    participant PG as RDS PostgreSQL

    User->>API: POST /api/v1/workspaces/{wsId}/profile/imports<br/>{import_source_type: "RESUME_PDF_MEDIA", source_media_id: "..."}
    API->>PG: Verify MediaAsset(READY_PRIVATE, RESUME_IMPORT_DOC) in wsId;<br/>INSERT profile_import_stagings(status='QUEUED')
    API-->>User: 202 Accepted (staging_id, status: "QUEUED")
    Wrk->>PG: Extract structured candidate sections + ambiguity warnings;<br/>UPDATE profile_import_stagings SET status='PENDING_USER_REVIEW'
    Note over PG: Canonical profile_* tables remain 100% UNTOUCHED
    User->>API: GET /api/v1/workspaces/{wsId}/profile/imports/{stagingId}
    API-->>User: 200 OK StagedProfileImportV1 + ambiguity_warnings
    User->>API: POST /api/v1/workspaces/{wsId}/profile/imports/{stagingId}/commit<br/>(Selected & user-edited items + merge_strategy: "APPEND_NEW")
    API->>PG: Atomic UoW: INSERT confirmed profile_* rows + mark staging COMMITTED + AuditLog
    API-->>User: 200 OK (committed_counts, updated_completeness_score)
```

---

## 3. Versioned `Templates` Catalog Endpoints (`templates` Module, `ADR-004`)

| Method & Path | `operationId` | Auth / Scope | Success | Tables Read |
|---|---|---|---|---|
| `GET /api/v1/templates` | `templates_list_catalog` | Public (or Cookie + optional `workspace_id` query for B2B org templates `OQ-B2B-03`) | `200 OK` | `templates`, `template_versions` |
| `GET /api/v1/templates/{template_slug_or_id}` | `templates_get_detail` | Public / Cookie | `200 OK` | `templates`, `template_versions` |
| `GET /api/v1/templates/{template_slug_or_id}/versions` | `templates_list_versions` | Public / Cookie | `200 OK` | `template_versions` |
| `GET /api/v1/templates/{template_slug_or_id}/versions/{semver}` | `templates_get_version_schema` | Public / Cookie | `200 OK` | `template_versions` |

#### Template Version Schema Response (`GET /api/v1/templates/developer-minimal/versions/1.0.0`)
```json
{
  "template_id": "0193df70-0001-7000-8000-000000000001",
  "slug": "developer-minimal",
  "template_kind": "PORTFOLIO",
  "display_name": "Developer Minimal",
  "persona_category": "DEVELOPER",
  "status": "ACTIVE",
  "is_premium_tier_candidate": false,
  "version": {
    "template_version_id": "0193df70-0002-7000-8000-000000000002",
    "semver": "1.0.0",
    "renderer_key": "portfolio/developer-minimal@v1",
    "slot_schema": {
      "schema_version": 1,
      "supported_slots": [
        "HERO", "SUMMARY", "EXPERIENCE", "PROJECTS", "SKILLS",
        "EDUCATION", "CERTIFICATIONS", "PUBLICATIONS", "ACHIEVEMENTS", "CUSTOM", "CONTACT"
      ],
      "layout_variants_by_slot": {
        "PROJECTS": ["GRID_CARDS", "CASE_STUDY_LIST"],
        "EXPERIENCE": ["TIMELINE", "COMPACT"]
      }
    },
    "theme_token_schema": {
      "schema_version": 1,
      "allowed_palettes": ["slate-indigo", "zinc-emerald", "stone-amber"],
      "allowed_heading_fonts": ["inter", "jetbrains-mono", "fraunces"],
      "allowed_body_fonts": ["inter", "source-sans"],
      "min_contrast_ratio": 4.5
    },
    "default_tokens": {
      "schema_version": 1,
      "palette_preset_id": "slate-indigo",
      "accent_hex": "#3B5BDB",
      "heading_font_id": "inter",
      "body_font_id": "inter",
      "density": "COMFORTABLE",
      "color_mode": "SYSTEM"
    },
    "published_at": "2026-12-19T00:00:00Z"
  }
}
```

---

## 4. `Portfolio` Authoring, Lossless Template Switching, Overrides, Preview & Publishing Endpoints

### 4.1 Endpoint Summary Table (`portfolio`, `cms`, & `publishing` Modules)

| Method & Path | `operationId` | Owning Module | Permission | Success | Tables Accessed (`DOC-P4-02` Sec. 6) |
|---|---|---|---|---|---|
| `GET /api/v1/workspaces/{workspace_id}/portfolios` | `portfolio_list` | `11. portfolio` | `portfolio:read_draft` | `200 OK` | `portfolios`, `slug_reservations`, `custom_domains` |
| `POST /api/v1/workspaces/{workspace_id}/portfolios` | `portfolio_create` | `11. portfolio` | `portfolio:write_draft` + `Idempotency-Key` | `201 Created` | `portfolios`, `portfolio_section_configs`, `portfolio_item_selections`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}` | `portfolio_get_draft` | `11. portfolio` | `portfolio:read_draft` | `200 OK` | `portfolios`, `portfolio_section_configs`, `portfolio_item_selections`, `portfolio_copy_overrides` |
| `PATCH /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}` | `portfolio_update_settings` | `11. portfolio` | `portfolio:write_draft` + `If-Match` | `200 OK` | `portfolios` (`title`, `theme_tokens_jsonb`, `seo_settings_jsonb`, `canonical_url_mode`) |
| `DELETE /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}` | `portfolio_delete` | `11. portfolio` | `portfolio:publish` (`WS_OWNER`) | `204 No Content` | Unpublishes if live, releases slugs/domains, deletes `portfolios` + `audit_logs` |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/switch-template` | `portfolio_switch_template` | `11. portfolio` | `portfolio:write_draft` + `If-Match` | `200 OK` | `portfolios`, `templates`, `template_versions`, `portfolio_section_configs` (`INV-04`) |
| `PUT /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/sections` | `portfolio_put_sections` | `11. portfolio` | `portfolio:write_draft` + `If-Match` | `200 OK` | `portfolio_section_configs` (order, visibility, heading override, layout_variant) |
| `PUT /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/sections/{section_config_id}/items` | `portfolio_put_section_items` | `11. portfolio` | `portfolio:write_draft` | `200 OK` | `portfolio_item_selections` (curated profile item visibility, `is_featured`, `sort_order`) |
| `GET /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides` | `portfolio_list_overrides` | `11. portfolio` | `portfolio:read_draft` | `200 OK` | `portfolio_copy_overrides` |
| `PUT /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides` | `portfolio_upsert_override` | `11. portfolio` | `portfolio:write_draft` | `200 OK` | `portfolio_copy_overrides` (`FR-PROF-05`) |
| `DELETE /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides/{override_id}` | `portfolio_delete_override` | `11. portfolio` | `portfolio:write_draft` | `204 No Content` | `portfolio_copy_overrides` (restores canonical `ProfessionalProfile` inheritance) |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides/{override_id}/promote` | `portfolio_promote_override_to_profile` | `11. portfolio` -> `9. profile` | `profile:write` + `If-Match` | `200 OK` | Updates canonical `profile_*` via `ProfileFacade` + deletes redundant override (`OQ-PROF-03`) |
| `GET /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/preview` | `cms_preview_portfolio_draft` | `10. cms` | `portfolio:read_draft` | `200 OK` | Assembles live draft projection (`Cache-Control: private, no-store`, `FR-CMS-03`) |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish` | `publishing_publish_portfolio` | `12. publishing` | `portfolio:publish` + `Idempotency-Key` + `If-Match` | `201 Created` | `published_versions`, `published_media_pins`, `portfolios`, `audit_logs` + cache purge |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/unpublish` | `publishing_unpublish_portfolio` | `12. publishing` | `portfolio:publish` + `If-Match` | `200 OK` | `portfolios`, `published_media_pins`, `audit_logs` + instant cache purge |
| `GET /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/published-versions` | `publishing_list_published_versions` | `12. publishing` | `portfolio:read_draft` | `200 OK` (`CursorPage`) | `published_versions` |
| `GET /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/published-versions/{version_number}` | `publishing_get_published_version` | `12. publishing` | `portfolio:read_draft` | `200 OK` | `published_versions` |
| `POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/rollback` | `publishing_rollback_portfolio` | `12. publishing` | `portfolio:publish` + `Idempotency-Key` | `201 Created` | Inserts new `published_versions` (`version_number = N + 1`, `rollback_source_version_id`), updates `portfolios`, `audit_logs` |

### 4.2 Lossless Template Switching Contract (`POST .../switch-template` - `INV-03`, `INV-04`, `FR-PORT-03`)

**Request (`POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/switch-template`):**

```json
{
  "version": 7,
  "target_template_id": "0193df70-0010-7000-8000-000000000010",
  "preserve_compatible_theme_tokens": true
}
```

**Response (`200 OK`):**

```json
{
  "portfolio_id": "0193df60-0100-7000-8000-000000000100",
  "version": 8,
  "previous_template_version_id": "0193df70-0002-7000-8000-000000000002",
  "pinned_template_version_id": "0193df70-0011-7000-8000-000000000011",
  "remapped_section_count": 9,
  "preserved_item_selections_count": 14,
  "preserved_copy_overrides_count": 2,
  "unmapped_slot_warnings": [
    {
      "section_slot_key": "SERVICES",
      "message": "Target template 'Academic Research v1' does not render SERVICES by default; your SERVICES configuration and profile entries remain saved if you switch templates again."
    }
  ],
  "live_published_version_untouched": true
}
```

### 4.3 Immutable Snapshot Publish Contract (`POST .../publish` - `FR-PUB-01`, `ADR-006`)

Server-side pre-flight checks executed inside `PublishingFacade.publish_portfolio(...)` before creating `PublishedVersion #N`:
1. Caller holds `portfolio:publish` (`WS_OWNER`) and `users.email_verified_at IS NOT NULL` (`403 AUTH_EMAIL_UNVERIFIED` otherwise).
2. `portfolios.visibility_mode != 'SUSPENDED_MODERATION'` (`403 PORTFOLIO_SUSPENDED_MODERATION`).
3. Entitlement check passes (`EntitlementServicePort.check_entitlement(ws_id, "MAX_PUBLISHED_PORTFOLIOS")`, `OQ-PUB-01`, `OQ-BILL-01`).
4. At least one active `SlugReservation` (or verified `ACTIVE` `CustomDomain`) is bound to `portfolio_id`, and `professional_profiles.full_name` + `headline` are populated (`422 PUBLISH_READINESS_FAILED`).
5. **Zero Unapproved AI Guarantee (`INV-06`):** Snapshot assembler reads strictly from committed `professional_profiles` / `profile_*` and `portfolio_copy_overrides`, never from `ai_suggestions` (`PENDING_REVIEW` rows are structurally excluded).
6. **Public Media Promotion (`FR-MED-02`):** Every `MediaAsset` referenced by the snapshot (`avatar_media_id`, `og_image_media_id`, visible `profile_project_media`, `badge_media_id`) is verified `READY_PRIVATE` in `workspace_id`, copied/content-addressed into `s3://pub-media/snapshots/{workspace_id}/{sha256}.{ext}`, and recorded in `published_media_pins`.
7. **Post-Commit Cache Invalidation:** Synchronously deletes Redis `pub:slug:*` & `pub:host:*` keys via `pub:idx:{portfolio_id}`, invokes Next.js internal tag revalidation (`site:{portfolio_id}`), and enqueues `invalidate_edge_caches` on `arq:queue:critical`.

**Request (`POST /api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish`, `Idempotency-Key: 99a1b2c3-d4e5-4f6a-8b9c-0d1e2f3a4b5c`, `If-Match: "v8"`):**

```json
{
  "version": 8,
  "release_note": "Added distributed tracing capstone case study"
}
```

**Response (`201 Created`):**

```json
{
  "published_version": {
    "id": "0193df85-5555-7000-8000-000000000555",
    "portfolio_id": "0193df60-0100-7000-8000-000000000100",
    "version_number": 3,
    "template_id": "0193df70-0001-7000-8000-000000000001",
    "template_version_id": "0193df70-0002-7000-8000-000000000002",
    "semver_string": "1.0.0",
    "renderer_key": "portfolio/developer-minimal@v1",
    "content_checksum_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "published_at": "2026-12-19T15:05:00Z"
  },
  "portfolio_version": 9,
  "visibility_mode": "PUBLISHED_PUBLIC",
  "reachable_urls": {
    "canonical_url": "https://kabir.portfoliobuilder.example",
    "path_url": "https://portfoliobuilder.example/kabir",
    "subdomain_url": "https://kabir.portfoliobuilder.example",
    "custom_domain_url": null
  }
}
```

---

## 5. Role-Targeted `Resumes`, `ResumeVersions` & Async `ARQ` Export Endpoints (`resume` Module)

### 5.1 Endpoint Summary Table

| Method & Path | `operationId` | Permission | Success | Tables Accessed (`DOC-P4-02` Sec. 7) |
|---|---|---|---|---|
| `GET /api/v1/workspaces/{workspace_id}/resumes` | `resume_list` | `resume:read` | `200 OK` | `resumes` |
| `POST /api/v1/workspaces/{workspace_id}/resumes` | `resume_create` | `resume:write` + `Idempotency-Key` | `201 Created` | `resumes`, `resume_section_configs`, `resume_item_selections`, `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/resumes/{resume_id}` | `resume_get` | `resume:read` | `200 OK` | `resumes`, `resume_section_configs`, `resume_item_selections`, `resume_copy_overrides` |
| `PATCH /api/v1/workspaces/{workspace_id}/resumes/{resume_id}` | `resume_update` | `resume:write` + `If-Match` | `200 OK` | `resumes` (`title`, `target_role_title`, `target_job_description_text`, `formatting_tokens_jsonb`) |
| `DELETE /api/v1/workspaces/{workspace_id}/resumes/{resume_id}` | `resume_delete` | `resume:write` | `204 No Content` | `resumes` (cascades child selections/versions + schedules S3 export cleanup) |
| `POST /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/switch-layout` | `resume_switch_layout` | `resume:write` + `If-Match` | `200 OK` | `resumes`, `templates` (`template_kind = 'RESUME'`, `INV-04`) |
| `PUT /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/sections` | `resume_put_sections` | `resume:write` + `If-Match` | `200 OK` | `resume_section_configs` |
| `PUT /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/sections/{section_config_id}/items` | `resume_put_section_items` | `resume:write` | `200 OK` | `resume_item_selections` (`selected_highlight_ids_jsonb` per-bullet curation) |
| `GET / PUT / DELETE .../resumes/{resume_id}/copy-overrides` | `resume_*_override` | `resume:read` / `resume:write` | `200` / `204` | `resume_copy_overrides` (+ `POST .../promote` to `ProfessionalProfile`) |
| `GET /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/preview` | `resume_preview_draft` | `resume:read` | `200 OK` | Live assembled `ResumeSnapshotV1` preview DTO |
| `POST /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions` | `resume_create_version` | `resume:write` + `Idempotency-Key` | `201 Created` | `resume_versions` (immutable `ResumeSnapshotV1`), `resumes` (`latest_version_number + 1`), `audit_logs` |
| `GET /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions` | `resume_list_versions` | `resume:read` | `200 OK` (`CursorPage`) | `resume_versions`, `resume_export_artifacts` |
| `GET /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}` | `resume_get_version` | `resume:read` | `200 OK` | `resume_versions`, `resume_export_artifacts` |
| `POST /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/restore-to-draft` | `resume_restore_version_to_draft` | `resume:write` + `If-Match` | `200 OK` | Restores historical item selections & overrides into working `resumes` draft (`FR-RES-03`) |
| `POST /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports` | `resume_request_export` | `resume:write` + `Idempotency-Key` | `202 Accepted` | `resume_export_artifacts` + `ARQ` `render_resume_export_pdf` (`arq:queue:heavy_doc`) |
| `GET /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}` | `resume_get_export_status` | `resume:read` | `200 OK` | `resume_export_artifacts` |
| `GET /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}/download` | `resume_download_export` | `resume:read` | `200 OK` | Verifies `workspace_id` + `status == 'READY'`; mints `60s` S3 Presigned GET URL |

### 5.2 Per-Bullet Item Selection & Async Export Payloads (`UJ-06`, `FR-RES-01..04`)

#### A. Cherry-Picking Experience Bullets (`PUT .../resumes/{resume_id}/sections/{section_config_id}/items`)
```json
{
  "items": [
    {
      "source_entity_type": "EXPERIENCE",
      "source_entity_id": "0193df71-0001-7000-8000-000000000011",
      "is_visible": true,
      "selected_highlight_ids": [
        "0193df72-0001-7000-8000-000000000101",
        "0193df72-0003-7000-8000-000000000103"
      ]
    }
  ]
}
```

#### B. Save Immutable `ResumeVersion` & Request ATS PDF/DOCX Export (`OQ-RES-01`, `OQ-RES-03`)
1. `POST /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions`:
   - Body: `{ "version_label": "v2 - Acme FinTech Backend Role", "auto_enqueue_export_formats": ["PDF"] }`.
   - Atomically freezes `ResumeSnapshotV1` (`resume_versions.version_number = 2`) and optionally enqueues `PDF` (or `DOCX` if enabled in runtime configuration per `OQ-RES-01`; requesting a disabled format returns `422 EXPORT_FORMAT_NOT_ENABLED`).
2. `POST /api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports`:
   - Body: `{ "export_format": "PDF" }`.
   - Uses deterministic `ARQ` `_job_id = "exp:{version_id}:PDF"` (`DOC-P4-05` Sec. 4.3). If a `READY` artifact already exists in S3 for that immutable `(version_id, export_format)`, returns `200 OK` immediately without re-rendering! Otherwise inserts/resets `resume_export_artifacts(status='QUEUED')` and returns `202 Accepted`.
3. `GET .../exports/{export_id}/download`:
   ```json
   {
     "export_id": "0193df89-7777-7000-8000-000000000777",
     "resume_version_id": "0193df89-6666-7000-8000-000000000666",
     "export_format": "PDF",
     "file_size_bytes": 94210,
     "checksum_sha256": "5f4dcc3b5aa765d61d8327deb882cf9923456789abcdef0123456789abcdef01",
     "download_url": "https://s3.ap-south-1.amazonaws.com/pb-prod-private/workspaces/...?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Expires=60&...",
     "url_expires_at": "2026-12-19T15:11:00Z"
   }
   ```
