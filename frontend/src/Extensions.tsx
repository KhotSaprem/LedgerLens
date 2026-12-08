import React,{useEffect,useState} from "react";

async function post<T>(url:string,body:unknown):Promise<T>{
 const response=await fetch("/api/"+url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 if(!response.ok) throw Error("Check the inputs and try again ("+response.status+").");
 return response.json();
}

// Read only the first logical record. Preserve all original data bytes in the upload.
async function header(file:File){
 const text=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await file.slice(0,16384).arrayBuffer(),{stream:file.size>16384});
 let quote=false,cell="",columns:string[]=[];
 for(let i=text.charCodeAt(0)===0xfeff?1:0;i<text.length;i++){
  const c=text[i];
  if(c==='"'){if(quote&&text[i+1]==='"'){cell+='"';i++}else quote=!quote}
  else if(!quote&&c===','){columns.push(cell);cell=""}
  else if(!quote&&(c==='\r'||c==='\n')){columns.push(cell);return {columns,offset:new TextEncoder().encode(text.slice(0,i)).length}}
  else cell+=c;
 }
 throw Error("Use a UTF-8 CSV with a header line under 16 KiB and at least one data row.");
}
type Suggestion={fields:string[],mapping:string[]};
export function Mapping({file,source,ready}:{file:File,source:string,ready:(blob:Blob|null)=>void}){
 const [columns,C]=useState<string[]>([]),[offset,O]=useState(0),[fields,F]=useState<string[]>([]),[values,V]=useState<string[]>([]),[error,E]=useState(""),[busy,B]=useState(false);
 useEffect(()=>{let live=true;ready(null);header(file).then(async h=>{const r=await post<Suggestion>("mapping",{headers:h.columns});if(live){C(h.columns);O(h.offset);F(r.fields);V(r.mapping)}}).catch(e=>live&&E(e.message));return()=>{live=false}},[file]);
 const valid=fields.length>0&&fields.filter(f=>f!=="category"&&(f!=="direction"||source==="bank")).every(f=>values.includes(f))&&new Set(values.filter(Boolean)).size===values.filter(Boolean).length;
 useEffect(()=>{ready(valid&&!busy?new Blob([values.map((v,i)=>v||"ignored_"+i).join(","),file.slice(offset)],{type:"text/csv"}):null)},[valid,values,file,offset,busy]);
 async function assist(){B(true);try{const r=await post<Suggestion>("mapping",{headers:columns,consent:true});V(r.mapping)}catch(e){E((e as Error).message)}finally{B(false)}}
 return <details open className="mapping"><summary>Review column mapping</summary><p>Import file confirms these assignments. Each required field needs one column.</p>{columns.map((c,i)=><label key={i}>{c}<select value={values[i]} onChange={e=>V(values.map((v,j)=>j===i?e.target.value:v))}><option value="">Ignore</option>{fields.map(f=><option key={f}>{f}</option>)}</select></label>)}<button disabled={busy||!columns.length} onClick={assist}>Allow Gemini to suggest from header names only</button><p role="status">{error||(!valid?"Review required fields and duplicate assignments.":"Mapping ready.")}</p></details>
}
type Projection={currency:string,baseline:string,net:string,delta:string,income:string,expenses:string,advice:{source:string,summary:string}};
export function Simulator({query}:{query:string}){
 const [income,I]=useState("0"),[cost,C]=useState("0"),[consent,A]=useState(false),[result,R]=useState<Projection>(),[error,E]=useState(""),[busy,B]=useState(false);
 async function calculate(e:React.FormEvent){e.preventDefault();B(true);E("");try{R(await post<Projection>("scenario?"+query,{revenue:income,expenses:cost,consent}))}catch(e){E((e as Error).message)}finally{B(false)}}
 return <details className="sim"><summary>What-if simulator</summary><form onSubmit={calculate}><p>Adjust the selected period’s revenue and expenses to test a hypothetical outcome.</p><fieldset disabled={busy}><label>Revenue change (%)<input type="number" required min="-100" max="500" step=".01" value={income} onChange={e=>{I(e.target.value);R(undefined)}}/></label><label>Expense change (%)<input type="number" required min="-100" max="500" step=".01" value={cost} onChange={e=>{C(e.target.value);R(undefined)}}/></label><label><span><input type="checkbox" checked={consent} onChange={e=>A(e.target.checked)}/> Allow Gemini to review aggregate scenario figures</span></label><button>{busy?"Calculating…":"Calculate scenario"}</button></fieldset></form><p role="status">{error}</p>{result&&<div><h2>Hypothetical outcome · {result.currency}</h2><p>Baseline net {result.baseline} · Projected net {result.net} · Change {result.delta}</p><p>Revenue {result.income} · Expenses {result.expenses}</p><p>{result.advice.source} · {result.advice.summary}</p></div>}</details>
}
