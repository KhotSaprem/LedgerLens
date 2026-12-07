# LedgerLens maintenance
Work in LedgerLens only. Preserve the single main branch and keep the complete repository under 10 MB. Never commit secrets, uploads, databases, dist, node_modules or virtual environments.
Use React/TypeScript for the UI, FastAPI for /api, Celery/Redis for asynchronous work and PostgreSQL for production persistence. Only the reverse proxy should be public.
Keep every query workspace-scoped, use exact money arithmetic, isolate currencies, and derive recommendations from evidence. Preserve replay safety and atomic loads.
Run python -m pytest -q, npm ci and npm run build in frontend, and python tests/browser_smoke.py against a running stack. Update verification status from actual results.
