from collections import defaultdict, Counter
from datetime import timedelta
from .db import Transaction as T


def reconcile(db, workspace, currency, start=None, end=None):
    query = db.query(T).filter_by(workspace=workspace, currency=currency, status="success")
    if start: query = query.filter(T.day >= start)
    if end: query = query.filter(T.day <= end)
    records = query.order_by(T.day, T.ref, T.id).all()
    index = defaultdict(list)
    def keys(t, day):
        prefix = (t.account, t.direction, t.amount, day)
        return [prefix + ("ref", t.ref.casefold()), prefix + ("merchant", t.merchant.casefold())]
    for t in records:
        for key in keys(t, t.day):
            index[t.source == "bank", key].append(t)
    def candidates(t):
        hits = {}
        for offset in range(-3,4):
            for key in keys(t, t.day + timedelta(days=offset)):
                for other in index.get((t.source != "bank",key),()):
                    hits[other.id] = other
                    if len(hits)>=3: return list(hits.values())
        return list(hits.values())
    counts = Counter()
    examples = []
    for t in records:
        bank = t.source=="bank"
        if bank and t.direction!="debit": continue
        hits = candidates(t)
        if bank:
            if hits: continue
            status="Unmatched outgoing payment"
        elif len(hits)==1 and len(candidates(hits[0]))==1:
            status="Matched"
        elif hits: status="Ambiguous"
        else: status="Potential missing receipt" if t.direction=="credit" else "Unmatched expense"
        counts[status]+=1
        if len(examples)<100:
            examples.append(dict(status=status,reference=t.ref,source=t.source,amount=str(t.amount),candidates=", ".join(h.ref for h in hits)))
    return {"counts":dict(counts),"examples":examples}
