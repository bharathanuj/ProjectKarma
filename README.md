# Project KARMA

A working first prototype for concession-agreement evidence review. This release is **not the completed production Phase 1 system** and must not be represented as a validated investment, legal or regulatory assessment.

The application has a Next.js/React interface, FastAPI API, SQLAlchemy relational model, Celery worker, PostgreSQL/pgvector schema, Redis queue and private MinIO storage. Real document processing emits persisted analysis events. No simulated analysis timer or fabricated financial result is used.

## Run locally

Prerequisites: Docker Engine with Compose v2, Python 3 for the setup script, and internet access to pull images and build dependencies.

```bash
python scripts/setup.py
docker compose up --build
```

Open http://localhost:8080. The local email and randomly generated password are in `.env`. The API and object store are not exposed directly to the host. The gateway binds only to localhost. Do not use the local-development configuration as an internet-facing production deployment.

Upload `tests/fixtures/synthetic-agreement.pdf` to try the entire workflow, or upload your own agreement. To import the supplied files, use the UI or install `httpx` and run:

```bash
export KARMA_PASSWORD='your-local-admin-password'
python scripts/import_inputs.py --agreement '/path/MCA_For working.pdf' --knowledge '/path/Knowledge base.zip'
```

The original user PDFs and ZIP are intentionally not redistributed in this source package. The intake inventory and extracted review report are included under `reports/`.

## What works in this build

- Sign-in, admin/analyst roles, organization-scoped records and cookie sessions.
- Project creation, private PDF/DOCX upload, document checksums and authenticated original-file access.
- Asynchronous Celery document analysis, persisted events and SSE reconnection.
- Page-preserving PDF text extraction, Tesseract OCR fallback, DOCX paragraph references.
- Deterministic clause screening across all seven lifecycle silos, source excerpts and original-page links.
- Provisional CSF/KPI framework, evidence gaps and clearly labelled analytical dependency map.
- Separate contractual and overall assessment fields, deliberately returning Insufficient Evidence while rules remain unvalidated.
- Knowledge ZIP inventory, duplicate detection, PDF text indexing, metadata review and activation gates.
- Applicability-filtered full-text retrieval; configurable embedding adapter and PostgreSQL reciprocal-rank hybrid retrieval.
- Schema-validated optional AI field extraction with exact-source-quote checks.
- Audited human field corrections that preserve original extractions.
- Analysis history, JSON evidence export and printable HTML report export.
- Separate deterministic NPV, conventional-cash-flow IRR and DSCR sensitivity calculator.

## Important boundaries

Default processing is deterministic **candidate screening**, not full semantic contract analysis. Candidates are capped at eight per silo; the screen is not an exhaustive legal clause review. Every candidate requires human verification. A detected clause does not establish adequacy or fulfilment.

The optional external AI and embedding adapters are disabled by default. No uploaded text is sent to an external model until the deployment administrator explicitly configures and enables an approved HTTPS provider. Hosted provider calls, embeddings and PostgreSQL vector retrieval have not been live-tested in this environment.

No validated verdict rules or calibrated confidence percentages have been supplied. The prototype therefore abstains from Feasible/Not Feasible conclusions. The confidence label is qualitative and explicitly uncalibrated. Numerical KARMA scoring is disabled.

Knowledge metadata review is mandatory. Missing provenance or applicability cannot be silently filled from filenames. XLS reference files are retained for review but not indexed into automatic retrieval. The supplied worksheets are BoQ templates, not an established Delhi Airport cash-flow model.

Human revisions affect the displayed field and audit trail. They do **not** silently recompute existing assessments. A full analyst-adjudication and reassessment workflow is still needed.

## Supplied-file validation

The uploaded `MCA_For working.pdf` is a 184-page Operation, Management and Development Agreement for Delhi Airport, between Airports Authority of India and Delhi International Airport Private Limited, dated 4 April 2006 on its cover. It is not a Maharashtra road/highway MCA.

A real parser/pipeline run completed locally: 184 pages, 56 candidate findings, seven missing-evidence requirements, 13 persisted events, and an Insufficient Evidence result with an out-of-scope flag. This does not establish extraction accuracy or financial feasibility.

The ZIP contains 99 files: 87 PDFs and 12 XLS workbooks. It has no manifest. One exact duplicate leaves 98 distinct source records. The file named `The Indian Tramways Act, 1886.pdf` is byte-identical to the RFCTLARR 2013 PDF under the Indian Code folder. All imported sources remain Pending Review.

## Validation and remaining work

See [validation.md](docs/validation.md), [acceptance-matrix.md](docs/acceptance-matrix.md) and [deployment.md](docs/deployment.md). Backend tests and the frontend production build were run. Docker Compose, PostgreSQL/Redis/MinIO integration, live providers, and browser end-to-end tests still require verification on a suitable host.

## Developer checks

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r services/api/requirements.txt pytest==8.4.0
pytest tests -q
cd apps/web
npm ci
npm run typecheck
npm run build
# Start Compose first, then provide KARMA_PASSWORD:
npx playwright install chromium
npx playwright test
```

The backend test harness uses an isolated SQLite database and local private file storage. This exercises application behavior without substituting it for PostgreSQL/MinIO deployment verification.
