"""Evidence-grounded claim verification, deterministic environment."""
import json, re, random
from decimal import Decimal, InvalidOperation
DATA = {"S1":{"metric":"availability","value":"97.2","unit":"%"},"S2":{"metric":"downtime","value":"12","unit":"h"},"S3":{"metric":"cost","value":"2500","unit":"AED"}}
def verify(claim, sources=DATA):
    if not isinstance(claim,dict): return {"accepted":False,"reason":"invalid_schema"}
    if set(claim)!={"source","metric","value","unit"}: return {"accepted":False,"reason":"invalid_schema"}
    if any(not isinstance(claim[k],str) for k in claim): return {"accepted":False,"reason":"invalid_schema"}
    row=sources.get(claim["source"])
    if not row: return {"accepted":False,"reason":"unknown_source"}
    if claim["metric"]!=row["metric"] or claim["unit"]!=row["unit"]: return {"accepted":False,"reason":"metric_or_unit_mismatch"}
    try:
        val=Decimal(claim["value"]); expected=Decimal(row["value"])
        ok=val.is_finite() and val==expected
    except (InvalidOperation,ValueError): ok=False
    return {"accepted":bool(ok),"reason":"supported" if ok else "value_mismatch"}
def reward(claim, expected, sources=DATA):
    result=verify(claim,sources)
    return 1 if result["accepted"]==expected else -1
def episode(seed=42,n=100):
    rng=random.Random(seed)
    for _ in range(n):
        key=rng.choice(list(DATA)); row=DATA[key]; c={"source":key,**row}; valid=rng.choice([True,False])
        if not valid:
            mutation=rng.choice(["source","metric","value","unit"])
            c[mutation]={"source":"UNKNOWN","metric":"invented","value":str(Decimal(row["value"])+1),"unit":"INVALID"}[mutation]
        yield c,valid
def benchmark():
    cases=list(episode()); good=sum(verify(c)["accepted"]==v for c,v in cases)
    return {"cases":len(cases),"correct":good,"accuracy":good/len(cases),"synthetic":True}
if __name__=="__main__": print(json.dumps(benchmark(),indent=2))
