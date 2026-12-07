# LedgerLens

Run locally with Python 3.10+ using `python app.py`. Open http://127.0.0.1:8000 and choose **Try sample** or upload a UTF-8 CSV matching sample.csv. Run checks with `python -m unittest -v`.

This first slice stores each browser workspace in SQLite. A random HTTP-only cookie identifies the workspace. The optional LEDGER_DB environment variable sets the database path.

Use positive amounts (up to two decimal places) and credit/debit directions. Supported currencies are INR, USD, GBP and EUR. Only success contributes to cash flow. Pending and failed records are retained. Dates accept YYYY-MM-DD, YYYY/MM/DD and DD-MM-YYYY. Within each workspace, account and transaction reference identify a payment. Conflicting values are rejected. An exact file replay returns its original receipt. Uploads allow 5 MiB and 50,000 records.

The synthetic sample loads four transactions, skips one duplicate and rejects one malformed amount. Net cash flow is INR 10,649.50 and USD 400.00.
