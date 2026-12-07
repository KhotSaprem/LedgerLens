const el = id => document.getElementById(id);
let runtime;
async function boot() {
  const base = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
  const {loadPyodide} = await import(base + "pyodide.mjs");
  const py = await loadPyodide({indexURL: base});
  await py.loadPackage("sqlite3");
  const response = await fetch("pipeline.py");
  if (!response.ok) throw Error("Could not load transaction engine");
  py.runPython(await response.text());
  py.runPython('db = connect(":memory:")');
  return py;
}
let ledger = [];
const money = n => (n / 100).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
function draw() {
  const currency = el("currency").value;
  const entries = ledger.filter(r=>r[4]===currency);
  let credit = 0n, debit = 0n;
  for (const row of entries) {
    if(row[6]!=="success") continue;
    if(row[5]==="credit") credit+=BigInt(row[3]); else debit+=BigInt(row[3]);
  }
  const fmt = cents => {
    const v = cents<0n?-cents:cents;
    return (cents<0n?"−":"")+(v/100n).toLocaleString("en-US")+"."+(v%100n).toString().padStart(2,"0");
  };
  for(const [id,value] of [["net",credit-debit],["income",credit],["expenses",debit]]) el(id).textContent=fmt(value);
  const chart=el("chart"); chart.replaceChildren();
  for(const [label,value] of [["Income",credit],["Expenses",debit]]) {
    const line=document.createElement("div");line.textContent=label+" · "+currency+" "+fmt(value);
    const bar=document.createElement("div");bar.className="bar"+(label==="Expenses"?" expense":"");
    bar.style.width=Number(value*100n/((credit>debit?credit:debit)||1n))+"%";chart.append(line,bar);
  }
  el("rows").replaceChildren();
  for(const row of entries.slice(0,100)) {
    const tr=document.createElement("tr");
    for(const val of [row[0],row[1],row[2],row[5],money(row[3]),row[6]]) {
      const td=document.createElement("td");td.textContent=val;tr.append(td);
    }
    el("rows").append(tr);
  }
  el("count").textContent="Showing "+Math.min(entries.length,100)+" of "+entries.length+" transactions.";
}
async function run(file) {
  el("demo").disabled=el("file").disabled=true;
  try {
    if(file && file.size>5242880) throw Error("File exceeds 5 MiB");
    el("receipt").textContent="Loading transaction engine…";
    const input=file || await fetch("sample.csv").then(r=>{if(!r.ok)throw Error("Sample unavailable");return r.blob()});
    runtime ||= boot().catch(e=>{runtime=null;throw e});
    const py=await runtime;
    py.globals.set("upload",new Uint8Array(await input.arrayBuffer()));
    const report=JSON.parse(py.runPython('json.dumps(ingest(db,"session",bytes(upload)))'));
    ledger=JSON.parse(py.runPython('json.dumps(db.execute("SELECT day, merchant, ref, cents, currency, direction, status FROM ledger ORDER BY day DESC, ref").fetchall())'));
    const selected=el("currency").value;
    el("currency").replaceChildren(...Array.from(new Set(ledger.map(r=>r[4]))).sort().map(c=>new Option(c,c)));
    if([...el("currency").options].some(o=>o.value===selected))el("currency").value=selected;
    draw();
    el("receipt").textContent=(report.replay?"Already imported. Original receipt: ":"")+report.loaded+" loaded · "+report.duplicates+" duplicates · "+report.rejected.length+" rejected"+
      report.rejected.slice(0,10).map(([line,msg])=>"\nLine "+line+" — "+msg).join("")+(report.rejected.length>10?"\nShowing the first 10 rejected rows.":"");
  }catch(e){el("receipt").textContent="Import failed. "+String(e.message).trim().split("\n").filter(Boolean).pop()}
  finally{el("demo").disabled=el("file").disabled=false;el("file").value=""}
}
el("demo").onclick=()=>run();el("file").onchange=e=>e.target.files[0]&&run(e.target.files[0]);el("currency").onchange=draw;
