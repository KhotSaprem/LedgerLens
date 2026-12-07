import csv
import os
import re
import secrets
from contextlib import closing
from decimal import Decimal
from html import escape
from http.cookies import SimpleCookie
from pathlib import Path
from wsgiref.simple_server import make_server

from pipeline import LIMIT, connect, ingest, totals

SAMPLE = Path(__file__).with_name("sample.csv").read_bytes()
PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>LedgerLens</title><style>
*{box-sizing:border-box}body{background:#f3f5ef;color:#18362f;font:16px/1.55 system-ui;margin:0}
main{max-width:850px;margin:auto;padding:6vh 24px}h1{font: bold clamp(44px,9vw,80px) Georgia;margin:0}
section{background:white;border:1px solid #ced8cf;padding:22px;margin:18px 0;border-radius:12px}
button,a{font:inherit;color:#125440}button{padding:8px 14px;cursor:pointer}td,th{text-align:left;padding:6px 10px}table{border-collapse:collapse}section{overflow:auto}
</style><main><h1>LedgerLens</h1><p>Import transactions and reconcile cash flow by currency.</p>
<section><h2>Import transactions</h2><input aria-label="Transaction CSV" type=file accept=".csv" id=file>
<button id=upload>Import CSV</button> <button id=demo>Try sample</button> <a href="/sample.csv">Download sample CSV</a>
<p id=feedback role=status></p></section><div id=result>CONTENT</div></main>
<script>
async function submit(path,body){try{const r=await fetch(path,{method:'POST',body});if(!r.ok)throw Error(await r.text());
document.getElementById('result').innerHTML=await r.text();feedback.textContent='Import complete';}
catch(e){feedback.textContent=e.message}}
upload.onclick=()=>file.files.length?submit('/import',file.files[0]):feedback.textContent='Choose a CSV file first';
demo.onclick=()=>submit('/demo','');
</script>"""


def dashboard(db, workspace, report=None):
    html = "<section><h2>Cash flow</h2>"
    balances = totals(db, workspace)
    if balances:
        html += "<table><tr><th>Currency<th>Income<th>Expenses<th>Net"
        for currency, (income, expense) in sorted(balances.items()):
            html += "<tr><td>" + escape(currency)
            for cents in (income, expense, income-expense):
                html += f"<td>{Decimal(cents)/100:,.2f}"
        html += "</table>"
    else:
        html += "<p>No successful transactions yet.</p>"
    html += "</section>"
    if report:
        html += "<section><h2>Import receipt</h2>"
        if report.get("replay"):
            html += "<p>Already imported. Original receipt shown below.</p>"
        html += f"<p>{report['loaded']} loaded &middot; {report['duplicates']} duplicates &middot; {len(report['rejected'])} rejected</p>"
        for line, reason in report["rejected"]:
            html += f"<div>CSV line {line} &mdash; {escape(reason)}</div>"
        html += "</section>"
    return html


def app(env, start):
    cookies = SimpleCookie()
    cookies.load(env.get("HTTP_COOKIE", ""))
    token = cookies.get("workspace")
    workspace = token.value if token and re.fullmatch("[0-9a-f]{64}", token.value) else secrets.token_hex(32)
    path = env["PATH_INFO"]
    method = env["REQUEST_METHOD"]
    headers = [("Cache-Control", "no-store"), ("Set-Cookie", f"workspace={workspace}; Path=/; HttpOnly; SameSite=Strict")]
    status, mime = "200 OK", "text/html; charset=utf-8"
    try:
        with closing(connect(os.environ.get("LEDGER_DB", "ledger.sqlite3"))) as db:
            if (method, path) == ("GET", "/"):
                body = PAGE.replace("CONTENT", dashboard(db, workspace)).encode()
            elif (method, path) == ("GET", "/sample.csv"):
                body, mime = SAMPLE, "text/csv"
            elif method == "POST" and path in ("/demo", "/import"):
                length = int(env.get("CONTENT_LENGTH") or 0)
                if not 0 <= length <= LIMIT:
                    raise ValueError("File exceeds 5 MiB")
                data = SAMPLE if path == "/demo" else env["wsgi.input"].read(length)
                body = dashboard(db, workspace, ingest(db, workspace, data)).encode()
            else:
                status, body = "404 Not Found", b"Unknown route"
    except (ValueError, csv.Error) as exc:
        status, mime, body = "400 Bad Request", "text/plain; charset=utf-8", str(exc).encode()
    start(status, headers + [("Content-Type", mime)])
    return [body]


if __name__ == "__main__":
    with make_server("127.0.0.1", 8000, app) as server:
        print("LedgerLens at http://127.0.0.1:8000", flush=True)
        server.serve_forever()
