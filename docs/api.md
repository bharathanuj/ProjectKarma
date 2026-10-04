# API contract

The complete generated contract is `packages/domain-schemas/openapi.json`. FastAPI exposes `/docs` on the internal API service. All application routes use `/api/v1` and authenticated cookies except login; modifications require an Origin matching PUBLIC_ORIGIN.

| Area | Routes |
|---|---|
| Session | POST `/login`, POST `/logout`, GET `/me` |
| Projects | GET/POST `/projects`, GET `/projects/{id}` |
| Documents | POST `/projects/{id}/documents`, GET `/documents/{id}/content` |
| Analysis | POST `/projects/{id}/analysis`, GET `/analysis`, GET `/analysis/{id}` |
| Progress | GET `/analysis/{id}/events` (SSE, Last-Event-ID sequence) |
| Review | POST `/fields/{id}/reviews` |
| Export | GET `/analysis/{id}/export` (JSON), GET `/analysis/{id}/report` (printable HTML) |
| Knowledge | POST `/knowledge/upload`, GET `/knowledge/jobs/{id}`, GET `/knowledge/documents` |
| Governance | PATCH `/knowledge/documents/{id}`, POST `/knowledge/documents/{id}/{activate,archive,reject,supersede}` |
| Source | GET `/knowledge/documents/{id}/content`, GET `/knowledge/evidence/{id}` |
| Framework | GET `/framework` |
| Finance | POST `/finance/calculate` (standalone assumptions only) |
| Health | GET `/health`, GET `/ready` |

Analysis creation returns 202 and the persisted run. Source-file access uses authenticated proxying rather than public URLs. Knowledge uploads can be up to 150 MB, with bounded decompression. Agreements are limited to 50 MB. The web app keeps result queries keyed by run ID.
