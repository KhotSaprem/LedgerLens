from collections import defaultdict, deque
from datetime import timedelta
from decimal import Decimal
from statistics import median
import os

from sqlalchemy import func
from .db import Transaction as T


def analyze(db, ws, currency, start=None, end=None):
    q = db.query(T).filter_by(workspace=ws, currency=currency, status="success")
    bank_present = q.filter(T.source=="bank").first() is not None
    if bank_present: q=q.filter(T.source=="bank")
    if end:
        q = q.filter(T.day <= end)
    selected = q.filter(T.day >= start) if start else q
    sums = dict(
        selected.with_entities(T.direction, func.sum(T.amount))
        .group_by(T.direction)
        .all()
    )
    income, expense = (sums.get(k, Decimal(0)) for k in ("credit", "debit"))
    debits = selected.filter(T.direction == "debit")

    def breakdown(field):
        return [
            {"name": k, "value": str(v)}
            for k, v in debits.with_entities(field, func.sum(T.amount))
            .group_by(field)
            .order_by(func.sum(T.amount).desc(), field)
        ]

    merchants, categories = breakdown(T.merchant), breakdown(T.category)
    trends = defaultdict(lambda: {"credit": Decimal(0), "debit": Decimal(0)})
    findings = []

    def flag(rule, severity, reason, observed, baseline, action, refs=()):
        findings.append(
            dict(
                rule=rule,
                severity=severity,
                reason=reason,
                observed=str(observed),
                baseline=str(baseline),
                action=action,
                refs=list(refs),
                currency=currency,
            )
        )

    if income < expense:
        flag(
            "NEGATIVE_CASH_FLOW",
            "high",
            "Successful expenses exceed income in the selected period.",
            income - expense,
            0,
            "Review upcoming collections and payment dates.",
        )
    if merchants and expense:
        share = Decimal(merchants[0]["value"]) * 100 / expense
        limit = Decimal(os.getenv("CONCENTRATION_PERCENT", "60"))
        if share > limit:
            flag(
                "SUPPLIER_CONCENTRATION",
                "medium",
                merchants[0]["name"] + " accounts for this share of expenses (%).",
                round(share, 2),
                limit,
                "Review supplier dependency and alternative quotes.",
            )
    history = defaultdict(lambda: deque(maxlen=30))
    last = {}
    months = defaultdict(lambda: defaultdict(Decimal))
    for t in q.order_by(T.day, T.ref, T.id).yield_per(1000):
        included = not start or t.day >= start
        month = t.day.strftime("%Y-%m")
        if included:
            trends[month][t.direction] += t.amount
        if t.direction == "debit":
            months[month][t.category] += t.amount
        group = history[(t.account, t.direction)]
        if included and len(group) >= 5:
            typical = median(group)
            if typical and t.amount > 3 * typical:
                flag(
                    "LARGE_TRANSACTION",
                    "high",
                    "Amount exceeds three times the median of prior account transactions.",
                    t.amount,
                    3 * typical,
                    "Check the invoice against this payment.",
                    [t.id],
                )
        group.append(t.amount)
        if t.direction == "debit":
            key = (t.account, t.merchant.casefold(), t.amount)
            prior = last.get(key)
            if included and prior and (t.day - prior.day).days <= 2:
                flag(
                    "POSSIBLE_REPEAT_PAYMENT",
                    "medium",
                    "Two payments share account, merchant and amount within two days.",
                    (t.day - prior.day).days,
                    "2 days",
                    "Compare invoice and payment references.",
                    [prior.id, t.id],
                )
            last[key] = t
    from datetime import date

    for m in sorted(trends):
        first = date.fromisoformat(m + "-01")
        previous = (first - timedelta(days=1)).strftime("%Y-%m")
        next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
        if (
            (start and first < start)
            or (end and next_month - timedelta(days=1) > end)
            or next_month > date.today()
        ):
            continue
        for cat, amount in months[m].items():
            base = months.get(previous, {}).get(cat)
            if base and amount > 2 * base:
                flag(
                    "CATEGORY_SPIKE",
                    "medium",
                    f"{cat} spend in {m} more than doubled from {previous}.",
                    amount,
                    base,
                    "Inspect invoices and budget changes for this category.",
                )
    monthly = []
    for m, amounts in sorted(trends.items()):
        prev = (date.fromisoformat(m + "-01") - timedelta(days=1)).strftime("%Y-%m")
        prior = trends.get(prev)
        monthly.append(
            dict(
                month=m,
                credit=str(amounts["credit"]),
                debit=str(amounts["debit"]),
                expense_change=(
                    str(amounts["debit"] - prior["debit"]) if prior else None
                ),
            )
        )
    findings.sort(key=lambda f: f["severity"] != "high")
    volume = db.query(T).filter_by(workspace=ws, currency=currency)
    if start:
        volume = volume.filter(T.day >= start)
    if end:
        volume = volume.filter(T.day <= end)
    return dict(
        income=str(income),
        expenses=str(expense),
        net=str(income - expense),
        volume=volume.count(),
        trends=monthly,
        merchants=merchants,
        categories=categories,
        findings=findings,
    )
