# Local development

Use `python scripts/setup.py` followed by `docker compose up --build`. The setup script creates a private `.env` with random secrets and refuses to overwrite it. Compose provisions PostgreSQL, Redis, MinIO, migrations, API, worker, web and a localhost-only gateway.

The local administrator defaults to `admin@karma.local`; read the generated password from `.env`. Bootstrap only runs when no users exist. Changing `.env` afterward does not reset an existing user's password.

For frontend work, install with `npm ci` in `apps/web`, point `API_INTERNAL_URL` at the development API and run `npm run dev`. Keep the API's PUBLIC_ORIGIN equal to the browser origin. The Next rewrite provides same-origin API access outside the Compose gateway.

Use the synthetic fixture before confidential source documents. It deliberately contains an 80% land obligation but no actual possession evidence or cash-flow model. Correct behavior is Insufficient Evidence.

Backend tests create a fresh temporary SQLite database and private temporary object directory. They do not require Docker and do not transmit source text externally. The production configuration continues to use PostgreSQL, Celery and S3 storage.

Additional users can be created by an authorized deployment operator:

```bash
docker compose exec api python -m karma.create_user analyst@example.com analyst ORGANIZATION_ID
```

This reads the password interactively. Organization ID is visible in `/api/v1/me` for the logged-in admin. Organization self-service is not part of this release.
