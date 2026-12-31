"""Evidence-grounded claim verification, deterministic environment."""
import json, re, random
from decimal import Decimal, InvalidOperation
# Exact, bounded ASCII decimal grammar shared with the browser verifier.
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]+))?")
def parse_number(value):
    if not isinstance(value,str) or len(value)>80: return None
    value=value.strip(" \t\r\n")
    match=NUMBER.fullmatch(value)
    if not match or abs(int(match.group(1) or "0"))>1000: return None
    try:
        number=Decimal(value)
    except (InvalidOperation, ValueError): return None
    return number if number.is_finite() else None

def valid_evidence(row):
    """Only complete evidence records with a finite bounded numeric value are usable."""
    return (isinstance(row,dict) and set(row)=={"metric","value","unit"}
            and all(isinstance(v,str) and len(v)<=80 and bool(v.strip()) for v in row.values())
            and parse_number(row["value"]) is not None)

DATA = {"S1":{"metric":"availability","value":"97.2","unit":"%"},"S2":{"metric":"downtime","value":"12","unit":"h"},"S3":{"metric":"cost","value":"2500","unit":"AED"}}
def verify(claim, sources=DATA):
    if not isinstance(claim,dict): return {"accepted":False,"reason":"invalid_schema"}
    if set(claim)!={"source","metric","value","unit"}: return {"accepted":False,"reason":"invalid_schema"}
    if any(not isinstance(claim[k],str) for k in claim): return {"accepted":False,"reason":"invalid_schema"}
    if not isinstance(sources,dict): return {"accepted":False,"reason":"invalid_sources"}
    row=sources.get(claim["source"])
    if row is None: return {"accepted":False,"reason":"unknown_source"}
    if not valid_evidence(row): return {"accepted":False,"reason":"invalid_evidence"}
    if claim["metric"]!=row["metric"] or claim["unit"]!=row["unit"]: return {"accepted":False,"reason":"metric_or_unit_mismatch"}
    try:
        val=parse_number(claim["value"]); expected=parse_number(row["value"])
        ok=val is not None and expected is not None and val==expected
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
