# M3 Templates, Drafts, and Studio Chrome

**Document ID:** `DOC-P9-03`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M3` Templates, drafts, and studio chrome  
**Stories:** `STY-M3-01` through `STY-M3-06`  
**Migration:** `0004_m3_templates_and_drafts` (`expand`)  
**Last Updated:** 2026-12-20

This note records the third Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

A workspace can create a draft portfolio from the starter template catalog, choose visible sections and profile items, save schema-checked theme tokens, and preview the draft while signed in. Switching templates keeps profile rows, item selections, and copy overrides. Slots the new template does not render stay stored and come back as `unmapped_slot_warnings`.

Copy overrides do not write the profile. Promote is a separate call and requires `profile:write`. Clearing an override shows the canonical profile value in the draft preview again. The preview route is `401` without a session and sends `Cache-Control: private, no-store`. The dashboard counts portfolios in the current workspace only.

Public hosts still render the unpublished page with HTTP `404`. They do not call workspace APIs. Publish, unpublish, and public resolve stay unmounted.

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-TPL-01`, `OQ-RES-02` | The seed catalog is reference data. API and studio copy say the count does not close the question. |
| `OQ-TPL-02` | Preview is a first-party renderer fed by schema and tokens. No user script runs. |
| `OQ-TPL-03`, `OQ-UX-01` | The editor writes only tokens declared on `ThemeTokensPayloadV1`. Contrast failures return `422` and are not saved. Palette values are sample data. |
| `OQ-TPL-04` | A draft pins one template version. Nothing auto-upgrades a published snapshot, because publish is not in this milestone. |
| `OQ-PROF-03` | Override and promote are separate calls. |
| `OQ-PUB-01` | Create checks `EntitlementServicePort` for `MAX_PORTFOLIOS`. The seed row is `UNLIMITED`. The portfolio module does not hardcode a cap. |
| `OQ-WS-04` | `POST .../review-comments` returns `403` and writes no row. |
| `OQ-UX-04` | Studio controls do not add decorative motion. `prefers-reduced-motion` stays in the base stylesheet. |

## Next milestone

`M4` Publish Mode A and Mode B. Do not start it in this pull request.
