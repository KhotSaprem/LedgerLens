# Implementation status

## Implemented and verified
- Full-stack backend suite and legacy compatibility test: 11 pytest cases passed against an isolated PostgreSQL 17 database with synchronous task dispatch in the API tests.
- React, TypeScript, Tailwind, Recharts and Vite production build passed.
- Separate Edge smoke test passed through all six screens using a real asynchronous Celery worker, Redis and PostgreSQL. It verified the synthetic demo, sales CSV upload, financial totals, currency switch, findings drill-down, transaction export, rejection download, persistence after reload and workspace reset.
- Source-aware templates and aliases, repeated file and job idempotency, conflicting references, invalid values, status mapping, mixed currencies, isolated sessions, evidence, and formula-safe exports are covered by tests.
- Docker and Nginx configuration, TLS example, health checks and deployment scripts included. The production Compose workflow builds images and runs browser checks on Linux when GitHub Actions is available.

## Verification boundaries
- The native local smoke test used the FastAPI static mount and PostgreSQL 17. The Compose profile uses Nginx, Redis 7 and PostgreSQL 16. Consult the GitHub workflow result for container execution evidence.
- The earlier public Sites URL is the browser-local prototype. No full-stack AWS host or DNS record was supplied. Public full-stack smoke testing is pending.
- No performance certification on a 2 GB EC2 instance. Large uploads can be slower. Computed analytics scan bounded workspace history, and the risk view can be lengthy.

## Deliberately omitted
- Optional Gemini narrative, interactive arbitrary column mapping and pre-upload preview. Source aliases and downloadable templates are implemented.
- Enterprise authentication, migrations from Alemeno databases and real financial data support. Use fresh isolated volumes and synthetic data.
