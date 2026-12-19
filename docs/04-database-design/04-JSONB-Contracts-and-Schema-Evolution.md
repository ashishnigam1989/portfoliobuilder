# Phase 4: Structured JSONB Contracts and Schema Evolution

**Document ID:** `DOC-P4-04`  
**Phase:** Phase 4 - Database Design  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-004`, `ADR-005`, `ADR-006`, `ADR-008`; Submitted for Phase 4 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-19  
**Related Specs:** [`02-PostgreSQL-Schema-and-Table-Dictionary.md`](02-PostgreSQL-Schema-and-Table-Dictionary.md), [`02-Modular-Monolith-Internal-Architecture.md`](../03-system-architecture/02-Modular-Monolith-Internal-Architecture.md), [`05-AI-Gateway-and-Dual-Billing-Architecture.md`](../03-system-architecture/05-AI-Gateway-and-Dual-Billing-Architecture.md)

---

## 1. Relational vs `JSONB` Architectural Boundary

`PostgreSQL JSONB` is used selectively for **self-contained hierarchical trees, design-token dictionaries, immutable point-in-time snapshots, and structured audit/AI diffs**, never as a schemaless substitute for relational normalization.

### 1.1 Mandatory Boundary Rules (`Proposed` Standard)

1. **Never Store Relational Identity Inside `JSONB` Alone:** Tenancy keys (`workspace_id`, `organization_id`), foreign-key references (`profile_id`, `template_version_id`, `avatar_media_id`), state-machine statuses (`PENDING_REVIEW`, `ACTIVE`), uniqueness handles (`slug_normalized`, `hostname_normalized`), and sort positions (`sort_order`) **must always be first-class typed PostgreSQL columns**.
2. **Mandatory `Pydantic v2` Validation at Every Read/Write Boundary:** No Python service may pass raw `dict[str, Any]` values into a `JSONB` column. Every `JSONB` column maps 1:1 to a strict `Pydantic v2` model configured with `ConfigDict(extra="forbid", frozen=True)` registered on a custom `SQLAlchemy 2.0` `TypeDecorator` (`PydanticJsonbType[ModelT]`).
3. **Mandatory `schema_version` Envelope & Size Ceiling in DDL:** Every structured `JSONB` column enforces a PostgreSQL `CHECK` constraint verifying object root shape, explicit integer `schema_version`, and bounded payload byte length to prevent memory-exhaustion payloads:

```sql
CONSTRAINT ck_published_versions_snapshot_envelope CHECK (
    jsonb_typeof(snapshot_payload_jsonb) = 'object'
    AND (snapshot_payload_jsonb ? 'schema_version')
    AND jsonb_typeof(snapshot_payload_jsonb -> 'schema_version') = 'number'
    AND octet_length(snapshot_payload_jsonb::text) <= 524288 -- 512 KiB hard cap
)
```

---

## 2. Complete Inventory of `JSONB` Columns & Size Caps

| Owning Module | Table.Column | `Pydantic v2` Root Contract | Max Size Cap | Mutability | Linked OQ / ADR |
|---|---|---|---|---|---|
| `profile` | `professional_profiles.summary_ast`, `profile_experiences.summary_ast`, `profile_educations.coursework_ast`, `profile_projects.summary_ast` / `case_study_ast`, `profile_publications.summary_ast`, `profile_achievements.description_ast`, `profile_services.description_ast`, `profile_custom_section_items.body_ast` | `RichTextDocV1` | `32 KiB` (`64 KiB` case studies) | Mutable | `OQ-PROF-04` (`FR-CMS-02`, `NFR-SEC-04`) |
| `profile` | `professional_profiles.location_jsonb` | `ProfileLocationV1` | `4 KiB` | Mutable | `OQ-PROD-04`, `DOC-P2-04` |
| `profile` | `professional_profiles.contact_preferences_jsonb` | `ContactPreferencesV1` | `4 KiB` | Mutable | `DOC-P2-04` Sec. 2.1 |
| `profile` | `profile_projects.links_jsonb` | `ProjectLinksV1` | `8 KiB` | Mutable | `DOC-P2-04` Sec. 2.4 |
| `profile` | `profile_import_stagings.extracted_payload_jsonb` | `StagedProfileImportV1` | `256 KiB` | Ephemeral | `OQ-PROF-02` (`FR-PROF-04`) |
| `templates` | `template_versions.slot_schema_jsonb` & `theme_token_schema_jsonb` & `default_tokens_jsonb` | `TemplateSlotSchemaV1`, `ThemeTokenSchemaV1`, `ThemeTokensPayloadV1` | `64 KiB` | **Immutable** | `ADR-004`, `OQ-TPL-02..03` |
| `portfolio` | `portfolios.theme_tokens_jsonb` & `seo_settings_jsonb` | `ThemeTokensPayloadV1`, `PortfolioSeoSettingsV1` | `16 KiB` | Mutable | `FR-TPL-02`, `FR-PORT-04` |
| `portfolio` / `resume` | `portfolio_copy_overrides.override_payload_jsonb`, `resume_copy_overrides.override_payload_jsonb` | `CopyOverridePayloadV1` | `32 KiB` | Mutable | `FR-PROF-05`, `OQ-PROF-03` |
| `resume` | `resumes.formatting_tokens_jsonb`, `resume_item_selections.selected_highlight_ids_jsonb` | `ResumeFormattingTokensV1`, `SelectedHighlightsV1` | `8 KiB` | Mutable | `FR-RES-01..02` |
| `publishing` | `published_versions.snapshot_payload_jsonb` | `PublishedPortfolioSnapshotV1` | `512 KiB` | **Immutable** | `ADR-006`, `OQ-PUB-03` |
| `resume` | `resume_versions.snapshot_payload_jsonb` | `ResumeSnapshotV1` | `256 KiB` | **Immutable** | `ADR-004`, `OQ-RES-03` |
| `ai` | `ai_suggestions.source_facts_snapshot_jsonb`, `suggested_payload_jsonb`, `coaching_notes_jsonb`, `validation_report_jsonb`, `approved_final_payload_jsonb` | `AISourceFactsV1`, `AISuggestedPayloadV1`, `AICoachingNotesV1`, `AIValidationReportV1` | `64 KiB` each | State-Gated | `ADR-005`, `ADR-010` |
| `billing` | `payment_webhook_events.payload_jsonb`, `billing_plans.provider_product_mappings_jsonb`, `subscriptions.tax_identifier_jsonb` | `GatewayProductMappingsV1`, `TaxIdentifierV1` (raw webhook object capped at `256 KiB`) | `16..256 KiB` | Append / Mutable | `ADR-011` (`Razorpay` + `Stripe`) |
| `audit` | `audit_logs.metadata_jsonb` | `AuditMetadataV1` | `16 KiB` | **Append-Only** | `FR-AUD-01`, `NFR-SEC-05` |

---

## 3. Canonical `Pydantic v2` <-> `JSONB` Payload Specifications

*(Note: Code blocks below define Phase 4 data contracts for Phase 8 implementation; zero `.py` files are created in Phase 4.)*

### 3.1 XSS-Safe Rich-Text AST Contract (`RichTextDocV1` - `OQ-PROF-04` Seam)

Storing a constrained document AST (`DOC-P3-02` Sec. 7) allows deterministic rendering to **both** Next.js React Server Components and ATS-clean `WeasyPrint` / `DOCX` paragraphs without raw HTML injection risks (`NFR-SEC-04`):

```python
class TextMarkV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    type: Literal["bold", "italic", "code", "link"]
    href: str | None = None  # Allowed ONLY when type == "link"; validated ^(https?://|mailto:)

class InlineTextNodeV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    type: Literal["text", "hardBreak"]
    text: str | None = Field(default=None, max_length=2000)
    marks: list[TextMarkV1] = Field(default_factory=list, max_length=4)

class BlockNodeV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    type: Literal["paragraph", "bulletList", "orderedList", "listItem"]
    content: list["BlockNodeV1 | InlineTextNodeV1"] = Field(default_factory=list, max_length=50)

class RichTextDocV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    type: Literal["doc"] = "doc"
    content: list[BlockNodeV1] = Field(default_factory=list, max_length=40)
```

- **Security Invariants Enforced on Write:**
  - Maximum tree depth `<= 4` (`doc -> bulletList -> listItem -> paragraph -> text`).
  - Zero `<script>`, `<iframe>`, `<img>`, raw HTML nodes, inline CSS styles, or `javascript:` / `data:` / `vbscript:` URIs can be represented in the type system.

### 3.2 Profile Location, Contact Preferences, & Typed Links (`DOC-P2-04` Sec. 2)

```python
class ProfileLocationV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    city: str | None = Field(default=None, max_length=80)
    region: str | None = Field(default=None, max_length=80)
    country_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    remote_preference: Literal["REMOTE", "HYBRID", "ONSITE", "FLEXIBLE"] | None = None
    show_publicly_default: bool = True  # Street addresses never collected

class ContactPreferencesV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    public_email: str | None = Field(default=None, max_length=320)
    show_public_email_on_web: bool = False  # Privacy-safe default (DOC-P2-04 Sec. 2.1)
    phone_e164_or_local: str | None = Field(default=None, max_length=32)
    show_phone_on_web: bool = False         # Privacy-safe default
    include_phone_on_resume: bool = True
    availability_status: Literal["OPEN_TO_OPPORTUNITIES", "AVAILABLE_FOR_PROJECTS", "SELECTIVE", "NOT_LOOKING"] | None = None
    cta_label: str | None = Field(default=None, max_length=40)
    cta_url: str | None = Field(default=None, max_length=512)  # Validated ^https?:// or ^mailto:

class ProjectLinkItemV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    link_type: Literal["LIVE_DEMO", "SOURCE_REPO", "CASE_STUDY_DOC", "VIDEO_DEMO", "PUBLICATION", "OTHER"]
    label: str = Field(min_length=1, max_length=60)
    url: str = Field(max_length=512)  # Validated ^https?://
```

### 3.3 Template Schema, Theme Tokens, & Copy Overrides (`ADR-004`, `INV-04`)

```python
class ThemeTokensPayloadV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    palette_preset_id: str = Field(max_length=40)
    accent_hex: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")  # Contrast-checked >= 4.5:1
    heading_font_id: str = Field(max_length=40)
    body_font_id: str = Field(max_length=40)
    density: Literal["COMPACT", "COMFORTABLE", "SPACIOUS"] = "COMFORTABLE"
    color_mode: Literal["LIGHT", "DARK", "SYSTEM"] = "SYSTEM"

class PortfolioSeoSettingsV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    meta_title: str | None = Field(default=None, max_length=70)
    meta_description: str | None = Field(default=None, max_length=160)
    og_image_media_id: UUID | None = None  # Verified in same workspace before save/publish!
    robots_index: bool = True              # Emits noindex when False (FR-PORT-04, OQ-PROD-03)
    include_person_json_ld: bool = True

class CopyOverridePayloadV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    value_kind: Literal["PLAIN_TEXT", "RICH_TEXT_AST", "HIGHLIGHT_LIST"]
    plain_text: str | None = Field(default=None, max_length=400)
    rich_text_ast: RichTextDocV1 | None = None
    highlight_texts: list[str] | None = None
    canonical_source_sha256: str = Field(min_length=64, max_length=64)  # Detects upstream Profile edits in UI
```

### 3.4 Immutable `PublishedPortfolioSnapshotV1` (`published_versions.snapshot_payload_jsonb`)

Frozen at publish time (`ADR-006`) so public portfolio serving requires **zero joins** against mutable `professional_profiles`, `portfolios`, or `media_assets` tables (`NFR-PERF-01`, `NFR-REL-01`):

```json
{
  "schema_version": 1,
  "portfolio_id": "0193df80-7b12-7a00-8101-112233445566",
  "version_number": 3,
  "published_at": "2026-12-19T14:30:00Z",
  "template": {
    "template_id": "0193df70-0001-7000-8000-000000000001",
    "template_version_id": "0193df70-0002-7000-8000-000000000002",
    "semver": "1.0.0",
    "renderer_key": "portfolio/developer-minimal@v1",
    "theme_tokens": {
      "schema_version": 1,
      "palette_preset_id": "slate-indigo",
      "accent_hex": "#3B5BDB",
      "heading_font_id": "inter",
      "body_font_id": "inter",
      "density": "COMFORTABLE",
      "color_mode": "SYSTEM"
    }
  },
  "seo": {
    "meta_title": "Kabir Verma - Staff Systems Engineer",
    "meta_description": "Distributed systems and Python platform architectures.",
    "og_public_cdn_url": "https://media.portfoliobuilder.com/snapshots/0193.../9f86d081.webp",
    "robots_index": true,
    "canonical_url_mode": "SUBDOMAIN",
    "include_person_json_ld": true
  },
  "identity": {
    "full_name": "Kabir Verma",
    "headline": "Staff Systems Engineer",
    "avatar_public_cdn_url": "https://media.portfoliobuilder.com/snapshots/0193.../a1b2c3d4.webp",
    "location_label": "Bengaluru, IN (Hybrid)",
    "contact": {
      "public_email": null,
      "phone": null,
      "availability_status": "SELECTIVE",
      "cta_label": "View GitHub",
      "cta_url": "https://github.com/kabir-example"
    },
    "social_links": [
      {"platform": "GITHUB", "label": "GitHub", "url": "https://github.com/kabir-example"}
    ]
  },
  "sections": [
    {
      "slot_key": "SUMMARY",
      "title": "About",
      "layout_variant": "DEFAULT",
      "summary_ast": {"schema_version": 1, "type": "doc", "content": []}
    },
    {
      "slot_key": "EXPERIENCE",
      "title": "Experience",
      "layout_variant": "TIMELINE",
      "items": []
    }
  ],
  "public_media_manifest": [
    {
      "media_asset_id": "0193df75-1111-7000-8000-000000000099",
      "public_s3_key": "snapshots/0193df60.../a1b2c3d4.webp",
      "sha256": "a1b2c3d4..."
    }
  ]
}
```

- **Privacy & Security Guarantee (`INV-05`, `FR-MED-02`):** If `show_public_email_on_web = False` or `show_phone_on_web = False`, the snapshot assembler writes `null` into `snapshot_payload_jsonb` so private contact fields **never even enter** `published_versions` or Redis snapshot caches!

### 3.5 Immutable `ResumeSnapshotV1` (`resume_versions.snapshot_payload_jsonb`)

Captures the frozen ATS document structure (`FR-RES-03`, `OQ-RES-03`):
- `schema_version: 1`
- `resume_id`, `version_number`, `version_label`, `target_role_title`
- `layout`: `template_version_id`, `renderer_key`, `formatting_tokens` (`page_size: "A4" | "LETTER"`, `margin_preset`, `font_scale`)
- `header`: `full_name`, `headline`, `email`, `phone` (when `include_phone_on_resume = True`), `location_label`, `links`
- `sections`: ordered ATS section payloads (`SUMMARY`, `EXPERIENCE` with exact ordered `highlights` strings, `PROJECTS`, `SKILLS` grouped by category, `EDUCATION`, `CERTIFICATIONS`, `PUBLICATIONS`, `ACHIEVEMENTS`, `CUSTOM`).

### 3.6 `AISuggestion` Grounding, Candidate & Anti-Fabrication Contracts (`ADR-005`)

```python
class AISourceFactsV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    career_stage: str | None = None
    immutable_anchors: dict[str, str]  # e.g., {"role_title": "...", "organization_name": "...", "start_year_month": "2024-06"}
    user_supplied_text_or_bullets: list[str]
    allowed_skill_names: list[str] = Field(default_factory=list)
    target_role_context: str | None = Field(default=None, max_length=4000)  # Delimited untrusted JD (OQ-RES-04)

class AIValidationReportV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    passed: bool
    numeric_tokens_in_source: list[str]
    numeric_tokens_in_output: list[str]
    invented_numbers_blocked: list[str] = Field(default_factory=list)
    placeholder_tokens_blocked: list[str] = Field(default_factory=list)
    protected_entity_mismatch: list[str] = Field(default_factory=list)
    repair_retry_used: bool = False
```

---

## 4. Lazy & Online `JSONB` Schema Evolution Rules

Because `published_versions` and `resume_versions` are **strictly immutable historical snapshots**, and rolling `ECS Fargate` deployments run `vN` and `vN+1` containers simultaneously (`DOC-P3-06` Sec. 2.1), `JSONB` evolution follows four mandatory rules:

1. **Additive-First Within a `schema_version`:** Adding an optional field with a safe default (`new_flag: bool = False`) keeps `schema_version` unchanged (`1`) as long as older tasks tolerate or ignore unknown optional keys only on read adapters while write validation remains strict.
2. **Explicit `schema_version` Bump + Deterministic Read Upcasters (`v1 -> v2`):**
   - When a structural change occurs (e.g., `PublishedPortfolioSnapshotV1 -> PublishedPortfolioSnapshotV2`), a pure Python upcaster chain (`upcast_snapshot_v1_to_v2(raw_dict) -> dict`) transforms `v1` payloads in memory at read time (`< 0.2ms`).
   - **Immutable rows (`published_versions`, `resume_versions`, `audit_logs`) are NEVER rewritten in place** during a schema bump, preserving historical checksums (`content_checksum_sha256`) and zero-lock deployments.
3. **Background `ARQ` Compaction for Mutable Configs Only:** If a mutable draft column (`portfolios.theme_tokens_jsonb` or `professional_profiles.summary_ast`) advances to `schema_version = 2` and `v1` support is scheduled for eventual retirement, an idempotent batched `ARQ` job upgrades `100` rows per transaction during off-peak hours (`WHERE (theme_tokens_jsonb ->> 'schema_version')::int = 1`) before dropping the `v1` upcaster in a later release.
4. **CI Snapshot Fixture Regression Gate (Phase 8+):** Every historical `schema_version` (`v1`, `v2`, ...) retains golden JSON fixtures in `tests/backend/unit/jsonb_fixtures/` asserting 100% lossless deserialization through the current upcaster chain.
