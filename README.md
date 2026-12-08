# LedgerLens

LedgerLens is a transaction reconciliation and decision-support application for the **Industries** vertical. Finance managers, operations analysts and small business owners can combine bank, sales and expense exports in a temporary workspace, inspect bad rows and investigate unusual spending. All six screens use same-origin API responses.

## Evaluate the product in two minutes

A second spreadsheet entry for an invoice can look like a second cash receipt. LedgerLens keeps bank cash movements separate from sales and expense records, then identifies evidence a finance manager can review.

| What to verify | Where to look | Expected result from Explore Demo |
| --- | --- | --- |
| Real data processing | Pipeline Monitor and Data Quality Centre | Three synthetic CSVs enter the normal worker. The bank job loads 12 of 14 rows. One is an exact duplicate and line 15 has an invalid amount. |
| Financial correctness | Executive Dashboard, INR | Revenue 1,800.00 less expenses 2,765.00 gives net −965.00. The matching sales invoice adds no second receipt. USD net is 120.00. |
| Cross-source decisions | Cross-source reconciliation | NOV-SALE matches a bank credit. MISSING has no matching credit. INV-600 has two candidate bank debits. Both remain unconfirmed. |
| Explainable risk | Risk and Intelligence Centre | The distinct NOV-1 and NOV-2 payments are INR 600 each, one day apart. Inspect their references before checking invoices and bank records. |
| Context-aware assistance | Ask LedgerLens or Explain with AI | Ask about supplier concentration or a flagged payment. Local rules work without a key. With consent and a configured Gemini model, the backend sends the question, filtered financial totals and bounded finding evidence. |

Reconciliation compares successful records in the same workspace, account, currency and direction. Equal amounts, dates within three days, and either a case-insensitive reference or merchant match create a candidate. A match requires uniqueness on **both** sides. Results are read-only. Counts cover the filtered period; the table shows up to 100 examples with up to three candidate references each. Different account identifiers, split payments and partial settlement need manual review. For each currency with successful bank data, financial totals use the bank feed. Without that feed, they use the operational records. The explorer retains all sources.

## Run locally

With Docker Engine, the Compose plugin and OpenSSL installed, run `sh deploy/deploy.sh` from a checkout. Open http://127.0.0.1:8080 and choose **Explore Demo**. The script initializes a random database password on first use. Windows users can use a Linux shell with Docker integration.

```mermaid
flowchart LR
 Browser --> Nginx
 Nginx --> React[React assets]
 Nginx --> API[FastAPI]
 API --> DB[(PostgreSQL)]
 API --> Redis
 Redis --> Worker[Celery worker]
 Worker --> ETL[Pandas and decimal normalization]
 ETL --> DB
```

## Workflow and rules

Choose bank, sales or expenses in Data Ingestion Studio and download its template. Use UTF-8 CSV. Supply a positive or zero magnitude and use direction to express cash movement. Sales default to credit and expenses to debit. Bank files require direction. Supported currencies are INR, USD, EUR and GBP. Dates accept YYYY-MM-DD, DD-MM-YYYY or YYYY/MM/DD. Success, paid, completed and settled contribute to totals. Failed and pending transactions remain searchable. Each reference is unique within workspace, source and account. Repeated file bytes within a source return the original job. A conflicting reference becomes a rejection.

Queued jobs move through extraction, validation, transformation, enrichment, loading and analysis. Job history retains stage timestamps. Normalized decimal amounts, transaction rows, rejections, findings and the completion marker commit together. The worker discards the raw upload after success or failure. Download a rejection report to inspect line numbers and original fields. Quality is accepted rows divided by input rows; accepted includes exact duplicate rows. File-level failures have no row metrics.

The dashboard shows monthly movements, category spend, top suppliers and prioritized findings. Date and currency filters scope financial totals. Risk rules report observed values, comparison baselines, evidence and a suggested human review. Transaction Explorer supports reference/merchant searches, 25-row pages, evidence filters and neutralized CSV exports. Rule details and trade-offs are in [DECISIONS.md](DECISIONS.md).

## Demo and test

The synthetic bank demo generates 14 rows at runtime. Expect 12 loaded, one duplicate, one rejected. INR revenue is 1,800.00, expenses are 2,765.00 and net cash flow is −965.00. USD net is 120.00. See [DEMO.md](DEMO.md).

Install backend dependencies with `python -m pip install -r requirements.txt`. Run `python -m pytest -q` for the portable test suite. Set TEST_DATABASE_URL to a dedicated test database to exercise PostgreSQL. Build with `cd frontend && npm ci && npm run build`. With the stack running, install Playwright using `python -m pip install playwright && python -m playwright install chromium`, then run `python tests/browser_smoke.py`. LEDGER_URL defaults to http://127.0.0.1:8080. Actual verification is recorded in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

## Configuration and hosting

See [.env.example](.env.example) and [deployment instructions](deploy/README.md). The persistent store is PostgreSQL. The Redis queue and result data stay inside the Compose network. Public demo workspaces expire after 24 hours. Only use synthetic financial data. Core processing requires no model credentials. For optional Gemini summaries, set GEMINI_API_KEY and GEMINI_MODEL on the operator host. The dashboard asks the viewer before sending four aggregate values. The copilot also accepts LLM_MODEL in its server environment (for example gemini-2.5-flash-lite), with GEMINI_MODEL as fallback. The existing Compose configuration passes GEMINI_MODEL. Questions and references are shared only after consent. Requests are bounded to one per workspace per minute, and unavailability returns the deterministic summary.

Full-stack public URL: pending host deployment. The [earlier browser prototype](https://ledgerlens-khotsaprem.smoothcrumb5.chatgpt.site) processes files in the tab. The production Compose entry point is the React application in frontend/.

## Engineering foundation

Adapted Alemeno's SQLAlchemy session lifecycle, JSON-only Celery configuration, date normalization conventions and account-median anomaly approach. The original API exposed global job results, and its cleaning stage dropped duplicates before reporting. LedgerLens adds workspace authorization, source-aware database keys, durable job inputs, row receipts, currency-separated accounting, period-aware rules, risk evidence, six UI screens and a restricted deployment network. The original repository is unchanged. The earlier LedgerLens local runner and static demo remain available for compatibility.
