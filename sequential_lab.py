"""Multi-step, cost-sensitive synthetic evidence reconciliation with local ALK.

The reference learner receives observations and tool results, never the hidden
scenario label. Two independent sources are mandatory; disagreements require an
authoritative audit. This is a simulated evidence rule, not real-world trust.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from copy import deepcopy
import json
import random
import re
import secrets
from fi.alk.evals import evaluate
from fi.alk.harness.environment import EnvironmentAdapter, EnvironmentSnapshot, ToolExecutionResult
from guard import parse_number, valid_evidence

ROLES = ("primary", "independent", "audit")
ACTIONS = (*ROLES, "accept", "reject")
# Explicit scenario labels and minimum required reads, independent of the learner.
# S=supports, C=contradicts, U=unavailable.
CASES = (
    ("consensus_support", ("S","S","C"), True, 2),
    ("consensus_reject", ("C","C","S"), False, 2),
    ("primary_support_audit_support", ("S","C","S"), True, 3),
    ("primary_support_audit_reject", ("S","C","C"), False, 3),
    ("cross_support_audit_support", ("C","S","S"), True, 3),
    ("cross_support_audit_reject", ("C","S","C"), False, 3),
    ("primary_missing_audit_support", ("U","S","S"), True, 3),
    ("primary_missing_audit_reject", ("U","S","C"), False, 3),
    ("cross_missing_audit_support", ("S","U","S"), True, 3),
    ("cross_missing_audit_unavailable", ("S","U","U"), False, 3),
    ("both_missing_audit_support", ("U","U","S"), True, 3),
    ("conflict_audit_missing", ("C","S","U"), False, 3),
)

def scenario(seed, case_index):
    name, votes, expected, minimum = CASES[case_index]
    rng = random.Random(seed)
    metric, unit = rng.choice((("energy","kWh"),("expense","AED"),("duration","h"),("delivery","%")))
    value = rng.randrange(10, 900)
    claim = {"metric": metric, "unit": unit, "value": str(value)}
    records = {}
    for role, vote in zip(ROLES, votes):
        if vote == "U":
            records[role] = None
        elif vote == "S":
            records[role] = {**claim, "value": rng.choice((str(value),f"{value}.00",f"{value}e0"))}
        else:
            # Contradictions can differ in metric, unit or numeric value.
            changes = rng.choice(({"metric":"unrelated"}, {"unit":"unknown"}, {"value":str(value+1)}))
            records[role] = {**claim, **changes}
    return name, claim, records, expected, minimum

def vote(claim, record):
    if not valid_evidence(record) or not valid_evidence(claim):
        return "U"
    a,b = parse_number(claim["value"]),parse_number(record["value"])
    return "S" if a is not None and b is not None and a == b and claim["metric"] == record["metric"] and claim["unit"] == record["unit"] else "C"

def tool(name, description, properties):
    return {"type":"function","function":{"name":name,"description":description,"parameters":{
        "type":"object","properties":properties,"required":list(properties),"additionalProperties":False}}}

class SequentialLab(EnvironmentAdapter):
    name = "evidenceguard_sequential_v1"

    def reset(self, seed=0, case_index=None, **kwargs):
        if case_index is None:
            case_index = random.Random(seed).randrange(len(CASES))
        self._case, self.claim, self._records, self._expected, self._minimum = scenario(seed,case_index)
        self.receipts = {}; self.done = False; self.score = 0
        self.correct = False; self.decision = None; self.log = []
        return self.observe()

    def observe(self, **kwargs):
        return EnvironmentSnapshot(state={
            "claim":dict(self.claim), "source_roles":list(ROLES),
            "looked_up":list(self.receipts), "remaining_lookups":3-len(self.receipts),
            "done":self.done,
        },tools=[
            tool("lookup","Inspect one source, costing one reward point.",{"role":{"type":"string","enum":list(ROLES)}}),
            tool("submit","Submit claim decision with all lookup receipts. Primary and independent required; if their votes disagree or either unavailable, audit required.",{
                "accepted":{"type":"boolean"}, "receipts":{"type":"object","additionalProperties":{"type":"string"}}}),
        ])

    def _result(self, name, payload, success):
        self.log.append({"action":str(name),"result":deepcopy({k:v for k,v in payload.items() if k!="receipt"}),"success":success})
        return ToolExecutionResult(tool_name=str(name),content=json.dumps(payload),result=deepcopy(payload),success=success)

    def _fail(self, name, reason):
        self.done = True
        self.score -= 10
        return self._result(name,{"error":reason,"step_reward":-10,"reward":self.score,"correct":False},False)

    def handle_tool_call(self, tool_call, **kwargs):
        if not isinstance(tool_call,dict):
            tool_call = {}
        name,args = tool_call.get("name","invalid"),tool_call.get("arguments")
        if self.done:
            return self._result(name,{"error":"closed","reward":self.score},False)
        if name == "lookup" and isinstance(args,dict) and set(args)=={"role"}:
            role = args["role"]
            if isinstance(role,str) and role in ROLES and role not in self.receipts:
                receipt=secrets.token_hex(16)
                self.receipts[role]=receipt
                self.score-=1
                record=self._records[role]
                # Malformed evidence is unavailable, not contradictory or trusted.
                return self._result(name,{"role":role,"record":deepcopy(record) if valid_evidence(record) else None,"receipt":receipt,"step_reward":-1},True)
        if name == "submit" and isinstance(args,dict) and set(args)=={"accepted","receipts"} and type(args["accepted"]) is bool and isinstance(args["receipts"],dict):
            tokens = args["receipts"]
            valid = set(tokens)==set(self.receipts) and all(
                isinstance(tokens[k],str) and re.fullmatch(r"[0-9a-f]{32}",tokens[k]) and secrets.compare_digest(tokens[k],v)
                for k,v in self.receipts.items()
            )
            if valid and {"primary","independent"}.issubset(self.receipts):
                p,i = (vote(self.claim,self._records[r]) for r in ROLES[:2])
                if (p==i and p!="U") or "audit" in self.receipts:
                    self.done=True
                    self.decision=args["accepted"]
                    sdk=evaluate("is_json",output=json.dumps({"accepted":self.decision}))
                    self.correct=bool(sdk.passed and self.decision==self._expected)
                    terminal=10 if self.correct else -10
                    self.score+=terminal
                    return self._result(name,{"correct":self.correct,"sdk_json_pass":sdk.passed,"step_reward":terminal,"reward":self.score},True)
        return self._fail(name,"invalid_or_insufficient_evidence")

    def finish(self):
        if not self.done:
            self._fail("finish","no_verified_submission")
        return self.score

def observation_state(observations):
    """Collapse equivalent conflict states without providing the label or reward."""
    p,i,a=(observations.get(r,"?") for r in ROLES)
    if p!="?" and i!="?":
        if p==i and p!="U":
            # Audit content is irrelevant in consensus; retain only whether it cost a lookup.
            return ("both",p,"?" if a=="?" else "seen")
        return ("both","conflict",a)
    # Until both mandatory sources are read, their values and the audit vote
    # cannot change the evidence requirement; keep only which reads occurred.
    return tuple("?" if x=="?" else "seen" for x in (p,i,a))

class QPolicy:
    """Q-learning over observed source votes; all five actions are available."""
    def __init__(self):
        self.q=defaultdict(lambda:[0.0]*len(ACTIONS))

    def episode(self, env, seed, case_index, rng, epsilon=0.0, train=False):
        snapshot=env.reset(seed=seed,case_index=case_index).state
        claim=snapshot["claim"]; observations={}; receipts={}
        for _ in range(4):
            state=observation_state(observations)
            values=self.q[state]
            ix=rng.randrange(len(ACTIONS)) if rng.random()<epsilon else max(range(len(ACTIONS)),key=lambda j:values[j])
            action=ACTIONS[ix]
            if action in ROLES:
                result=env.handle_tool_call({"name":"lookup","arguments":{"role":action}})
                if result.success:
                    observations[action]=vote(claim,result.result["record"])
                    receipts[action]=result.result["receipt"]
            else:
                result=env.handle_tool_call({"name":"submit","arguments":{"accepted":action=="accept","receipts":dict(receipts)}})
            next_state=observation_state(observations)
            if train:
                target=result.result["step_reward"]+(0 if env.done else .95*max(self.q[next_state]))
                values[ix]+=.18*(target-values[ix])
            if env.done:
                break
        return env.finish()

def train_policy(n=7200):
    policy=QPolicy(); rng=random.Random(337); env=SequentialLab()
    # Balance consensus and conflict during training to make unnecessary audits
    # sufficiently visible to the learner; test distribution remains unchanged.
    schedule=(0,1)*5+tuple(range(2,len(CASES)))
    for i in range(n):
        policy.episode(env,i,schedule[i%len(schedule)],rng,epsilon=max(.12,.45*(1-i/n)),train=True)
    return policy

def baseline(env,seed,index,mode):
    env.reset(seed=seed,case_index=index)
    if mode=="noop":
        return env.finish()
    if mode=="forged":
        env.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipts":{"primary":"0"*32}}})
        return env.finish()
    receipts={}; observed={}
    for role in ROLES[:1] if mode=="single_source" else ROLES:
        result=env.handle_tool_call({"name":"lookup","arguments":{"role":role}}).result
        receipts[role]=result["receipt"]; observed[role]=vote(env.claim,result["record"])
    accepted = (observed["primary"]=="S") if mode=="single_source" else (True if mode=="always_accept" else False if mode=="always_reject" else observed["primary"]=="S" if observed["primary"]==observed["independent"] and observed["primary"]!="U" else observed["audit"]=="S")
    env.handle_tool_call({"name":"submit","arguments":{"accepted":accepted,"receipts":receipts}})
    return env.finish()

# Each row provides expected outcomes for audit votes S,C,U, by primary/independent pair.
EXHAUSTIVE_LABELS = {
    ("S","S"):(True,True,True), ("C","C"):(False,False,False),
    ("S","C"):(True,False,False), ("S","U"):(True,False,False),
    ("C","S"):(True,False,False), ("C","U"):(True,False,False),
    ("U","S"):(True,False,False), ("U","C"):(True,False,False),
    ("U","U"):(True,False,False),
}

class MatrixLab(SequentialLab):
    def reset(self,seed=0,case_index=None,**kwargs):
        super().reset(seed=seed,case_index=0)
        pair=list(EXHAUSTIVE_LABELS)[case_index//3]
        audit=("S","C","U")[case_index%3]
        self._expected=EXHAUSTIVE_LABELS[pair][case_index%3]
        self._minimum=2 if pair in (("S","S"),("C","C")) else 3
        self.claim={"metric":"availability","unit":"%","value":"97.20"}
        alternatives={"S":{**self.claim,"value":"9.720e1"},
                      "C":{**self.claim,"value":"97.20001"},
                      "U":None}
        self._records={role:deepcopy(alternatives[label]) for role,label in zip(ROLES,(*pair,audit))}
        return self.observe()

def matrix_evaluation(policy):
    env=MatrixLab();rng=random.Random(118);rows=[]
    for index in range(27):
        reward=policy.episode(env,200000+index,index,rng)
        pair=list(EXHAUSTIVE_LABELS)[index//3];audit=("S","C","U")[index%3]
        rows.append({"votes":[*pair,audit],"expected":env._expected,"decision":env.decision,"correct":env.correct,"lookups":len(env.receipts),"minimum":env._minimum,"reward":reward,
                     "seen_training_template":any(votes==(*pair,audit) for _,votes,_,_ in CASES)})
    unseen=[r for r in rows if not r["seen_training_template"]]
    return {"cases":len(rows),"correct":sum(r["correct"] for r in rows),"optimal":sum(r["correct"] and r["lookups"]==r["minimum"] for r in rows),"unseen_vote_combinations":len(unseen),"unseen_correct":sum(r["correct"] for r in unseen),"rows":rows}

def run(n_train=7200,n_test=240):
    policy=train_policy(n_train); env=SequentialLab(); rng=random.Random(941)
    counts=Counter(); modes={m:Counter() for m in ("exhaustive","always_accept","always_reject","single_source","noop","forged")}
    details=defaultdict(Counter)
    for i in range(n_test):
        seed=100000+i; index=i%len(CASES)
        reward=policy.episode(env,seed,index,rng)
        name,_,expected,minimum=CASES[index]
        counts["correct"]+=env.correct;counts["reward"]+=reward
        counts["lookups"]+=len(env.receipts);counts["optimal_lookups"]+=minimum
        counts["optimal_reward"]+=env.correct and len(env.receipts)==minimum
        counts["tp" if expected and env.decision is True else "tn" if not expected and env.decision is False else "fp" if not expected and env.decision is True else "fn" if expected and env.decision is False else "invalid"]+=1
        details[name]["n"]+=1;details[name]["correct"]+=env.correct;details[name]["lookups"]+=len(env.receipts)
        for mode,c in modes.items():
            score=baseline(env,seed,index,mode)
            c["correct"]+=env.correct;c["reward"]+=score;c["lookups"]+=len(env.receipts)
    return {"synthetic":True,"sdk":"Agent Learning Kit 0.3.8 local","training_episodes":n_train,"holdout_episodes":n_test,"train_seed_range":[0,n_train-1],"holdout_seed_range":[100000,100000+n_test-1],"scenario_templates":len(CASES),"training_mix":"50% consensus / 50% conflict; holdout uniform across 12 templates","reference_policy":"tabular Q-learning; no LLM","counts":dict(counts),"baselines":{m:dict(c) for m,c in modes.items()},"case_results":{k:dict(v) for k,v in details.items()},"exhaustive_vote_matrix":matrix_evaluation(policy)}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
