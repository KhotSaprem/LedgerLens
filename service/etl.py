import csv
import io
import os
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
from pipeline import normalize, REQUIRED

MAX_BYTES = int(os.getenv("MAX_BYTES", "5242880"))
MAX_ROWS = int(os.getenv("MAX_ROWS", "50000"))
SOURCES = ("bank", "sales", "expenses")
TEMPLATES = {
    "bank": "txn_id,account_id,date,merchant,amount,currency,direction,status,category",
    "sales": "invoice_id,account_id,sale_date,customer,amount,currency,status,category",
    "expenses": "expense_id,account_id,expense_date,supplier,amount,currency,status,category",
}
ALIASES = {
    "invoice_id": "txn_id",
    "expense_id": "txn_id",
    "reference": "txn_id",
    "account": "account_id",
    "sale_date": "date",
    "expense_date": "date",
    "transaction_date": "date",
    "customer": "merchant",
    "supplier": "merchant",
    "counterparty": "merchant",
}


def extract(data, source):
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    headers = [h.strip().lower() for h in next(reader, [])]
    headers = [ALIASES.get(h, h) for h in headers]
    required = set(REQUIRED)
    if source != "bank":
        required.remove("direction")
    if len(set(headers)) != len(headers) or not required.issubset(headers):
        raise ValueError("Required unique headers: " + ", ".join(sorted(required)))
    rows = []
    while True:
        line = reader.line_num + 1
        cells = next(reader, None)
        if cells is None:
            break
        if len(rows) >= MAX_ROWS:
            raise ValueError(f"Maximum {MAX_ROWS} records per upload")
        rows.append((line, cells))
    return headers, rows


def transform(headers, rows, source):
    rejected, valid = [], []
    for line, cells in rows:
        try:
            if len(cells) != len(headers):
                raise ValueError("Wrong number of columns")
            row = dict(zip(headers, cells))
            row.setdefault("direction", "credit" if source == "sales" else "debit")
            if any(len(v) > 500 for v in cells):
                raise ValueError("Field exceeds 500 characters")
            row["status"] = {
                "completed": "success",
                "paid": "success",
                "settled": "success",
            }.get(row["status"].strip().lower(), row["status"])
            account, ref, day, merchant, cents, currency, direction, status = normalize(
                row
            )
            valid.append(
                dict(
                    line=line,
                    raw=cells,
                    account=account,
                    ref=ref,
                    day=date.fromisoformat(day),
                    merchant=merchant,
                    amount=Decimal(cents) / 100,
                    currency=currency,
                    direction=direction,
                    status=status,
                    category=row.get("category") or "Uncategorised",
                )
            )
        except ValueError as exc:
            rejected.append(dict(line=line, raw=cells, reason=str(exc)))
    if valid:
        frame = pd.DataFrame(valid)
        for field in ("merchant", "category"):
            frame[field] = frame[field].str.split().str.join(" ")
        frame["category"] = frame["category"].replace("", "Uncategorised")
        valid = frame.to_dict("records")
    return valid, rejected


def demo_data():
    stream = io.StringIO(newline="")
    out = csv.writer(stream)
    out.writerow(TEMPLATES["bank"].split(","))

    def row(
        ref,
        day,
        amount,
        merchant="Paper Supply",
        direction="debit",
        category="Materials",
        currency="INR",
    ):
        out.writerow(
            [
                ref,
                "operating",
                day,
                merchant,
                amount,
                currency,
                direction,
                "success",
                category,
            ]
        )

    for i in range(6):
        row(f"OCT-{i}", "2025-10-" + str(2 + i).zfill(2), 100 + i)
    row("OCT-SALE", "2025-10-20", 1500, "Client North", "credit", "Sales")
    row("NOV-1", "2025-11-03", 600)
    row("NOV-2", "2025-11-04", 600)
    row("NOV-2", "2025-11-04", 600)
    row("NOV-3", "2025-11-08", 950)
    row("NOV-SALE", "2025-11-10", 300, "Client North", "credit", "Sales")
    row("USD-SALE", "2025-11-10", 120, "Client West", "credit", "Sales", "USD")
    row("INVALID", "2025-11-11", "missing")
    return stream.getvalue().encode()
