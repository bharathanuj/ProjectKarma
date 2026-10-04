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

## Optional external adapters

Set LLM_ENABLED=true only after approving the provider, then supply LLM_BASE_URL (HTTPS base ending at the API version, not the chat endpoint), LLM_API_KEY and LLM_MODEL. The adapter appends `/chat/completions`. Some providers may need an adapter adjustment.

For hybrid retrieval, also set EMBEDDINGS_ENABLED=true and EMBEDDING_MODEL, then ingest sources to populate vectors. The adapter appends `/embeddings`. Existing unembedded sources remain available to lexical retrieval; they require re-ingestion in a fresh reviewed version for embeddings in this release.

These adapters are implemented but not live-tested here. Reranker integration remains an interface.
