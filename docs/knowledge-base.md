# Knowledge ingestion and retrieval

Upload a ZIP with `manifest.json` or `manifest.csv`. The example manifest contains deliberately incomplete metadata to illustrate required review. Filenames are relative paths inside the archive. JSON accepts a top-level `documents` array or an array directly. CSV arrays use JSON strings.

Without a manifest, ingestion still stores and inventories sources; it never automatically activates them. Exact duplicates are identified by SHA-256. PDF text is chunked per page (2,200-character windows / 1,800-character stride). XLS files remain stored for separate review and are not automatically indexed. No macros are executed.

Activation requires authority, jurisdiction, country, document type, project type, PPP model applicability, effective-from date, version, HTTPS source URL, official-source boolean, mandatory/advisory/reference classification and silo metadata, plus usable source text. Admin review is an attestation, not independent official-source verification. Ingestion must be repeated for a replacement source.

Supported statuses: Pending Review, Active, Superseded, Archived and Rejected. Active metadata cannot be edited until archived. A run snapshots source metadata, but retrieval rechecks current Active status so a revoked source cannot silently enter an in-progress run.

Full-text retrieval uses PostgreSQL `tsvector` and GIN indexing. When explicitly enabled and populated, semantic retrieval uses pgvector distances and reciprocal rank fusion with lexical results. RRF constants affect retrieval rank only, not a feasibility score. Embedding model names are stored to prevent mixing model spaces. Vector indexing is a configurable integration that has not been validated against a live provider in this environment.

The prototype fails closed on specific unreviewed PPP-model applicability: only sources reviewed as `All PPP models` are automatically retrievable until reviewed project-model metadata is implemented. Sector and jurisdiction are screened against detected context and the run date. Retrieval is partitioned by lifecycle silo metadata. Historical legal applicability and finer clause-specific relevance need further domain review. A broad retrieved reference is not treated as an automatic compliance determination.

Official URL ingestion is a future adapter. It requires approved domains, redirect validation, private-address blocking, download limits and Pending Review status. No crawler is included.
