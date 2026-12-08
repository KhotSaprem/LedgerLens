import {Mapping, Simulator} from "./Extensions";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  CartesianGrid,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import "./style.css";
type Row = Record<string, string>;
type Finding = {
  rule: string;
  severity: string;
  observed: string;
  baseline: string;
  reason: string;
  action: string;
  refs: string[];
  currency: string;
};
type Summary = {
  income: string;
  expenses: string;
  net: string;
  volume: number;
  findings: Finding[];
  trends: Row[];
  categories: Row[];
  merchants: Row[];
};
type Job = {
  id: string;
  source: string;
  stage: string;
  created: string;
  error?: string;
  metrics: Record<string, number>;
  stages: { stage: string; at: string }[];
};
const screens = [
  "Executive Dashboard",
  "Data Ingestion Studio",
  "Pipeline Monitor",
  "Data Quality Centre",
  "Risk and Intelligence Centre",
  "Transaction Explorer",
];
const cash = (s: string) =>
  Number(s).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
async function api<T>(url: string, options?: RequestInit): Promise<T> {
  const r = await fetch("/api/" + url, options);
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw Error(
      typeof e.detail === "string"
        ? e.detail
        : "Request failed (" + r.status + ")",
    );
  }
  return r.json();
}
function Table({ rows, columns }: { rows: Row[]; columns: string[] }) {
  return rows.length ? (
    <div className="overflow-auto">
      <table className="w-full">
        <thead>
          <tr>
            {columns.map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i}>
              {columns.map((k) => (
                <td key={k} data-field={k} data-state={r[k]}>{r[k] ?? "Unavailable"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p>No matching records.</p>
  );
}
function Reconciliation({query}:{query:string}){
 const [result,R]=useState<{counts:Record<string,number>,examples:Row[]}>(),[error,E]=useState("");
 useEffect(()=>{let active=true;api<{counts:Record<string,number>,examples:Row[]}>("reconciliation?"+query).then(r=>active&&R(r)).catch(e=>active&&E(e.message));return()=>{active=false}},[query]);
 return <section><h2>Cross-source reconciliation</h2><p>Successful records within the selected period and currency. Matches require a unique counterpart in both directions.</p>{error||(!result?"Loading…":<><p>{Object.entries(result.counts).map(([s,n])=>s+" "+n).join(" · ")||"No records to reconcile."}</p><Table rows={result.examples} columns={["status","source","reference","amount","candidates"]}/></>)}</section>
}
function Ask({query,index}:{query:string,index?:number}){
  const [question,Q]=useState("What are my biggest financial risks?"),[consent,C]=useState(false),[answer,A]=useState(""),[busy,B]=useState(false);
  const finding=index!==undefined;
  async function ask(){
    B(true);
    try{const r=await api<{summary:string,source:string}>("copilot?"+query,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:finding?"Explain this finding, impact, verification and next steps.":question,finding:index,consent})});A(r.source+" · "+r.summary)}
    catch(e){A((e as Error).message)}finally{B(false)}
  }
  return <details><summary>{finding?"Explain with AI":"Ask LedgerLens"}</summary>{!finding&&<><div>{["What are my biggest risks?","Which supplier should I investigate?","Are there duplicate payments?"].map(q=><button key={q} onClick={()=>Q(q)}>{q}</button>)}</div><label>Question<input maxLength={400} value={question} onChange={e=>Q(e.target.value)}/></label></>}<label><span><input type="checkbox" checked={consent} onChange={e=>C(e.target.checked)}/> Allow Gemini to receive my question, selected totals and finding evidence, including supplier names and transaction references.</span></label><button disabled={busy||!question.trim()} onClick={ask}>{busy?"Working…":"Get explanation"}</button><p role="status">{answer}</p></details>
}
function Narrative({ query }: { query: string }) {
  const [message, setMessage] = useState(""),
    [pending, setPending] = useState(false);
  async function generate() {
    setPending(true);
    try {
      const data = await api<{ source: string; summary: string }>(
        "narrative?" + query,
        { method: "POST" },
      );
      setMessage(data.source + " · " + data.summary);
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <section>
      <h2>Optional narrative</h2>
      <p>Send only this view’s revenue, expenses, net and volume to Gemini.</p>
      <button disabled={pending} onClick={generate}>
        {pending ? "Generating…" : "Send totals and summarize"}
      </button>
      <p role="status">{message}</p>
    </section>
  );
}
function App() {
  const [narrativeEnabled, enableNarrative] = useState(false);
  const [issues, setIssues] = useState<Row[]>([]);
  const [preview, setPreview] = useState("");
  const [screen, show] = useState(0),
    [jobs, setJobs] = useState<Job[]>([]),
    [currency, C] = useState("INR"),
    [currencies, CS] = useState<string[]>([]);
  const [start, S] = useState(""),
    [end, E] = useState(""),
    [summary, A] = useState<Summary>(),
    [search, Q] = useState(""),
    [page, P] = useState(1),
    [ref, R] = useState("");
  const [rows, T] = useState<{ total: number; rows: Row[] }>({
      total: 0,
      rows: [],
    }),
    [source, U] = useState("bank"),
    [severity, V] = useState("all");
  const [busy, B] = useState(false),
    [error, err] = useState(""),
    [notice, N] = useState(""),
    [revision, refresh] = useState(0),
    [ready, init] = useState(false);
  const [file, F] = useState<File | null>(null),
    [timedOut, timeout] = useState(false),
    [resetting, confirmReset] = useState(false);
  const [mapped,setMapped]=useState<Blob|null>(null);
  const bump = () => refresh((n) => n + 1);
  useEffect(() => {
    setPreview("");
    if (!file) return;
    let current = true;
    file
      .slice(0, 4096)
      .text()
      .then((s) => {
        if (current) setPreview(s.split(/\r?\n/).slice(0, 5).join("\n"));
      })
      .catch(() => {
        if (current) setPreview("Preview unavailable.");
      });
    return () => {
      current = false;
    };
  }, [file]);
  useEffect(() => {
    if (!ready || screen !== 3) return;
    let current = true;
    api<Row[]>("quality")
      .then((data) => {
        if (current) setIssues(data);
      })
      .catch((e) => current && err(e.message));
    return () => {
      current = false;
    };
  }, [ready, screen, revision]);
  const query = new URLSearchParams({
    currency,
    ...(start ? { start } : {}),
    ...(end ? { end } : {}),
  }).toString();
  const txQuery =
    query +
    "&" +
    new URLSearchParams({ q: search, page: String(page), ref_id: ref });
  useEffect(() => {
    api<{ narrative_enabled: boolean }>("session")
      .then((data) => {
        enableNarrative(data.narrative_enabled);
        init(true);
      })
      .catch((e) => err(e.message));
  }, []);
  useEffect(() => {
    if (!ready) return;
    let live = true;
    Promise.all([api<Job[]>("jobs"), api<string[]>("currencies")])
      .then(([j, c]) => {
        if (live) {
          setJobs(j);
          CS(c);
          if (c.length && !c.includes(currency)) C(c[0]);
        }
      })
      .catch((e) => live && err(e.message));
    return () => {
      live = false;
    };
  }, [ready, revision, currency]);
  const pending = jobs.some((j) => !["completed", "failed"].includes(j.stage));
  useEffect(() => {
    if (!pending || timedOut) return;
    const poll = setInterval(bump, 1500);
    const limit = setTimeout(() => timeout(true), 120000);
    return () => {
      clearInterval(poll);
      clearTimeout(limit);
    };
  }, [pending, timedOut]);
  useEffect(() => {
    if (!ready) return;
    let live = true;
    A(undefined);
    api<Summary>("analytics?" + query)
      .then((a) => {
        if (live) A(a);
      })
      .catch((e) => live && err(e.message));
    return () => {
      live = false;
    };
  }, [ready, query, revision]);
  useEffect(() => {
    if (!ready || screen !== 5) return;
    let live = true;
    const timer = setTimeout(
      () =>
        api<typeof rows>("transactions?" + txQuery)
          .then((r) => live && T(r))
          .catch((e) => live && err(e.message)),
      150,
    );
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [ready, screen, txQuery, revision]);
  async function submit(demo: boolean) {
    if (!demo && !file) return;
    B(true);
    err("");
    try {
      const result = await api<Job & { replay?: boolean }>(
        demo ? "demo" : "import/" + source,
        demo
          ? { method: "POST" }
          : {
              method: "POST",
              headers: { "Content-Type": "text/csv" },
              body: mapped,
            },
      );
      N(
        result.replay
          ? "This file already has an import receipt."
          : demo
            ? "Synthetic demo queued."
            : "File queued.",
      );
      timeout(false);
      show(2);
      bump();
    } catch (e) {
      err((e as Error).message);
    } finally {
      B(false);
    }
  }
  async function reset() {
    B(true);
    try {
      await api("reset", { method: "POST" });
      await api("session");
      setJobs([]);
      T({ total: 0, rows: [] });
      A(undefined);
      C("INR");
      S("");
      E("");
      Q("");
      P(1);
      R("");
      F(null);
      N("Workspace cleared.");
      confirmReset(false);
      show(0);
      bump();
    } catch (e) {
      err((e as Error).message);
    } finally {
      B(false);
    }
  }
  function inspect(id: string) {
    R(id);
    Q("");
    P(1);
    S("");
    E("");
    show(5);
  }
  const metrics = (k: string) =>
    jobs.reduce((sum, j) => sum + (j.metrics[k] || 0), 0);
  const findings = summary?.findings ?? [];
  function finding(f: Finding, i: number) {
    return (
      <section key={i} className="finding" data-severity={f.severity}>
        <small className="font-semibold text-teal-800">
          {f.severity.toUpperCase()} · {f.rule}
        </small>
        <h2>{f.reason}</h2>
        <p>
          Observed {f.observed} · Baseline {f.baseline} · {f.currency}
        </p>
        <p>{f.action}</p><Ask key={query+JSON.stringify(f)} query={query} index={findings.indexOf(f)}/>
        {f.refs.map((id, i) => (
          <button key={id} onClick={() => inspect(id)}>
            Inspect transaction {i + 1}
          </button>
        ))}
      </section>
    );
  }
  return (
    <>
      <header className="bg-slate-900 text-white px-6 py-4 flex items-center justify-between">
        <div className="mast"><i aria-hidden="true"/><b>LEDGERLENS<span>.</span></b><small>Financial intelligence<br/>Industrial operations</small></div>
        <button
          className="primary"
          disabled={busy || !ready}
          onClick={() => submit(true)}
        >
          Explore Demo
        </button>
      </header>
      <div className="max-w-7xl mx-auto grid md:grid-cols-[220px_1fr] gap-6 p-4 md:p-7">
        <aside>
          <nav
            aria-label="Workspace"
            className="flex md:flex-col flex-wrap gap-2"
          >
            {screens.map((s, i) => (
              <button
                key={s}
                aria-current={screen === i ? "page" : undefined}
                className={screen === i ? "primary text-left" : "text-left"}
                onClick={() => {
                  show(i);
                  err("");
                }}
              >
                {s}
              </button>
            ))}
          </nav>
          <p className="text-sm text-slate-600 mt-5">
            Public demo workspace. Use synthetic files only. Data expires after
            24 hours.
          </p>
          <button onClick={() => confirmReset(true)}>Reset workspace</button>
          {resetting && (
            <section>
              <p>Delete this workspace and its imports?</p>
              <button disabled={busy} onClick={reset}>
                Delete my workspace
              </button>
              <button onClick={() => confirmReset(false)}>Cancel</button>
            </section>
          )}
        </aside>
        <main className="min-w-0" data-screen={screen}><div className="folio">Workspace / <b>{String(screen+1).padStart(2,"0")}</b></div>
          <h1>{screens[screen]}</h1>
          {error && (
            <p role="alert" className="text-red-800">
              {error}
            </p>
          )}
          {notice && <p role="status">{notice}</p>}
          {[0, 4, 5].includes(screen) && (
            <section className="flex gap-3 flex-wrap">
              <label>
                Currency
                <select
                  value={currency}
                  onChange={(e) => {
                    C(e.target.value);
                    P(1);
                  }}
                >
                  {(currencies.length ? currencies : [currency]).map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label>
                From
                <input
                  type="date"
                  value={start}
                  max={end || undefined}
                  onChange={(e) => {
                    S(e.target.value);
                    P(1);
                  }}
                />
              </label>
              <label>
                Through
                <input
                  type="date"
                  value={end}
                  min={start || undefined}
                  onChange={(e) => {
                    E(e.target.value);
                    P(1);
                  }}
                />
              </label>
            </section>
          )}
          {screen === 0 &&
            (summary ? (
              <>
                <div className="report-heading"><h2>LedgerLens financial intelligence report</h2><p>{currency} · {start||"Earliest record"} to {end||"Latest record"}</p></div><div className="financial-strip">
                  {[
                    ["Net cash flow", summary.net],
                    ["Revenue", summary.income],
                    ["Expenses", summary.expenses],
                  ].map(([k, v]) => (
                    <section key={k} className="metric">
                      <p>{k}</p>
                      <strong className="text-2xl">
                        {currency} {cash(v)}
                      </strong>
                    </section>
                  ))}
                </div>
                <div className="toolband">
                  <Simulator key={"scenario"+query+revision} query={query}/><button onClick={()=>window.print()}>Print financial report</button><Ask key={query+revision} query={query}/></div><section className="chart-panel"><h2>Monthly cash flow</h2>
                  {summary.trends.length ? (
                    <>
                      <ResponsiveContainer width="100%" height={240}>
                        <BarChart
                          data={summary.trends.map((t) => ({
                            ...t,
                            credit: Number(t.credit),
                            debit: Number(t.debit),
                          }))}
                        >
                          <CartesianGrid vertical={false} stroke="var(--line)" strokeDasharray="3 3"/><XAxis dataKey="month" tickLine={false}/>
                          <YAxis />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="credit" name="Revenue" fill="var(--positive)" />
                          <Bar dataKey="debit" name="Expenses" fill="var(--ink)" />
                        </BarChart>
                      </ResponsiveContainer>
                      <Table
                        rows={summary.trends}
                        columns={["month", "expense_change"]}
                      />
                    </>
                  ) : (
                    <p>
                      Explore the synthetic demo or upload a CSV to see cash
                      flow.
                    </p>
                  )}
                </section>
                <section>
                  <h2>Top suppliers by spend</h2>
                  <Table
                    rows={summary.merchants.slice(0, 10)}
                    columns={["name", "value"]}
                  />
                </section>
                <section>
                  <h2>Expenses by category</h2>
                  <Table
                    rows={summary.categories}
                    columns={["name", "value"]}
                  />
                </section>
                <h2>
                  {summary.volume} transactions · {findings.length} findings
                </h2>
                <Reconciliation key={query+revision} query={query}/>{findings.slice(0, 3).map(finding)}
                {narrativeEnabled && (
                  <Narrative key={query + revision} query={query} />
                )}
              </>
            ) : (
              <p>Loading summary…</p>
            ))}
          {screen === 1 && (
            <section>
              <h2>Import a UTF-8 CSV</h2>
              <div className="grid gap-4">
                <label>
                  Source
                  <select
                    aria-label="Source"
                    value={source}
                    onChange={(e) => U(e.target.value)}
                  >
                    {["bank", "sales", "expenses"].map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </label>
                <a href={"/api/templates/" + source}>
                  Download {source} template
                </a>
                <label>
                  CSV file
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    onChange={(e) => {setMapped(null);F(e.target.files?.[0] ?? null)}}
                  />
                </label>
                {file && <Mapping key={source+file.name+file.lastModified} source={source} file={file} ready={setMapped}/>}
                {file && (
                  <details open>
                    <summary>File preview · {file.name}</summary>
                    <pre className="overflow-auto text-sm p-3 bg-slate-50">
                      {preview}
                    </pre>
                  </details>
                )}
                <button
                  className="primary"
                  disabled={!ready || busy || !file || !mapped}
                  onClick={() => submit(false)}
                >
                  Import file
                </button>
              </div>
            </section>
          )}
          {screen === 2 && (
            <>
              {timedOut && (
                <button
                  onClick={() => {
                    timeout(false);
                    bump();
                  }}
                >
                  Resume status checks
                </button>
              )}
              {!jobs.length && <p>No imports yet.</p>}
              {jobs.map((j) => (
                <section key={j.id}>
                  <h2>
                    {j.source} · {j.stage}
                  </h2>
                  <p>
                    {j.created.replace("T", " ")} UTC · {j.id.slice(0, 8)}
                  </p>
                  <ol className="stages">{["queued","extracting","validating","transforming","enriching","loading","analysing",...(j.stage==="failed"?["failed"]:["completed"])].map(stage=><li key={stage} data-state={stage===j.stage?stage==="failed"?"failed":"current":j.stages.some(s=>s.stage===stage)?"done":"pending"}>{stage}</li>)}</ol>
                  {j.error && <p role="alert">{j.error}</p>}
                  <p>
                    {Object.entries(j.metrics)
                      .map(([k, v]) => k + " " + v)
                      .join(" · ")}
                  </p>
                </section>
              ))}
            </>
          )}
          {screen === 3 && (
            <section>
              <h2>Import quality</h2>
              {issues.length > 0 && (
                <Table rows={issues} columns={["reason", "records"]} />
              )}
              <p>
                Accepted / input rows ·{" "}
                {metrics("input")
                  ? ((100 * metrics("accepted")) / metrics("input")).toFixed(
                      1,
                    ) + "%"
                  : "Unavailable"}
              </p>
              <p>
                {metrics("loaded")} loaded · {metrics("duplicates")} duplicates
                · {metrics("rejected")} rejected
              </p>
              {jobs
                .filter((j) => j.metrics.rejected > 0)
                .map((j) => (
                  <p key={j.id}>
                    <a href={"/api/rejections/" + j.id}>
                      Download {j.source} rejection report ({j.metrics.rejected}{" "}
                      rows) · {j.id.slice(0, 8)}
                    </a>
                  </p>
                ))}
            </section>
          )}
          {screen === 4 && (
            <>
              <label>
                Severity
                <select value={severity} onChange={(e) => V(e.target.value)}>
                  {["all", "high", "medium"].map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
              {findings
                .filter((f) => severity === "all" || f.severity === severity)
                .map(finding)}
              {!findings.some(
                (f) => severity === "all" || f.severity === severity,
              ) && <p>No matching findings.</p>}
            </>
          )}
          {screen === 5 && (
            <section>
              <label>
                Merchant or reference
                <input
                  value={search}
                  onChange={(e) => {
                    Q(e.target.value);
                    P(1);
                  }}
                />
              </label>
              {ref && (
                <button onClick={() => R("")}>Clear evidence filter</button>
              )}
              <p>
                <a href={"/api/transactions?" + txQuery + "&export=true"}>
                  Export filtered CSV
                </a>
              </p>
              <Table
                rows={rows.rows}
                columns={[
                  "day",
                  "ref",
                  "merchant",
                  "amount",
                  "currency",
                  "direction",
                  "category",
                  "status",
                  "source",
                ]}
              />
              <div className="flex items-center gap-3 mt-3">
                <button disabled={page <= 1} onClick={() => P(page - 1)}>
                  Previous
                </button>
                <span>
                  Page {page} · {rows.total} records
                </span>
                <button
                  disabled={page * 25 >= rows.total}
                  onClick={() => P(page + 1)}
                >
                  Next
                </button>
              </div>
            </section>
          )}
        </main>
      </div>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
