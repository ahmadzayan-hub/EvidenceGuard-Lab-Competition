import {DATA,verify,benchmark} from "./verifier.mjs";
const $=id=>document.getElementById(id);
for(const [key,r] of Object.entries(DATA)){const tr=document.createElement("tr");for(const v of [key,r.metric,r.value+" "+r.unit]){const td=document.createElement("td");td.textContent=v;tr.append(td)}$("sources").append(tr)}
$("claim").addEventListener("submit",e=>{e.preventDefault();const r=verify(Object.fromEntries(new FormData(e.target)));$("result").textContent=(r.accepted?"ACCEPTED":"REJECTED")+" · "+r.reason});
$("run").addEventListener("click",()=>{const r=benchmark();$("scores").textContent=r.correct+" / "+r.cases+" correct · "+(r.accuracy*100).toFixed(1)+"% (synthetic)"});
let traceRequest=0;
for (const [id,path] of [["trace-correct","episode_trace.json"],["trace-incorrect","incorrect_trace.json"]]) {
  $(id).addEventListener("click",async()=>{
    const request=++traceRequest;
    $("trace-summary").textContent="Loading recorded episode…";
    $("trace-details").textContent="";
    try {
      const response=await fetch(path,{cache:"no-store"});
      if(!response.ok)throw Error("Recorded trace unavailable");
      const report=await response.json();
      if(request!==traceRequest)return;
      $("trace-summary").textContent="JSON format: "+(report.evaluation.sdk_json_pass?"PASS":"FAIL")+" · Task correctness: "+(report.evaluation.task_correct?"PASS":"FAIL")+" · Reward: "+report.evaluation.reward+" · Hosted: UNVERIFIED";
      $("trace-details").textContent=JSON.stringify(report,null,2);
    } catch(error) {if(request===traceRequest)$("trace-summary").textContent=error.message;}
  });
}

