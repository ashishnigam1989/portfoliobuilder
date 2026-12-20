# M2 Canonical Profile and Media

**Document ID:** `DOC-P9-02`  
**Phase:** Phase 9 - Iterative Module Implementation  
**Status:** `Proposed` (milestone implementation submitted for review)  
**Milestone:** `M2` Canonical profile and media  
**Stories:** `STY-M2-01` through `STY-M2-05`  
**Migration:** `0003_m2_profile_and_media` (`expand`)  
**Last Updated:** 2026-12-20

This note records the second Phase 9 milestone. It does not change any `OQ-*` status.

## What landed

The primary profile now supports the 18 career collections: experiences, highlights, experience skills, educations, skills, projects, project highlights, project skills, project media, certifications, publications, achievements, services, testimonials, custom sections, custom section items, social links, and import staging. Item ids stay stable across edits. A start month after the end month is `422`. A student can save education, projects, and skills with zero experiences.

Media upload intents reserve a private object. `validate_and_finalize_media` runs in `ARQ` after the completing transaction commits. Disallowed MIME types are rejected. Mismatched magic bytes and active content stay `QUARANTINED` and have no public or private download URL. A ready private image can be downloaded with a 60 second signature.

`RichTextDocV1` rejects script nodes, event-handler keys, and `javascript:` URLs. Completeness is the share of sections that are present. Hints name the empty section. They do not propose an employer.

## Open questions touched, status unchanged

| ID | Seam in this milestone |
|---|---|
| `OQ-PROF-02` | `POST .../profile/imports` returns `403` while `profile_import_enabled` is false and writes no profile rows. With the flag forced on, `PENDING_USER_REVIEW` does not change profile counts until commit. Discard changes nothing. The parser does not invent facts. |
| `OQ-PROF-01` | Custom sections accept the four layout hints. The question stays open. |
| `OQ-PROF-04` | Narrative fields store the sanitized AST. The rich-text question stays open. |
| `OQ-WS-03` | `POST /api/v1/workspaces/{id}/profiles` returns `403` while `additional_profiles_enabled` is false. |

## Local media adapter

There is no AWS account in this milestone. The media module writes bytes to `MEDIA_STORAGE_DIR` and returns an authenticated `PUT` on the API as the upload URL. Quarantine, workspace scope, and the private download URL use that store. A later deployment can replace the store with S3 without changing the profile foreign keys.

## Next milestone

`M3` Templates, drafts, and studio chrome. Do not start it in this pull request.
