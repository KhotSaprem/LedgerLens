# Implementation status

## Implemented and verified
- Full-stack backend suite and legacy compatibility test: 12 pytest cases passed against an isolated PostgreSQL 17 database with synchronous task dispatch in the API tests.
- React, TypeScript, Tailwind, Recharts and Vite production build passed.
- Separate Edge smoke test passed through all six screens using a real asynchronous Celery worker, Redis and PostgreSQL. It verified the synthetic demo, sales CSV upload, financial totals, currency switch, findings drill-down, transaction export, rejection download, persistence after reload and workspace reset.
- Source-aware templates and aliases, repeated file and job idempotency, conflicting references, invalid values, status mapping, mixed currencies, isolated sessions, evidence, and formula-safe exports are covered by tests.
- Docker and Nginx configuration, TLS example, health checks and deployment scripts included. The production Compose workflow builds images and runs browser checks on Linux when GitHub Actions is available.

- Optional Gemini disabled and unavailable paths tested. A live provider call was not made.

## Verification boundaries
- The native local smoke test used the FastAPI static mount and PostgreSQL 17. The Compose profile uses Nginx, Redis 7 and PostgreSQL 16. The production Compose setup, worker health check and Chromium workflow all passed on Ubuntu. [Container run](https://github.com/KhotSaprem/LedgerLens/actions/runs/47847216238).
- The earlier public Sites URL is the browser-local prototype. No full-stack AWS host or DNS record was supplied. Public full-stack smoke testing is pending.
- No performance certification on a 2 GB EC2 instance. Large uploads can be slower. Computed analytics scan bounded workspace history, and the risk view can be lengthy.

## Deliberately omitted
- Interactive arbitrary column mapping. Source aliases, a bounded local file preview and downloadable templates are implemented.
- Enterprise authentication, migrations from Alemeno databases and real financial data support. Use fresh isolated volumes and synthetic data.

## Incremental extension

13 pytest cases passed on an isolated SQLite database and the production frontend build succeeded. Added the consent-based copilot, per-finding explanations and deterministic cross-source reconciliation. The synthetic demo now imports one bank, one sales and one expenses file. Gemini live generation remains unverified. Optional AI header mapping is deferred.

## Submission extensions
- Intelligent CSV mapping, deterministic what-if projections with optional Gemini recommendations, and a printable dashboard report are implemented.
- 14 backend tests passed; TypeScript/Vite production build and local six-screen Edge smoke test passed, including scenario arithmetic and PDF generation.
- Public homepage HTTP 200 and API health OK on 8 December 2026. Live host update is operator-managed. External Gemini generation has not been verified with a live key.
