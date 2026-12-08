import csv
import hashlib
import io
import os
import secrets
from datetime import date, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from fastapi import FastAPI, Request, Response, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select, text

from .analytics import analyze
from .reconciliation import reconcile
from . import narrative
from .db import Base, engine, Session, Workspace, Transaction as T, Job, Rejection, now
from .etl import SOURCES, TEMPLATES, MAX_BYTES, demo_data
from .tasks import process

app = FastAPI(docs_url=None, redoc_url=None)
Source = Literal["bank", "sales", "expenses"]
COOKIE = "ledger_session"


@app.middleware("http")
async def guard(request, call_next):
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return Response("Cross-origin request refused", status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def scope(db, request):
    token = request.cookies.get(COOKIE, "")
    ws = hashlib.sha256(token.encode()).hexdigest()
    record = db.get(Workspace, ws)
    if not record or record.created < now() - timedelta(hours=24):
        raise HTTPException(401, "Workspace expired. Reload to start a new session.")
    return ws


@app.get("/api/session")
def session(request: Request, response: Response):
    with Session.begin() as db:
        try:
            scope(db, request)
        except HTTPException:
            token = secrets.token_urlsafe(32)
            db.add(Workspace(id=hashlib.sha256(token.encode()).hexdigest()))
            response.set_cookie(
                COOKIE,
                token,
                httponly=True,
                samesite="strict",
                secure=os.getenv("COOKIE_SECURE", "1") == "1",
                max_age=86400,
            )
    return {"retention_hours": 24, "narrative_enabled": narrative.enabled()}


@app.post("/api/narrative")
def describe(
    request: Request,
    currency: Literal["INR", "USD", "GBP", "EUR"] = "INR",
    start: date = None,
    end: date = None,
):
    if start and end and start > end:
        raise HTTPException(422, "Invalid date range")
    with Session() as db:
        return narrative.summarize(db, scope(db, request), currency, start, end)


@app.get("/api/health")
def health():
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/api/templates/{source}")
def template(source: Source):
    sample = {
        "bank": "B001,operating,2025-11-01,North Studio,120.50,INR,credit,success,Sales",
        "sales": "S001,operating,2025-11-01,North Studio,120.50,INR,paid,Sales",
        "expenses": "E001,operating,2025-11-01,Paper Supply,45.25,INR,paid,Materials",
    }
    return download(
        [[*TEMPLATES[source].split(",")], sample[source].split(",")], source + ".csv"
    )


def job_view(j):
    return dict(
        id=j.id,
        source=j.source,
        stage=j.stage,
        stages=j.stages,
        metrics=j.metrics,
        error=j.error,
        created=j.created,
    )


def submit(request, source, data):
    digest = hashlib.sha256(data).hexdigest()
    with Session.begin() as db:
        ws = scope(db, request)
        db.scalar(select(Workspace).where(Workspace.id == ws).with_for_update())
        prior = (
            db.query(Job).filter_by(workspace=ws, source=source, digest=digest).first()
        )
        if prior:
            return dict(job_view(prior), replay=True)
        jobs = db.query(Job).filter_by(workspace=ws)
        if (
            jobs.count() >= 12
            or jobs.filter(Job.created >= now() - timedelta(minutes=1)).count() >= 4
        ):
            raise HTTPException(
                429, "Workspace import limit reached (4/minute, 12/session)."
            )
        j = Job(
            workspace=ws,
            source=source,
            payload=data,
            digest=digest,
            stages=[dict(stage="queued", at=now().isoformat())],
        )
        db.add(j)
        db.flush()
        result = job_view(j)
    try:
        process.apply_async(args=[j.id], retry=False)
    except Exception:
        pass  # The periodic dispatcher retries durable queued rows.
    return result


@app.post("/api/import/{source}", status_code=202)
async def upload(source: Source, request: Request):
    with Session() as db:
        scope(db, request)
    if request.headers.get("content-type", "").split(";")[0] != "text/csv":
        raise HTTPException(415, "Choose a UTF-8 CSV")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "CSV exceeds upload limit")
        data.extend(chunk)
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(submit, request, source, bytes(data))


@app.post("/api/demo", status_code=202)
def demo(request: Request):
    bank=submit(request, "bank", demo_data())
    submit(request,"sales",(TEMPLATES["sales"]+"\nNOV-SALE,operating,2025-11-10,Client North,300,INR,paid,Sales\nMISSING,operating,2025-11-12,Client South,210,INR,paid,Sales\n").encode())
    submit(request,"expenses",(TEMPLATES["expenses"]+"\nINV-600,operating,2025-11-04,Paper Supply,600,INR,paid,Materials\n").encode())
    return bank


@app.post("/api/reset")
def reset(request: Request, response: Response):
    with Session.begin() as db:
        ws = scope(db, request)
        record = db.scalar(
            select(Workspace).where(Workspace.id == ws).with_for_update()
        )
        if record:
            db.delete(record)
    response.delete_cookie(COOKIE)
    return {"reset": True}


@app.get("/api/jobs")
def jobs(request: Request):
    with Session() as db:
        return [
            job_view(j)
            for j in db.query(Job)
            .filter_by(workspace=scope(db, request))
            .order_by(Job.created.desc())
        ]


@app.get("/api/currencies")
def currencies(request: Request):
    with Session() as db:
        return [
            r[0]
            for r in db.query(T.currency)
            .filter_by(workspace=scope(db, request))
            .distinct()
            .order_by(T.currency)
        ]


@app.get("/api/analytics")
def analytics(
    request: Request,
    currency: str = Query("INR", max_length=3),
    start: date = None,
    end: date = None,
):
    if start and end and start > end:
        raise HTTPException(422, "Start date must precede end date")
    with Session() as db:
        return analyze(db, scope(db, request), currency, start, end)


from pydantic import BaseModel, Field

class CopilotRequest(BaseModel):
    question: str = Field(min_length=1,max_length=400)
    consent: bool = False
    finding: int | None = Field(default=None,ge=0)

@app.post("/api/copilot")
def copilot(request: Request, body: CopilotRequest, currency: Literal["INR","USD","GBP","EUR"]="INR", start:date=None,end:date=None):
    if start and end and start>end: raise HTTPException(422,"Invalid date range")
    with Session() as db:
        return narrative.summarize(db,scope(db,request),currency,start,end,body.question,body.finding,body.consent)

@app.get("/api/reconciliation")
def reconciliation(request: Request,currency:str="INR",start:date=None,end:date=None):
    if start and end and start>end: raise HTTPException(422,"Invalid date range")
    with Session() as db: return reconcile(db,scope(db,request),currency,start,end)

from decimal import Decimal
from .extensions import suggestions, scenario

class MappingRequest(BaseModel):
    headers: list[str] = Field(min_length=1,max_length=80)
    consent: bool = False

@app.post("/api/mapping")
def mapping(body:MappingRequest,request:Request):
    if any(len(h)>100 for h in body.headers): raise HTTPException(422,"Header exceeds 100 characters")
    with Session() as db: return suggestions(body.headers,scope(db,request),body.consent)

class ScenarioRequest(BaseModel):
    revenue: Decimal = Field(ge=-100,le=500,decimal_places=2)
    expenses: Decimal = Field(ge=-100,le=500,decimal_places=2)
    consent: bool = False

@app.post("/api/scenario")
def simulate(body:ScenarioRequest,request:Request,currency:Literal["INR","USD","GBP","EUR"]="INR",start:date=None,end:date=None):
    if start and end and start>end: raise HTTPException(422,"Invalid date range")
    with Session() as db:
        ws=scope(db,request)
        data=analyze(db,ws,currency,start,end)
        result=scenario(data,body.revenue,body.expenses)
        fallback="Projected expenses exceed revenue. Review payment timing and collections." if Decimal(result["net"])<0 else "Projected revenue covers expenses. Check the assumptions against upcoming invoices."
        advice={"source":"rules","summary":fallback}
        if body.consent:
            prompt=f"Suggest one short business action. This is hypothetical, not a forecast. Currency {currency}, baseline net {data['net']}, revenue change {body.revenue}%, expense change {body.expenses}%, projected totals {result}. Use only these figures."
            advice=narrative.generate(ws,prompt,fallback)
        return dict(result,baseline=data["net"],currency=currency,advice=advice)

def safe_cell(value):
    s = str(value)
    return (
        "'" + s
        if s.lstrip().startswith(("=", "+", "-", "@"))
        or s.startswith(("\t", "\r", "\n"))
        else s
    )


def download(rows, name):
    def output():
        buf = io.StringIO(newline="")
        writer = csv.writer(buf)
        for row in rows:
            writer.writerow([safe_cell(v) for v in row])
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate()

    return StreamingResponse(
        output(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@app.get("/api/quality")
def quality(request: Request):
    with Session() as db:
        ws = scope(db, request)
        rows = (
            db.query(Rejection.reason, func.count(Rejection.id))
            .join(Job, Job.id == Rejection.job)
            .filter(Job.workspace == ws)
            .group_by(Rejection.reason)
            .order_by(func.count(Rejection.id).desc(), Rejection.reason)
        )
        return [{"reason": reason, "records": str(count)} for reason, count in rows]


@app.get("/api/rejections/{job_id}")
def rejected(job_id: str, request: Request):
    with Session() as db:
        owner = db.query(Job).filter_by(id=job_id, workspace=scope(db, request)).first()
        if not owner:
            raise HTTPException(404, "Unknown job")
        rows = (
            db.query(Rejection.line, Rejection.reason, Rejection.raw)
            .filter_by(job=job_id)
            .order_by(Rejection.line)
            .all()
        )
        return download(
            [
                ["Line", "Reason", "Original fields…"],
                *([r.line, r.reason, *r.raw] for r in rows),
            ],
            "rejections.csv",
        )


@app.get("/api/transactions")
def transactions(
    request: Request,
    currency: str = "",
    q: str = Query("", max_length=500),
    page: int = Query(1, ge=1),
    export: bool = False,
    start: date = None,
    end: date = None,
    ref_id: str = "",
):
    if start and end and start > end:
        raise HTTPException(422, "Invalid date range")
    with Session() as db:
        query = db.query(T).filter_by(workspace=scope(db, request))
        if currency:
            query = query.filter_by(currency=currency)
        if start:
            query = query.filter(T.day >= start)
        if end:
            query = query.filter(T.day <= end)
        if ref_id:
            query = query.filter_by(id=ref_id)
        if q:
            query = query.filter(
                T.merchant.icontains(q, autoescape=True)
                | T.ref.icontains(q, autoescape=True)
            )
        fields = "id day ref account source merchant category amount currency direction status".split()
        query = query.order_by(T.day.desc(), T.ref, T.id)
        if export:
            ws = scope(db, request)
            stmt = query.with_entities(*(getattr(T, f) for f in fields)).statement

            def stream():
                yield fields
                with Session() as reader:
                    yield from reader.execute(stmt.execution_options(yield_per=500))

            return download(stream(), "transactions.csv")
        rows = query.offset((page - 1) * 25).limit(25).all()
        return dict(
            total=query.count(),
            rows=[{f: str(getattr(r, f)) for f in fields} for r in rows],
        )


if Path("frontend/dist/index.html").exists():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="dashboard")
