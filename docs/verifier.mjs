export const DATA = Object.freeze({S1:Object.freeze({metric:"availability",value:"97.2",unit:"%"}),S2:Object.freeze({metric:"downtime",value:"12",unit:"h"}),S3:Object.freeze({metric:"cost",value:"2500",unit:"AED"})});
function canonical(s) {
  if(typeof s !== "string" || s.length > 80) return null;
  const m=s.replace(/^[ \t\r\n]+|[ \t\r\n]+$/g,"").match(/^([+-]?)(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/);
  if(!m || !(m[2] || m[3])) return null;
  let digits=(m[2]+(m[3]||"")).replace(/^0+/,"");
  const exp=Number(m[4]||0);
  if(!Number.isSafeInteger(exp)||Math.abs(exp)>1000) return null;
  if(!digits) return "0";
  let scale=exp-(m[3]||"").length;
  while(digits.endsWith("0")) {digits=digits.slice(0,-1);scale++}
  return (m[1]==="-"?"-":"")+digits+"e"+scale;
}
export function verify(c) {
  if(!c || typeof c!=="object" || Array.isArray(c) || Object.keys(c).sort().join(",")!=="metric,source,unit,value" || Object.values(c).some(v=>typeof v!=="string"))return {accepted:false,reason:"invalid_schema"};
  if(!Object.hasOwn(DATA,c.source))return {accepted:false,reason:"unknown_source"};
  const row=DATA[c.source];
  if(row.metric!==c.metric||row.unit!==c.unit)return {accepted:false,reason:"metric_or_unit_mismatch"};
  const value=canonical(c.value), expected=canonical(row.value);
  const accepted=value!==null && expected!==null && value===expected;
  return {accepted,reason:accepted?"supported":"value_mismatch"};
}
export function benchmark() {
  let correct=0;
  const keys=Object.keys(DATA);
  for(let i=0;i<100;i++){
    const source=keys[i%3], c={source,...DATA[source]}, expected=i%5===0;
    if(!expected) switch(i%5){case 1:c.source="UNKNOWN";break;case 2:c.metric="incorrect";break;case 3:c.unit="invalid";break;case 4:c.value="NaN";break}
    correct+=Number(verify(c).accepted===expected);
  }
  return {cases:100,correct,accuracy:correct/100,synthetic:true};
}
