import csv
import hashlib
import io
import json
import re
import sqlite3
from datetime import datetime
from decimal import Decimal

LIMIT = 5 * 1024 * 1024
REQUIRED = "txn_id account_id date merchant amount currency direction status".split()


def connect(path):
    db = sqlite3.connect(path, timeout=15)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ledger (
            workspace TEXT, account TEXT, ref TEXT, day TEXT, merchant TEXT,
            cents INTEGER, currency TEXT, direction TEXT, status TEXT,
            PRIMARY KEY(workspace, account, ref)
        );
        CREATE TABLE IF NOT EXISTS imports (
            workspace TEXT, digest TEXT, report TEXT, PRIMARY KEY(workspace, digest)
        );
    """)
    return db


def parse_date(value):
    for fmt in ("%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("Invalid transaction date")


def normalize(row):
    if None in row or any(not (row[k] or "").strip() for k in REQUIRED):
        raise ValueError("Missing field or extra column")
    ref, account, day, merchant, amount, currency, direction, status = (
        row[k].strip() for k in REQUIRED
    )
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", amount):
        raise ValueError("Expected a nonnegative amount with up to two decimals")
    currency, direction, status = currency.upper(), direction.lower(), status.lower()
    if currency not in {"INR", "USD", "EUR", "GBP"}:
        raise ValueError("Unsupported currency")
    if direction not in {"credit", "debit"} or status not in {"success", "pending", "failed"}:
        raise ValueError("Invalid direction or status")
    return account, ref, parse_date(day), merchant, int(Decimal(amount)*100), currency, direction, status


def ingest(db, workspace, data):
    if len(data) > LIMIT:
        raise ValueError("File exceeds 5 MiB")
    digest = hashlib.sha256(data).hexdigest()
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    headers = reader.fieldnames or []
    if len(set(headers)) != len(headers) or set(REQUIRED) - set(headers):
        raise ValueError("Expected unique headers including " + ", ".join(REQUIRED))
    report = dict(loaded=0, duplicates=0, rejected=[])
    with db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT report FROM imports WHERE workspace=? AND digest=?", (workspace, digest)).fetchone()
        if prior:
            return dict(json.loads(prior[0]), replay=True)
        for index, row in enumerate(reader, 1):
            if index > 50000:
                raise ValueError("File exceeds 50,000 records")
            try:
                values = normalize(row)
            except ValueError as exc:
                report["rejected"].append([reader.line_num, str(exc)])
                continue
            inserted = db.execute("INSERT OR IGNORE INTO ledger VALUES (?,?,?,?,?,?,?,?,?)", (workspace, *values))
            if inserted.rowcount:
                report["loaded"] += 1
            else:
                old = db.execute("SELECT day, merchant, cents, currency, direction, status FROM ledger WHERE workspace=? AND account=? AND ref=?", (workspace, *values[:2])).fetchone()
                if old == values[2:]:
                    report["duplicates"] += 1
                else:
                    report["rejected"].append([reader.line_num, "Existing reference has different values"])
        db.execute("INSERT INTO imports VALUES (?,?,?)", (workspace, digest, json.dumps(report)))
    return report


def totals(db, workspace):
    result = {}
    for currency, direction, cents in db.execute("SELECT currency,direction,cents FROM ledger WHERE workspace=? AND status='success'", (workspace,)):
        balance = result.setdefault(currency, [0, 0])
        balance[direction == "debit"] += cents
    return result
