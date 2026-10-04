# Validation record

## Completed here

- 15 backend tests passed: sign-in, persisted upload, private source retrieval, organization isolation, logout, cross-origin rejection, forged PDF rejection, encrypted PDF rejection, ZIP path traversal, analyst/admin authorization, deterministic finance, non-conventional IRR rejection, invalid source-quote rejection, out-of-scope airport classification, knowledge metadata/date/sector gates, no automatic activation, complete synthetic pipeline, actual PDF parsing, source citations, SSE reconnection, original-preserving field revision and HTML escaping. Several tests cover multiple assertions.
- Python source compilation succeeded.
- TypeScript strict checking succeeded.
- Next.js production build succeeded across all application routes. The execution container lacks a process RSS counter; optional memory telemetry was disabled for the build invocation only. That workaround is not part of the delivered application source.
- The actual supplied 184-page airport agreement was parsed and analyzed using the implemented backend pipeline with local private storage and SQLite. Result: Completed; 56 review candidates; seven missing requirements; 13 events; Insufficient Evidence; outside initial scope.
- The actual knowledge archive was ingested: 99 files, 98 distinct records, one exact duplicate, no manifest, all Pending Review. Text extraction reported no fatal per-file errors. This is not a content-accuracy or legal-version validation.
- Twelve XLS workbooks were inspected read-only; header records are included in the intake report.
- The synthetic fixture PDF was rendered and visually inspected.

## Not verified here

Docker is unavailable in this execution environment. The PostgreSQL/pgvector migration, MinIO, Redis/Celery inter-service delivery, full Compose startup, hard worker-failure handling and live hybrid retrieval must be checked on a Docker-capable host.

The external chat/embedding adapters are disabled and have not been tested against a live approved provider. Quote/schema validation has unit coverage, but semantic correctness, comprehensive extraction recall and provider-specific response behavior remain unvalidated.

A Playwright end-to-end test is included. The Chromium download failed in this environment, so browser interaction, responsive layout, accessibility and actual PDF-viewer navigation were not visually verified. A compiled frontend is not browser QA.

No production security, penetration, dependency vulnerability, performance or disaster-recovery certification is claimed. Native investor PDF/DOCX export is not included; printable HTML and structured JSON exports are implemented.
