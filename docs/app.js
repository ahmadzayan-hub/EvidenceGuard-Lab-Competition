import {DATA,verify,benchmark} from "./verifier.mjs";
const $=id=>document.getElementById(id);
for(const [key,r] of Object.entries(DATA)){const tr=document.createElement("tr");for(const v of [key,r.metric,r.value+" "+r.unit]){const td=document.createElement("td");td.textContent=v;tr.append(td)}$("sources").append(tr)}
$("claim").addEventListener("submit",e=>{e.preventDefault();const r=verify(Object.fromEntries(new FormData(e.target)));$("result").textContent=(r.accepted?"ACCEPTED":"REJECTED")+" · "+r.reason});
$("run").addEventListener("click",()=>{const r=benchmark();$("scores").textContent=r.correct+" / "+r.cases+" correct · "+(r.accuracy*100).toFixed(1)+"% (synthetic)"});
