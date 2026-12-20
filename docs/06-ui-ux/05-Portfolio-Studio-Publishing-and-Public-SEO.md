# Phase 6: Portfolio Studio, Publishing, Custom-Domain DNS, and Public SEO

**Document ID:** `DOC-P6-05`  
**Phase:** Phase 6 - UI/UX and Design System Specification  
**Status:** `Proposed` (Incorporating `Confirmed` `ADR-004`, `ADR-006`, `ADR-009`; Submitted for Phase 6 Engineering Lead Review Gate)  
**Repository:** `ashishnigam1989/portfoliobuilder`  
**Last Updated:** 2026-12-20  
**Related Specs:** [`03-Profile-Template-Portfolio-and-Resume-APIs.md`](../05-api-design/03-Profile-Template-Portfolio-and-Resume-APIs.md), [`04-Public-Resolver-Custom-Domain-and-Analytics-APIs.md`](../05-api-design/04-Public-Resolver-Custom-Domain-and-Analytics-APIs.md), [`04-Publishing-Routing-and-Custom-Domain-TLS.md`](../03-system-architecture/04-Publishing-Routing-and-Custom-Domain-TLS.md)

---

## 1. Purpose

This document specifies Portfolio Studio (`UJ-04`), lossless `TemplateVersion` switching (`INV-04`), the publish lifecycle (`UJ-05`, `INV-05`), the three URL modes including the custom-domain DNS wizard (`ADR-006`), and the public portfolio document head (`NFR-SEO-01`).

`OQ-TPL-01`, `OQ-TPL-03`, `OQ-TPL-04`, `OQ-PUB-01`..`OQ-PUB-05`, `OQ-PROD-01`, and `OQ-PROD-03` stay `Open`. Screens follow API payloads and entitlement flags.

---

## 2. Portfolio List and Create

`SCR-PRT-01` lists portfolios from `GET .../portfolios`. Each card shows draft status, pinned template name and semver, and the live URL when a `PublishedVersion` exists. "Create portfolio" calls `POST .../portfolios` when `portfolio:write_draft` is granted and the entitlement allows another portfolio (`OQ-PUB-01`). On denial, the card explains the capability and links to billing without naming an unlisted price (`OQ-BILL-01`).

`SCR-PRT-02` is the template step for a new portfolio:

1. `GET /api/v1/templates?template_kind=PORTFOLIO` with optional persona filter (`OQ-TPL-01`).
2. Each card shows `display_name`, `persona_category`, and a preview rendered from the template's sample fixture, plus a second action "Preview with my profile" that calls the draft preview only after a portfolio shell exists, or a local sample assembled from the primary profile for display inside the studio (the preview endpoint is `GET .../portfolios/{id}/preview` and is labeled "Draft preview").
3. Choosing a template sends `template_version_id` of the active semver on create. The portfolio stores that pin. Published pages keep their own pin until republish (`OQ-TPL-04`).

---

## 3. Studio Canvas (`SCR-PRT-03`)

At `xl` the page is a control column plus a preview frame. The preview loads `GET .../preview` with `Cache-Control: private` and a visible "Draft preview" label. Frame toggles set the iframe width to `320`, `768`, and `1280` CSS pixels (`FR-CMS-03`). The preview document is the same RSC template used for publish, fed by the draft projection, so section mapping matches production.

| Panel | Screen | Save |
|---|---|---|
| Sections | `SCR-PRT-04` | `PUT .../sections` and `PUT .../sections/{id}/items` with `If-Match` |
| Theme | `SCR-PRT-05` | `PATCH` portfolio `theme_tokens` (`DOC-P6-02` Sec. 4) |
| Copy | `SCR-PRT-06` | `PUT` / `DELETE` copy overrides |
| SEO | `SCR-PUB-04` | `PATCH` `seo_settings` |
| Publish | `SCR-PUB-01` | `POST .../publish` |

`WS_REVIEWER` gets the preview and comments, with the save controls removed.

### 3.1 Section and Item Curation (`SCR-PRT-04`)

Sections come from `slot_schema.supported_slots`. For each slot the user can:

- Show or hide the section.
- Reorder sections.
- Pick a `layout_variant` from `layout_variants_by_slot` when the schema lists more than one.
- Set an optional heading override.
- Toggle `is_visible` and `is_featured` on profile items, and reorder them.

Hiding an item on the portfolio does not delete the profile row. A link "Edit in profile" opens `SCR-PRF-*` for that entity.

### 3.2 Copy Overrides (`SCR-PRT-06`, `OQ-PROF-03`)

Editing a headline, summary, or item blurb inside the portfolio asks:

1. **Keep on this portfolio** (default): `PUT .../copy-overrides`. Canonical profile text is unchanged.
2. **Update my profile** : `POST .../copy-overrides/{id}/promote` with `If-Match` on the profile field. This is a separate button, "Update profile", after the override exists.

"Use profile text" calls `DELETE` on the override and the preview returns to canonical inheritance. When `canonical_source_sha256` no longer matches the profile, the panel says "The profile text changed since this override was written" and offers "Keep override" and "Use profile text". It does not auto-replace either side.

AI improve on an override uses `SCR-AI-02` with scope copy "This suggestion updates the portfolio override".

---

## 4. Lossless Template Switch (`INV-04`)

`SCR-PRT-07` opens from "Change template".

1. The catalog highlights the current `template_version_id`.
2. Selecting another template shows a summary before the request: "Your profile, selected items, SEO, and compatible text overrides stay. The live site stays on the current published version until you republish."
3. `POST .../switch-template` sends `version`, `target_template_id`, and `preserve_compatible_theme_tokens: true` unless the user clears "Keep compatible colors and fonts".
4. The result panel lists `remapped_section_count`, `preserved_item_selections_count`, `preserved_copy_overrides_count`, and each `unmapped_slot_warnings[]` message from the API (for example a template that does not render `SERVICES`).
5. The warning states that the hidden slot's configuration remains stored for a later switch back.
6. `live_published_version_untouched: true` is shown as "Published site unchanged".
7. `409` reloads the portfolio version and asks the user to repeat the switch.

The switch never calls profile `DELETE`. The preview refreshes from the new `renderer_key`.

Minor and patch pins follow the API's selected `template_version_id`. The UI does not auto-upgrade a published snapshot (`OQ-TPL-04`). A studio notice may say a newer semver exists when `GET .../versions` returns one, with an explicit "Update draft template" action that is the same switch call.

---

## 5. Publish Lifecycle (`SCR-PUB-01`)

The checklist is computed from the draft plus `GET .../ai/suggestions?status=PENDING_REVIEW`:

| Check | Blocking |
|---|---|
| `display_name` and `headline` present | Yes |
| At least one URL mode active (slug claimed, and for Mode C a domain in `ACTIVE`) | Yes |
| No `PENDING_REVIEW` suggestion on included fields | Yes, with links to `SCR-AI-02` |
| Selected media is `READY_PRIVATE` | Yes |
| Custom domain still `PENDING_DNS` is not selected as the only URL | Yes |
| Theme contrast accepted by a prior save | Yes if the last save returned `THEME_CONTRAST_VIOLATION` |

Publish sends `POST .../publish` with `If-Match` and one `Idempotency-Key`. Success shows version number, timestamp, and the reachable URLs from the response (`platform.com/{slug}`, `{slug}.{platform-domain}`, verified custom hosts). Copy uses `{platform-domain}` from configuration (`OQ-PROD-01`).

After publish, the canvas keeps the "Draft preview" label and adds "Live version {n} is public. Further edits stay in draft until you republish."

| Action | Confirm copy | Call |
|---|---|---|
| Republish | "Replace the live site with the current draft as version {n+1}." | `POST .../publish` |
| Unpublish | "The public URL will stop showing this portfolio. Your draft stays in the workspace." | `POST .../unpublish` |
| Rollback | Lists prior versions from `GET .../published-versions`. "Publish version {k} again as version {n+1}." | `POST .../rollback` |

Rollback creates a new version number. It does not edit the historical snapshot in place.

---

## 6. Slug and Platform URL Modes (`SCR-PUB-02`)

| Mode | Pattern | Controls |
|---|---|---|
| A Path | `https://{platform-domain}/{slug}` | Slug field, availability check, claim |
| B Subdomain | `https://{slug}.{platform-domain}` | Toggle "Also serve the subdomain" via `PATCH .../slug` when the API exposes mode flags (`OQ-PUB-02` stays `Open`; the toggle follows the payload) |
| Canonical | One of the active modes | Select "Preferred canonical URL" stored with SEO settings |

Slug rules shown next to the field: lowercase letters, digits, single internal hyphens, length `3..40` (`Proposed` in `DOC-P2-04` Sec. 3.3). Reserved failures use `RESERVED_SYSTEM_HANDLE` copy: "This address is reserved." Alternatives come from `suggested_alternatives`.

Rename uses `POST .../slug` (claim or rename) and explains cooldown: previous links may redirect for a period (`COOLDOWN_REDIRECT`, `308`). The UI does not promise a specific cooldown length while `OQ-PUB-02` is `Open`. Release uses `DELETE .../slug` with a confirm that public path and subdomain will stop.

---

## 7. Custom Domain DNS Wizard (`SCR-PUB-03`)

The wizard is a stepper. It is shown when the user chooses "Add a custom domain". If `CUSTOM_DOMAIN_ENABLED` is false, step 0 is an entitlement explanation and a link to `SCR-BIL-01`, and later steps are not interactive (`OQ-BILL-01`).

```mermaid
flowchart TD
    ent{CUSTOM_DOMAIN_ENABLED} -->|no| bill[Link to billing]
    ent -->|yes| host[Enter hostname and role]
    host --> reg["POST .../domains"]
    reg --> dns[Show TXT and CNAME records]
    dns --> verify["POST .../verify"]
    verify --> poll[Poll GET domain]
    poll --> active[ACTIVE: domain can be published]
    poll --> tls[PROVISIONING_TLS: extra ACM record if returned]
    poll --> fail[Show failure_reason_code and records again]
```

### 7.1 Steps

| Step | User action | API and UI |
|---|---|---|
| Hostname | Enter `www.example.com`. Choose `domain_role` `PRIMARY_WWW`. Apex redirect is a second optional row when the API accepts `APEX_REDIRECT` (`OQ-PUB-04` stays `Open`). | Client checks the host is not a `{platform-domain}` suffix. |
| Register | "Create verification records." | `POST .../portfolios/{id}/domains` with `Idempotency-Key`. `201` returns `status: PENDING_DNS` and `dns_records_required`. No certificate is requested in the copy. The screen says "Ownership is checked before a certificate is issued." |
| DNS | Definition list of records: type, host, value, purpose (`OWNERSHIP_VERIFICATION`, `TRAFFIC_ROUTING`, later `TLS_CERTIFICATE_VALIDATION`). Each value has "Copy". | Records render in `--studio-font-mono`. |
| Verify | "I added these records. Check DNS." | `POST .../domains/{id}/verify` returns `202` and `VERIFYING`. Poll `GET .../domains/{id}` about every 5 seconds while `VERIFYING` or `PROVISIONING_TLS`, with a manual "Check again" button. Rate-limit `429` from `rl:domain:verify` disables the button and shows the retry time. |
| Result | Status badge plus text. | `ACTIVE`: "Domain verified and certificate issued." `PROVISIONING_TLS`: if `dns_records_required` gains an ACM CNAME, the wizard returns to the DNS step for that record. `DEGRADED` or failure: show `failure_reason_code` in plain language and the last attempts from `GET .../verification-attempts`. |

Remove domain is on the detail page: "Remove {hostname}. Public traffic and the certificate mapping stop." `DELETE .../domains/{id}` sets the row `REVOKED` server-side. The wizard does not call `/internal/v1/domains/tls-allow`. That route is VPC-internal (`DOC-P5-04` Sec. 2.4).

Unverified hosts are absent from the publish URL list. The public renderer never offers a "preview on the custom domain" until status is `ACTIVE`.

---

## 8. Public Portfolio Document (`SCR-SITE-01`)

`proxy.ts` rewrites Mode A, B, and C to `/_sites/[siteKey]`. The page renders only `PublicPortfolioResolveResponse` for a published snapshot (`DOC-P5-04` Sec. 1).

### 8.1 Outcomes

| `resolution_outcome` or status | Screen |
|---|---|
| Snapshot `200` | `SCR-SITE-01` semantic HTML from the pinned `renderer_key` and frozen theme tokens |
| `308` redirect (`COOLDOWN_REDIRECT` or apex) | Browser follows `Location`. The page does not render another tenant's portfolio. |
| `404` draft, missing, unverified domain, or unpublished | `SCR-SITE-02` generic "This page is not available." No workspace name, no draft content. |
| `SUSPENDED_MODERATION` | `SCR-SITE-02` with the same generic body (`OQ-OPS-03`). |

`ETag` and `If-None-Match` are forwarded. HTML cache headers stay `public, s-maxage=60, stale-while-revalidate=300` as the API specifies. The public client sends no cookies.

### 8.2 Head, Canonical, and Social Cards (`NFR-SEO-01`)

From the snapshot `seo` object and identity block (`DOC-P4-04` Sec. 3.4):

| Tag | Source |
|---|---|
| `<title>` | `seo.meta_title`, falling back to `{full_name} - {headline}` truncated for display |
| `meta name="description"` | `seo.meta_description` |
| `link rel="canonical"` | The canonical mode URL in the snapshot (`PATH`, `SUBDOMAIN`, or `CUSTOM_DOMAIN`) |
| `meta name="robots"` | `index,follow` when `robots_index` is true; `noindex,nofollow` when false (`OQ-PROD-03`) |
| `og:title`, `og:description`, `og:url`, `og:type=profile` | Same title, description, and canonical URL |
| `og:image` | `seo.og_public_cdn_url` when present, else the snapshot avatar CDN URL when the user published an avatar |
| `twitter:card` | `summary_large_image` when an OG image exists, otherwise `summary` |
| JSON-LD `Person` | Emitted only when `include_person_json_ld` is true. Properties are limited to name, url, jobTitle (headline), and `sameAs` from social links that are visible on the snapshot. Email and phone are included only when the snapshot's contact flags say they are public. |

`SCR-PUB-04` edits `PortfolioSeoSettingsV1`: `meta_title` (`<= 70`), `meta_description` (`<= 160`), `og_image_media_id` (purpose `OG_IMAGE`, same workspace), `robots_index` (default true, labeled "Allow search engines to index this portfolio"), `include_person_json_ld`. A character count sits on the title and description. The studio preview of the card uses the draft values and is labeled "Draft card preview".

There is no public directory or search page (`OQ-PROD-03`). Marketing does not list user portfolios.

### 8.3 Public Page Behavior

- One `h1`: the person's name from the snapshot.
- Sections follow the snapshot's ordered visible slots.
- Contact links that are URLs use `rel="noopener noreferrer"` when opened in a new tab.
- A cookieless analytics beacon (`POST /api/v1/public/analytics/events` with `site_beacon_token`) fires once per page view from the snapshot. The page sets no analytics cookie and shows no consent banner for that beacon because the API contract is cookieless (`FR-ANL-01`). If `OQ-OPS-01` later requires a banner, it can wrap this call; the spec does not add a tracker beyond the beacon.
- `SCR-PUB-05` in the studio reads `GET .../analytics/summary` for owners: views and referrer rollups the API returns. It does not show visitor-level identities.
- Abuse: the public footer links to `/abuse` on the APP host (`SCR-MKT-06`, `POST /api/v1/public/abuse-reports`).

### 8.4 Shared Links (`SCR-SITE-03`, `OQ-PUB-05`)

While `OQ-PUB-05` is `Open`, the share panel renders only if `GET/POST .../shared-links` is enabled for the workspace. Creating a link asks for an optional passphrase. The public `/s/{token}` page calls `POST /api/v1/public/shared/{token}/unlock` when a passphrase is required, then renders the published snapshot or resume version the link targets. Draft bodies are not an unlock target.

---

## 9. Studio Analytics Empty and Error States

| State | Copy |
|---|---|
| Never published | "Publish to start collecting visits." |
| Domain `PENDING_DNS` | Wizard link. The hostname is not shown as a live URL. |
| Preview load failure | "Draft preview failed to load." Retry. The public site is not affected. |
| `THEME_CONTRAST_VIOLATION` | The accent field explains the pair fails WCAG AA and keeps the last saved tokens. |
