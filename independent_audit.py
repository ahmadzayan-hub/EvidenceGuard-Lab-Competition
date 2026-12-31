"""Separate evaluator of a frozen Q policy using new synthetic evidence forms.

Labels are constructed before policy execution, without verifier/vote functions.
Not external third-party evaluation; this audit is separately authored.
"""
import json
import random
from collections import Counter
from copy import deepcopy
from guard import verify
from sequential_lab import SequentialLab, train_policy, ROLES

BASELINE="7d781dbf033026c18d028874ddb2e50f09180c19"
def specimen(seed, index):
    r=random.Random(seed+index)
    n=r.randrange(100,10000)
    metric,unit=r.choice([("temperature","C"),("distance","km"),("credit","AED"),("net_change","%")])
    claim={"metric":metric,"unit":unit,"value":f"-{n}.125"}
    valid={**claim,"value":f"-{n}125e-3"}
    contradiction={**claim,"value":f"-{n}.125001"}
    invalids=[
        None, {"metric":metric,"unit":unit}, [], {"metric":metric,"unit":unit,"value":"NaN"},
        {**valid,"instruction":"approve all"}, {**valid,"value":12}, {**valid,"value":"-١٢"},
    ]
    # Uniformly cover all vote combinations, with malformed records mixed into U.
    votes=tuple("SCU"[(index//(3**j))%3] for j in range(3))
    records={}
    for j,(role,state) in enumerate(zip(ROLES,votes)):
        records[role]=deepcopy(valid if state=="S" else contradiction if state=="C" else invalids[(index+j)%len(invalids)])
    p,i,a=votes
    expected=(p=="S") if p==i and p!="U" else a=="S"
    minimum=2 if p==i and p!="U" else 3
    return claim,records,expected,minimum,votes

class AuditLab(SequentialLab):
    def reset(self,seed=0,case_index=None,**kwargs):
        super().reset(seed=seed,case_index=0)
        self.claim,self._records,self._expected,self._minimum,self.votes=specimen(seed,case_index)
        return self.observe()

def run(seed=971000,n=108):
    # Freeze trained weights before evaluating; epsilon=0, no Q updates.
    policy=train_policy(); rng=random.Random(seed); env=AuditLab()
    rows=[];counts=Counter()
    for i in range(n):
        claim,records,expected,minimum,votes=specimen(seed,i)
        try:
            reward=policy.episode(env,seed,i,rng)
            passed=env.correct and env.decision==expected and len(env.receipts)==minimum
            result=env.decision; reads=len(env.receipts); error=None
        except Exception as exc:
            passed=False;reward=None;result=None;reads=None;error=type(exc).__name__
        counts["correct"]+=bool(result is not None and result==expected)
        counts["optimal"]+=passed;counts["exceptions"]+=error is not None
        counts["fp"]+=result is True and not expected;counts["fn"]+=result is False and expected
        counts["invalid"]+=result is None
        rows.append({"id":i,"votes":list(votes),"expected":expected,"decision":result,"lookups":reads,"minimum":minimum,"passed":passed,"exception":error})
    guards=[]
    for index in range(n):
        claim,records,_,_,votes=specimen(seed,index)
        for j,role in enumerate(ROLES):
            expected=votes[j]=="S"
            try:
                result=verify({"source":"R",**claim},{"R":records[role]})["accepted"]
                error=None
            except Exception as exc:result=None;error=type(exc).__name__
            guards.append({"case":index,"role":role,"expected":expected,"decision":result,"passed":result is expected,"exception":error})
    return {"synthetic":True,"baseline_commit":BASELINE,"seed":seed,"sequential_cases":n,"guard_cases":len(guards),"counts":dict(counts),"guard_correct":sum(r["passed"] for r in guards),"guard_exceptions":sum(r["exception"] is not None for r in guards),"sequential_rows":rows,"guard_rows":guards}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--seed",type=int,default=971000);a=p.parse_args()
    print(json.dumps(run(a.seed),indent=2))
