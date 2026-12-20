# M5 Resume Studio

**Document ID:** `DOC-P9-05`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M5` Resume Studio and PDF export  
**Stories:** `STY-M5-01` through `STY-M5-03`  
**Migration:** `0006_m5_resume_studio` (`expand`)  
**Last Updated:** 2026-12-20

This note records the fifth Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

A workspace owner can create role-targeted resumes, curate profile items and highlight bullets, and switch ATS layouts without dropping selected items (`INV-04`). Resume edits stay on the resume. They do not change the canonical profile or any portfolio unless the owner explicitly promotes a copy override.

Saving a version freezes `ResumeSnapshotV1`. Later profile edits change the draft preview and leave the stored snapshot unchanged. Restore copies that snapshot back into the draft and leaves the historical version intact.

PDF export runs only from a saved version. A draft with no version returns `422 RESUME_VERSION_REQUIRED`. `DOCX` returns `422 EXPORT_FORMAT_NOT_ENABLED` while the enabled list is `PDF`. The download is a private 60-second signed GET. The public portfolio renderer does not receive that URL.

`SCR-RES-07` is not built. Billing checkout and the B2B cohort console are not in this milestone.

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-RES-01` | `DOCX` remains in the enum and is rejected unless the enabled-format setting lists it. The default list is `PDF`. |
| `OQ-RES-02` | The three seeded resume layouts stay reference data. The studio says the count is still open. |
| `OQ-RES-03` | Versions store `ResumeSnapshotV1`. There is no live-linked version mode. |
| `OQ-RES-04` | Job-description tailoring is not shown. `AI_TAILOR_RESUME_TO_ROLE` stays disabled. |
| `OQ-BILL-01` | Resume creation checks `MAX_RESUMES`. A denial links toward billing and does not invent a price. |

## Next milestone

`M6` AI suggestion gate. Do not start it in this pull request.
