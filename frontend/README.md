# LedgerLens frontend

The six-screen application is built from this directory. Vite starts at [index.html](index.html). The production reverse proxy serves the compiled assets and routes requests under /api to FastAPI.

| File | Role in the application |
| --- | --- |
| [src/main.tsx](src/main.tsx) | Navigation, workspace initialization, filters and API-backed views. The dashboard shows cash flow, findings and reconciliation. The other screens cover ingestion, job history, data quality, risk and transaction search. |
| [src/Extensions.tsx](src/Extensions.tsx) | Interactive CSV mapping and what-if controls. Mapping approval changes the submitted header while preserving data rows. The simulator requests calculated results from the backend. |
| [src/style.css](src/style.css) | Shared colors, typography, navigation, tables, pipeline stages and responsive breakpoints. Print styles hide controls and expose the report title, currency and selected period. |
| [public/fonts](public/fonts) | Locally served Latin WOFF2 assets for Space Grotesk headings, IBM Plex Sans controls and IBM Plex Mono financial values. Each family has a bundled license file. |
| [Dockerfile](Dockerfile) and [package-lock.json](package-lock.json) | Build the production bundle from locked dependencies and serve it with Nginx. |

## Run and verify

From the repository root, run `sh deploy/deploy.sh` and open http://127.0.0.1:8080. For a frontend-only compilation check, run `npm --prefix frontend ci` followed by `npm --prefix frontend run build`. The full interactive workflow requires a running API, worker, Redis and PostgreSQL.

On the dashboard, a 10% revenue increase with unchanged expenses moves synthetic INR net cash flow from −965.00 to −785.00. Print financial report uses the current currency and date filters. The [browser test](../tests/browser_smoke.py) checks the scenario, print output, imports, exports, evidence links and reset. See the [submission walkthrough](../README.md) for the full demo.
