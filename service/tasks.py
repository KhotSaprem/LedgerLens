import csv
import os
import time
from datetime import timedelta
from celery import Celery
from sqlalchemy import delete, select, text
from sqlalchemy.exc import OperationalError

from .db import Session, Job, Transaction, Finding, Workspace, Rejection, now, engine
from .etl import extract, transform
from .analytics import analyze

# Adapted from Alemeno's Celery JSON-only task configuration.
celery_app = Celery(
    "ledgerlens", broker=os.getenv("BROKER_URL", "redis://redis:6379/0")
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_default_queue=os.getenv("CELERY_QUEUE", "ledgerlens"),
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_transport_options={"visibility_timeout": 900},
    beat_schedule={"maintenance": {"task": "ledger.maintain", "schedule": 300.0}},
)


def mark(db, j, stage, commit=True):
    j.stage = stage
    j.stages = [*(j.stages or []), {"stage": stage, "at": now().isoformat()}]
    if commit:
        db.commit()


def signature(row):
    return tuple(
        row[k]
        for k in (
            "day",
            "merchant",
            "amount",
            "currency",
            "direction",
            "category",
            "status",
        )
    )


def run(job_id):
    # Session-level lock survives individual stage commits. Release before pooling.
    if engine.dialect.name != "postgresql":
        return _run(job_id)
    with engine.connect() as connection:
        args = {"key": int(job_id[:15], 16)}
        if not connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), args):
            return
        try:
            return _run(job_id)
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(:key)"), args)


def _run(job_id):
    started = time.monotonic()
    with Session() as db:
        j = db.get(Job, job_id)
        if not j or j.stage in ("completed", "failed"):
            return
        try:
            mark(db, j, "extracting")
            headers, rows = extract(j.payload, j.source)
            mark(db, j, "validating")
            if not rows:
                raise ValueError("CSV contains no data rows")
            mark(db, j, "transforming")
            valid, bad = transform(headers, rows, j.source)
            mark(db, j, "enriching")
            for row in valid:
                if row["category"] == "Uncategorised" and j.source == "sales":
                    row["category"] = "Sales"
            mark(db, j, "loading")
            # Serializes commits for this workspace, including reset and duplicate deliveries.
            if not db.scalar(
                select(Workspace).where(Workspace.id == j.workspace).with_for_update()
            ):
                return
            db.refresh(j)
            if j.stage == "completed" or j.payload is None:
                return
            persisted = db.query(Transaction).filter_by(workspace=j.workspace).count()
            existing = {}
            fields = (
                "account",
                "ref",
                "day",
                "merchant",
                "amount",
                "currency",
                "direction",
                "category",
                "status",
            )
            for old in db.query(*(getattr(Transaction, f) for f in fields)).filter_by(
                workspace=j.workspace, source=j.source
            ):
                existing[old.account, old.ref] = signature(old._mapping)
            inserts = []
            duplicates = 0
            for row in valid:
                key = row["account"], row["ref"]
                sig = signature(row)
                line, raw = row.pop("line"), row.pop("raw")
                if key in existing:
                    if sig == existing[key]:
                        duplicates += 1
                    else:
                        bad.append(
                            dict(
                                line=line,
                                raw=raw,
                                reason="Reference has conflicting values",
                            )
                        )
                else:
                    existing[key] = sig
                    inserts.append(
                        dict(row, job=j.id, source=j.source, workspace=j.workspace)
                    )
            if persisted + len(inserts) > 50000:
                raise ValueError(
                    "Workspace limit is 50,000 stored transactions. Reset to start again."
                )
            if inserts:
                db.bulk_insert_mappings(Transaction, inserts)
            if bad:
                db.bulk_insert_mappings(Rejection, [dict(r, job=j.id) for r in bad])
            mark(db, j, "analysing", False)
            for currency in {r["currency"] for r in inserts}:
                db.query(Finding).filter_by(
                    workspace=j.workspace, currency=currency
                ).delete()
                found = analyze(db, j.workspace, currency)["findings"]
                if found:
                    db.bulk_insert_mappings(
                        Finding,
                        [
                            dict(workspace=j.workspace, currency=currency, evidence=f)
                            for f in found
                        ],
                    )
            j.metrics = dict(
                input=len(rows),
                accepted=len(inserts) + duplicates,
                loaded=len(inserts),
                rejected=len(bad),
                duplicates=duplicates,
                seconds=round(time.monotonic() - started, 3),
            )
            j.payload = None
            mark(db, j, "completed")
        except (ValueError, UnicodeError, csv.Error) as exc:
            db.rollback()
            j.error = (
                str(exc)
                if not isinstance(exc, UnicodeError)
                else "Use a UTF-8 encoded CSV"
            )
            j.payload = None
            mark(db, j, "failed")


@celery_app.task(bind=True, name="ledger.process", max_retries=3)
def process(self, job_id):
    try:
        run(job_id)
    except Exception as exc:
        if isinstance(exc, OperationalError) and self.request.retries < 3:
            raise self.retry(exc=exc, countdown=5 * (1 + self.request.retries))
        with Session.begin() as db:
            j = db.get(Job, job_id)
            if j and j.stage != "completed":
                j.error = (
                    "Processing failed. Reset the workspace or retry with a fresh file."
                )
                j.payload = None
                mark(db, j, "failed", False)
        raise


@celery_app.task(name="ledger.maintain")
def maintain():
    with Session.begin() as db:
        db.execute(
            delete(Workspace).where(Workspace.created < now() - timedelta(hours=24))
        )
        pending = list(
            db.scalars(
                select(Job.id).where(
                    Job.stage == "queued", Job.created < now() - timedelta(minutes=2)
                )
            )
        )
    for job in pending:
        process.delay(job)
