# Deployment status and gates

This source package is not a live deployment. The approved Python/Celery/PostgreSQL architecture requires a host that runs these services; a static or Cloudflare-Worker-only site host cannot run the complete application unchanged.

## Deployment choices still needed

- Target cloud/account and permitted data region.
- Approved external AI provider and whether agreement text may be transmitted to it.
- Organization identity policy (local prototype accounts vs. SSO/MFA).
- Document retention, backups and deletion requirements.

## Required before external exposure

1. Validate `docker compose up --build` on a Docker-capable host, including PostgreSQL migration, MinIO readiness, queue delivery and worker restart cases.
2. Terminate TLS; set PUBLIC_ORIGIN to the exact HTTPS origin and COOKIE_SECURE=true.
3. Use managed secret storage, rotate development credentials, restrict network access and verify object-store policy/encryption.
4. Add malware scanning and parser isolation/resource budgets for untrusted documents. Current file signature and ZIP-bomb protections are not antivirus scanning.
5. Run dependency vulnerability scanning and security review; lock/pin reviewed deployment images and transitive packages.
6. Add SSO/MFA/password reset and supported user/organization lifecycle where needed.
7. Configure backups, recovery tests, retention/deletion, durable audit export and monitoring.
8. Add queue outbox/reconciliation and host-loss recovery. Existing task failure handlers are not a complete disaster-recovery design.
9. Run the supplied browser E2E workflow and accessibility/responsive inspection.
10. Validate AI extraction accuracy, applicability filtering and domain decision rules with reviewed documents before stronger feasibility verdicts.

## Free hosted demo

The root `render.yaml` defines a Docker web service and a private Key Value instance on Render's Free plan. The service runs Alembic migrations before opening its HTTP port. It uses the existing inline mode for analysis and Key Value for login throttling.

1. Create a dedicated Supabase Free project for KARMA. Disable the Supabase Data API because KARMA connects directly to PostgreSQL. Create a private Storage bucket named `karma-private`, enable S3 access and generate server-side S3 credentials.
2. In Render's Blueprint setup, enter `DATABASE_URL` using the Supabase session pooler on port 5432. Keep the copied host and username, use `postgresql+psycopg://`, URL-encode the database password, and append `?sslmode=require` if the URL has no existing query. Enter `S3_ENDPOINT`, `S3_REGION`, `S3_ACCESS_KEY` and `S3_SECRET_KEY` from Supabase. Set `BOOTSTRAP_EMAIL` and a unique strong `BOOTSTRAP_PASSWORD`. Store these values in Render's environment settings.
3. After the Render `/ready` endpoint succeeds, set `API_INTERNAL_URL` in Vercel's Production environment to the Render service's HTTPS origin and redeploy the frontend. `PUBLIC_ORIGIN` in Render must match the frontend's public HTTPS origin exactly. Verify sign-in, upload and background analysis using `tests/fixtures/synthetic-agreement.pdf`.

Render can spin down the API while idle and can restart it during processing. Inline analysis runs in that process. Use synthetic documents for the hosted demo until the public-deployment checks above are complete.

## Optional external adapters

Set LLM_ENABLED=true only after approving the provider, then supply LLM_BASE_URL (HTTPS base ending at the API version, not the chat endpoint), LLM_API_KEY and LLM_MODEL. The adapter appends `/chat/completions`. Some providers may need an adapter adjustment.

For hybrid retrieval, also set EMBEDDINGS_ENABLED=true and EMBEDDING_MODEL, then ingest sources to populate vectors. The adapter appends `/embeddings`. Existing unembedded sources remain available to lexical retrieval; they require re-ingestion in a fresh reviewed version for embeddings in this release.

These adapters are implemented but not live-tested here. Reranker integration remains an interface.

## Local Knowledge Base worker

Deploy the API containing migration `0002` before starting the worker. Set
`KNOWLEDGE_LOCAL_WORKER=true` on the API once the local worker is ready.
Without it, the existing embedded-text ingestion remains available.

On a trusted computer, install Python 3.12, Poppler (`pdftoppm`), Tesseract
and your language packs. Start with English, Hindi and Marathi. Verify them
with `tesseract --list-langs` and set `KNOWLEDGE_OCR_LANGUAGES=eng+hin+mar`
in the worker environment. For automatic recognition add other installed
language packs as needed. A language override resolves shared scripts such
as Hindi and Marathi. Auto defaults Devanagari to Hindi. Low-quality scans
and mixed scripts should be spot-checked against the original pages.

Create a local virtual environment and install both requirements files.
Use the appropriate PyTorch CPU installation for your OS. Accept the
[IndicTrans2 model conditions](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M)
and authenticate with Hugging Face on that computer. The worker pins the
model revision. To override it, set `KARMA_INDIC_MODEL_REVISION` to an exact
commit SHA after reviewing its code. The first non-English passage
triggers the model download. Document text is translated locally.

```sh
python -m pip install -r services/api/requirements.txt -r services/api/knowledge-worker-requirements.txt
# From services/api, after configuring the environment:
python -m karma.knowledge_worker
```

Configure the worker with KARMA's own PostgreSQL session-pooler URL and
private object storage settings. Use local environment variables or a
protected environment file and leave AI/embedding providers disabled
when running fully local processing. Keep these credentials on the worker
machine. To avoid daily setup, configure your OS to run the command at
sign-in and restart it after failures.

Jobs stay in PostgreSQL while the worker is offline. A single worker
claims jobs, checkpoints every finished page, and resumes interrupted
jobs. Re-upload a failed source to retry after fixing its OCR or
translation setup. Identical completed sources are skipped. In KARMA,
upload one PDF or a ZIP, verify the source pages and English text, and
then activate the source after completing its metadata.
