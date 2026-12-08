# LedgerLens — Financial Intelligence for Small Businesses

**Chosen vertical — Industries** · Hack2skill Build Smarter Ecosystems

LedgerLens helps a finance manager reconcile bank payments with sales and expense records. It shows which receipts are missing, which supplier payments need investigation, and how a change in revenue or expenses would affect cash flow.

**Try the live application:** [Open LedgerLens](https://ledgerlensprime.duckdns.org) and select **Explore Demo**. No account, upload or Gemini key is required. The demo runs three synthetic files through the same asynchronous pipeline used for uploads.

**One decision to reproduce:** Open **Executive Dashboard → Cross-source reconciliation** with INR selected. The sales reference NOV-SALE has one matching bank credit. Expense INV-600 has two plausible INR 600 bank debits one day apart. LedgerLens leaves the expense ambiguous. The finance manager can inspect NOV-1 and NOV-2, compare their invoice and bank references, and decide whether to contact the supplier. Counting the sales invoice as additional cash would overstate receipts.

## Problem identified

A sale, its invoice and its incoming bank payment can appear in different spreadsheets. Adding their amounts together overstates cash received. A repeated export row can also look like a second payment. A finance manager needs to distinguish these cases before chasing a customer, paying a supplier or making a cash commitment.

## Target audience and representative persona

An illustrative user is a finance manager at a small industrial distributor. At month-end she has a bank export, a sales ledger and a supplier expense file. She wants to know which invoices have corresponding cash movements, which payments need manual review and whether projected receipts will cover expenses. Operations analysts and owner-managers can run the same workflow.

## Proposed solution

LedgerLens imports all three sources into an isolated workspace. It preserves rejected rows, reconciles operational records with bank transactions and attaches evidence to spending findings. The manager can follow a finding to a transaction, test a change in revenue or expenses and print the filtered dashboard for a review meeting.

## Approach and logic

1. **Ingest and validate.** Source templates and deterministic aliases map CSV columns to canonical fields. The importer previews assignments. Optional Gemini assistance receives header names after consent. The user confirms by selecting **Import file**. Dates, amounts, currencies and identifiers still pass through backend validation.
2. **Prevent duplicate ingestion.** A repeated submitted file within the same workspace and source returns its previous job. A repeated source/account/reference with identical normalized values counts as a duplicate. Conflicting values produce a rejection with a reason and original row number.
3. **Reconcile.** Successful records must agree on account, direction, currency and amount. A matching merchant or reference and dates within three days form a candidate. Only a unique counterpart in both directions earns a match. Ambiguous candidates remain available for review.
4. **Calculate and investigate.** Totals stay currency-specific. When a currency has successful bank records, its bank feed supplies financial totals. Otherwise the app uses operational data. Rules flag large payments against prior account history, possible repeat payments, category spending spikes, supplier concentration and negative cash flow.
5. **Simulate.** The simulator scales filtered revenue and expenses separately by the entered percentages, rounds each to two decimals and subtracts projected expenses from projected revenue. Scenario calculations are read-only. Gemini can suggest an action from the resulting aggregates with consent.

## Technology stack

React, TypeScript, Vite, Tailwind and Recharts power the interface. FastAPI submits jobs to Celery through Redis. Pandas handles bounded normalization, SQLAlchemy accesses PostgreSQL, and Nginx serves the same-origin application. Docker Compose runs the stack. Core features work without model credentials.

```mermaid
flowchart LR
    User[Browser] --> Web[Nginx]
    Web --> UI[React assets]
    Web --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Queue[Redis]
    Queue --> Worker[Celery ETL worker]
    Worker --> DB
    API -->|Optional, with consent| Gemini
```

## How it works — two-minute evaluation walkthrough

| Action | Expected evidence in the synthetic workspace |
| --- | --- |
| Select **Explore Demo**, then **Pipeline Monitor**. | The worker processes three files. The bank file has 14 input rows, 12 loaded, one duplicate and one rejection. |
| Open **Data Quality Centre**. | The rejection download identifies line 15 and the invalid amount. Across all three files the accepted ratio is 16/17. |
| Select INR on **Executive Dashboard**. | Revenue 1,800.00 less expenses 2,765.00 yields −965.00. USD net is 120.00. |
| Inspect **Cross-source reconciliation** and the risk cards. | NOV-SALE matches a bank receipt. MISSING has no corresponding credit. INV-600 has two candidates. NOV-1 and NOV-2 are distinct INR 600 payments one day apart. |
| Open **What-if simulator**. Enter +10% revenue and 0% expense change. | Projected INR revenue is 1,980.00, projected net is −785.00 and the improvement is 180.00. The stored ledger stays unchanged. |
| Select **Print financial report**. | Browser print preview shows the selected period, currency, KPIs and dashboard evidence. Choose a printer or Save as PDF. |

**Try your own synthetic input.** In Data Ingestion Studio choose Sales, download the template or use this example. Review the column assignments and select **Import file**. In an empty workspace it loads one successful INR credit of 120.50. Importing the same file again returns its original receipt.

```csv
invoice_id,account_id,sale_date,customer,amount,currency,status,category
S001,operating,2025-11-01,North Studio,120.50,INR,paid,Sales
```

## Feature-to-evidence matrix

| Evaluation priority | What the evaluator can verify |
| --- | --- |
| Industries relevance and business value | Compare the sales and bank records for NOV-SALE, then inspect the missing receipt and ambiguous supplier payment. |
| Functional application | Upload a file, watch its real job progress, reload and find the persisted transactions. [Browser test](tests/browser_smoke.py) |
| Context-aware intelligence | Change the currency or period. Inspect observed values and baselines, or request a consent-based explanation. [Analytics](service/analytics.py) |
| Logical decisions | Review one-to-one matching and the deterministic scenario arithmetic. [Reconciliation](service/reconciliation.py) · [Extensions](service/extensions.py) |
| Practical usability and error handling | Correct header assignments, inspect row-level rejection reasons, export filtered records and print the report. [Integration tests](tests/test_service.py) |

## Deployment instructions — running locally

From a Linux shell with Git, Docker Engine, Compose v2 and OpenSSL installed:

```sh
git clone https://github.com/KhotSaprem/LedgerLens.git
cd LedgerLens
sh deploy/deploy.sh
sh deploy/health.sh
```

Open [the local dashboard](http://127.0.0.1:8080). On first run the script creates a private .env with a random database password. For optional Gemini features, configure GEMINI_API_KEY and GEMINI_MODEL in the operator environment passed to the API. See the [environment example](.env.example) and [EC2, TLS and shutdown instructions](deploy/README.md).

## Testing evidence

On 8 December 2026 the browser smoke test passed against the public HTTPS deployment in a fresh synthetic workspace. It completed the bank job, verified INR and USD totals, calculated a scenario, generated a PDF, inspected transaction evidence, downloaded both exports, uploaded a sales CSV, reloaded the dashboard and reset that workspace. This run did not call Gemini. [Reproducible browser checks](tests/browser_smoke.py)

Fourteen pytest cases passed on the extension checkout. The TypeScript/Vite production build passed. The Edge smoke test ran against FastAPI, a Celery worker, Redis and PostgreSQL. It exercised the six screens, file import, filtered exports, scenario arithmetic, print layout and PDF generation. Provider-assisted mapping was tested with a controlled response. Live Gemini output was not verified.

Run the tests using `python -m pip install -r requirements.txt` and `python -m pytest -q`. Build with `cd frontend && npm ci && npm run build`. With the stack running, install Playwright and Chromium and run `python tests/browser_smoke.py` from the repository root. [Full-stack CI](https://github.com/KhotSaprem/LedgerLens/actions/workflows/verify.yml)

## Security and responsible AI

Use synthetic data on the public deployment. Workspace cookies scope API reads, imports, exports and resets. CSV exports neutralize formula prefixes. Upload and workspace limits bound resource use, and demo workspaces expire after 24 hours. Mapping assistance sends only headers. The copilot may send the question, filtered totals and selected findings, including supplier names and transaction references. Scenario assistance sends aggregate assumptions and results. The user controls consent, and local functionality remains available during provider outages. Findings suggest checks before a human makes a financial decision.

## Assumptions and limitations

- UTF-8 CSV, up to 5 MiB and 50,000 input records by default. Supported currencies are INR, USD, EUR and GBP. Use unsigned amounts with direction to represent cash movement.
- Account identifiers must be consistent across sources. Split settlements, spelling differences and incomplete bank coverage can require manual review. Reconciliation displays at most 100 example rows.
- A scenario is a sensitivity calculation based on uploaded history. It does not predict future collections. The printable report uses the current dashboard filters.
- The original Alemeno pipeline contributed SQLAlchemy session and Celery patterns, normalization conventions and the account-median approach. LedgerLens adds workspace isolation, source-aware reconciliation, evidence-backed analytics and the evaluator-facing application. [Engineering decisions](DECISIONS.md) · [Implementation status](IMPLEMENTATION_STATUS.md)


## Source guide

| Follow the workflow | Implementation |
| --- | --- |
| Serve the application and authorize workspace requests | [FastAPI routes](service/api.py), [database models](service/db.py), [Compose services](compose.yaml) |
| Validate, normalize and load CSV records | [ETL and synthetic inputs](service/etl.py), [Celery jobs](service/tasks.py) |
| Explain a discrepancy | [Candidate matching](service/reconciliation.py), [financial totals and risk rules](service/analytics.py) |
| Review a mapping or model a financial change | [Mapping and decimal calculations](service/extensions.py), [optional provider and fallback](service/narrative.py) |
| Inspect the six screens, print layout and added font assets | [Frontend README](frontend/README.md) |
| Reproduce a failure or verify a release | [Backend tests](tests/test_service.py), [browser journey](tests/browser_smoke.py), [Linux Compose workflow](.github/workflows/verify.yml) |
