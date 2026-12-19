# Phase 4: Database Design

**Status:** `Pending Phase Gate`  
**Prerequisites:** Approved Phase 2 PRD and Phase 3 System Architecture

## Purpose
Design normalized logical and physical database schemas that enforce workspace tenant isolation (`ADR-003`), preserve `Professional Profile` as the single structured source of truth (`ADR-004`), version `Templates`, `Portfolios`, `PublishedVersions`, and `Resumes`, and track `AISuggestions`, `AIUsage`, and `AuditLogs`.

## Expected Deliverables
- `01-Logical-and-Physical-ERD.md` - Complete entity-relationship diagram and table definitions.
- `02-Tenancy-and-Integrity-Constraints.md` - Workspace foreign-key scoping, ownership invariants, and cascade/deletion policies.
- `03-Indexing-Versioning-and-Storage.md` - Slug/subdomain/custom-domain uniqueness constraints, snapshot storage, and query indexing strategy.
- `04-Migration-and-Retention-Policy.md` - Zero-downtime migration conventions, backup/restore assumptions, and privacy erasure cascades.

## Gate Exit Criteria
- Engineering Lead schema approval; no database migrations may be authored prior to passing this gate.
