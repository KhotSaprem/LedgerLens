import csv
import io
import os
import pytest

# Default to a temporary SQLite database for portable tests. TEST_DATABASE_URL
# may point to a dedicated disposable PostgreSQL database.
import tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "sqlite:///" + str(Path(tmp.name) / "qa.sqlite")
)
os.environ["COOKIE_SECURE"] = "0"
from fastapi.testclient import TestClient
from service.api import app, safe_cell
from service.db import Base, engine, Session, Job, Finding
from service.etl import demo_data, TEMPLATES
from service import tasks
from service.tasks import run


def test_optional_narrative(client, monkeypatch):
    from service import narrative

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert not client.get("/api/session").json()["narrative_enabled"]
    assert client.post("/api/narrative").json()["source"] == "rules"
    monkeypatch.setenv("GEMINI_API_KEY", "test-placeholder")
    monkeypatch.setenv("GEMINI_MODEL", "fixture-model")
    monkeypatch.setenv("BROKER_URL", "redis://unused")

    def offline(*args, **kwargs):
        raise narrative.redis.ConnectionError()

    monkeypatch.setattr(narrative.redis.Redis, "from_url", offline)
    assert client.get("/api/session").json()["narrative_enabled"]
    assert client.post("/api/narrative").json()["source"] == "rules"


@pytest.fixture
def client(monkeypatch):
    Base.metadata.create_all(engine)
    monkeypatch.setattr(tasks.process, "apply_async", lambda args, retry: run(*args))
    with TestClient(app) as c:
        assert c.get("/api/session").status_code == 200
        yield c


def upload(c, data, source="bank"):
    r = c.post(
        "/api/import/" + source, content=data, headers={"Content-Type": "text/csv"}
    )
    assert r.status_code == 202, r.text
    return r.json()["id"]


def test_full_flow(client):
    c = client
    assert c.get("/api/health").json() == {"status": "ok"}
    jid = upload(c, demo_data())
    assert upload(c, demo_data()) == jid
    run(jid)
    job = c.get("/api/jobs").json()[0]
    assert job["stage"] == "completed", job
    assert {k: v for k, v in job["metrics"].items() if k != "seconds"} == dict(
        input=14, accepted=13, loaded=12, rejected=1, duplicates=1
    )
    assert [s["stage"] for s in job["stages"]] == [
        "queued",
        "extracting",
        "validating",
        "transforming",
        "enriching",
        "loading",
        "analysing",
        "completed",
    ]
    assert "15,Expected" in c.get("/api/rejections/" + jid).text
    assert c.get("/api/quality").json() == [
        {
            "reason": "Expected a nonnegative amount with up to two decimals",
            "records": "1",
        }
    ]
    a = c.get("/api/analytics").json()
    assert (
        float(a["income"]) == 1800
        and float(a["expenses"]) == 2765
        and float(a["net"]) == -965
    )
    assert {f["rule"] for f in a["findings"]} == {
        "NEGATIVE_CASH_FLOW",
        "SUPPLIER_CONCENTRATION",
        "POSSIBLE_REPEAT_PAYMENT",
        "LARGE_TRANSACTION",
        "CATEGORY_SPIKE",
    }
    assert float(c.get("/api/analytics?currency=USD").json()["net"]) == 120
    assert (
        float(c.get("/api/analytics?start=2025-11-01&end=2025-11-30").json()["net"])
        == -1850
    )
    assert c.get("/api/transactions?q=NOV-2").json()["total"] == 1
    with Session() as db:
        assert db.get(Job, jid).payload is None
        assert db.query(Finding).filter_by(
            workspace=db.get(Job, jid).workspace
        ).count() == len(a["findings"])
    with TestClient(app) as other:
        other.get("/api/session")
        assert other.get("/api/jobs").json() == []
        assert other.get("/api/rejections/" + jid).status_code == 404
        assert other.get("/api/transactions").json()["total"] == 0


@pytest.mark.parametrize("source", ["bank", "sales", "expenses"])
def test_templates(client, source):
    data = client.get("/api/templates/" + source).content
    upload(client, data, source)
    row = client.get("/api/transactions").json()["rows"][0]
    assert row["source"] == source
    assert row["direction"] == ("debit" if source == "expenses" else "credit")
    assert row["status"] == "success"
    assert not any(
        f["rule"] == "LARGE_TRANSACTION"
        for f in client.get("/api/analytics").json()["findings"]
    )


@pytest.mark.parametrize(
    "data", [b"wrong,header\n1,2", b"\xff", TEMPLATES["bank"].encode()]
)
def test_failed_jobs(client, data):
    upload(client, data)
    j = client.get("/api/jobs").json()[0]
    assert j["stage"] == "failed" and j["error"]


def test_dedup_invalid_and_formula(client):
    data = client.get("/api/templates/bank").text
    upload(client, data)
    row = data.splitlines()[1]
    new = (
        data
        + row.replace("120.50", "121.50")
        + "\n"
        + row.replace("B001", "B002").replace("2025-11-01", "NO")
        + "\n"
        + row.replace("B001", "B003").replace("North Studio", "=SUM(1)")
        + "\n"
    )
    upload(client, new)
    m = client.get("/api/jobs").json()[0]["metrics"]
    assert (m["duplicates"], m["loaded"], m["rejected"]) == (1, 1, 2)
    assert "'=SUM(1)" in client.get("/api/transactions?export=true").text


def test_limits_and_empty(client, monkeypatch):
    from service import api, etl

    assert client.get("/api/analytics").json()["trends"] == []
    monkeypatch.setattr(api, "MAX_BYTES", 5)
    assert (
        client.post(
            "/api/import/bank", content=b"123456", headers={"Content-Type": "text/csv"}
        ).status_code
        == 413
    )
    monkeypatch.setattr(etl, "MAX_ROWS", 1)
    with pytest.raises(ValueError, match="Maximum"):
        etl.extract(demo_data(), "bank")
    assert (
        client.post(
            "/api/reset", headers={"origin": "https://outside.invalid"}
        ).status_code
        == 403
    )
    assert client.post("/api/reset").status_code == 200
    assert client.get("/api/jobs").status_code == 401
    assert safe_cell("  +cmd").startswith("'")


def test_statuses_and_retries(client):
    data = client.get("/api/templates/bank").text
    rows = data.splitlines()
    upload(
        client,
        data + rows[1].replace("B001", "B002").replace("success", "failed") + "\n",
    )
    a = client.get("/api/analytics").json()
    assert a["volume"] == 2 and float(a["income"]) == 120.50

def test_cross_source_demo_and_copilot(client):
    assert client.post("/api/demo").status_code==202
    result=client.get("/api/reconciliation").json()
    assert result["counts"]["Matched"]==1
    assert result["counts"]["Potential missing receipt"]==1
    assert result["counts"]["Ambiguous"]==1
    assert result["counts"]["Unmatched outgoing payment"]==7
    assert float(client.get("/api/analytics").json()["net"])==-965
    answer=client.post("/api/copilot",json={"question":"What is my exposure?","consent":False}).json()
    assert answer["source"]=="rules" and "965" in answer["summary"]
    with TestClient(app) as other:
        other.get("/api/session")
        assert other.get("/api/reconciliation").json()["examples"]==[]
        assert "NOV-2" not in other.post("/api/copilot",json={"question":"Risks?"}).json()["summary"]

def test_mapping_and_scenario(client, monkeypatch):
    from service import narrative
    prompts=[]
    def suggest(workspace,prompt,fallback):
        prompts.append(prompt)
        return {"source":"Gemini","summary":'["amount"]'}
    monkeypatch.setattr(narrative,"generate",suggest)
    headers={"headers":["invoice_id","supplier","gross value"]}
    assert client.post("/api/mapping",json=headers).json()["mapping"]==["txn_id","merchant",""]
    assert not prompts
    assert client.post("/api/mapping",json=dict(headers,consent=True)).json()["mapping"][-1]=="amount"
    assert "gross value" in prompts[0]
    upload(client,demo_data())
    body={"revenue":10,"expenses":0}
    result=client.post("/api/scenario",json=body).json()
    assert result["net"]=="-785.00" and result["delta"]=="180.00"
    assert result["advice"]["source"]=="rules"
    assert client.post("/api/scenario",json=dict(body,revenue=-101)).status_code==422
    assert float(client.get("/api/analytics").json()["net"])==-965
    with TestClient(app) as other:
        other.get("/api/session")
        assert float(other.post("/api/scenario",json=body).json()["net"])==0
