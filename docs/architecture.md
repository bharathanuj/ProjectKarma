# Architecture

A modular multi-service prototype with business logic in Python. Next.js renders a real API-backed workspace; no project analysis state lives only in prompts or browser storage.

```mermaid
flowchart TD
    Browser["Next.js workspace"] --> Gateway["Same-origin gateway"]
    Gateway --> API["FastAPI access control"]
    API --> DB["PostgreSQL and pgvector"]
    API --> Objects["Private S3 / MinIO"]
    API --> Queue["Redis queue"]
    Queue --> Worker["Celery worker"]
    Worker --> Parser["Parser and OCR"]
    Worker --> Providers["Optional approved AI adapters"]
    Worker --> Rules["Provisional domain engine"]
    Rules --> DB
    Worker --> Objects
    DB --> Events["Persisted events"]
    Events --> API
```

## Trust boundaries

The gateway is the only exposed service. Users authenticate with random opaque session cookies; only session-token hashes are persisted. Passwords use salted scrypt. State changes require an exact configured Origin and cookies are HttpOnly/SameSite Strict. Secure cookies are enabled for HTTPS deployment. API calls check project/knowledge organization ownership. The bucket is private and originals are proxied through authenticated API endpoints rather than exposed by public URLs.

The current development deployment has local passwords, no SSO/MFA, no antivirus sandbox, no sophisticated permission hierarchy and no managed backup/retention service. These are production gates, not implemented capabilities.

## Provider abstraction

Parser, OCR, LLM, embeddings and reranker interfaces separate vendor behavior from domain logic. Compatible HTTPS chat and embedding adapters are provided. Reranking remains an interface. No provider is enabled by default. Model output must match a Pydantic schema and each supporting quote must occur in the cited source location. Exact-quote validation is necessary but does not establish entailment or legal correctness.

## Recovery

A run is committed before queue submission. Submission failures mark it Failed. Worker task failures/timeouts have failure recording. There is no transactional outbox or watchdog for a host-wide abrupt outage; those remain deployment hardening work. Retries are new runs. A run row lock guards duplicate processing; project locking serializes run creation in PostgreSQL.
