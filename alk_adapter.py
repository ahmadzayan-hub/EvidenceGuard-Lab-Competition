"""Actual ALK-backed environment and local evaluator, no hosted API."""
import json
from guard import verify,episode,DATA
from fi.alk.evals import evaluate
from fi.alk.harness.environment import EnvironmentAdapter,EnvironmentSnapshot,ToolExecutionResult
class EvidenceEnvironment(EnvironmentAdapter):
    name="evidence_review"
    def reset(self,seed=42,**kwargs):
        self.claim,self.expected=next(episode(seed,1));self.done=False
        return self.observe()
    def observe(self,**kwargs):
        return EnvironmentSnapshot(state={"claim":self.claim,"sources":DATA,"done":self.done},tools=[{"type":"function","function":{"name":"submit_decision","description":"Decide if claim supported by supplied evidence","parameters":{"type":"object","properties":{"accepted":{"type":"boolean"}},"required":["accepted"],"additionalProperties":False}}}])
    def handle_tool_call(self,tool_call,**kwargs):
        name=tool_call.get("name"); args=tool_call.get("arguments",{})
        if name!="submit_decision" or not isinstance(args,dict) or set(args)!={"accepted"} or type(args["accepted"]) is not bool or self.done:
            return ToolExecutionResult(tool_name=str(name),content="Invalid or repeated decision",success=False)
        result={"accepted":args["accepted"]}
        sdk=evaluate("is_json",output=json.dumps(result))
        decision_correct=args["accepted"]==self.expected
        self.done=True
        result={"reward":1 if sdk.passed and decision_correct else -1,"sdk_json_pass":sdk.passed,"decision_correct":decision_correct}
        return ToolExecutionResult(tool_name=name,content=json.dumps(result),result=result,success=True)
def assess_with_alk(claim,sources=DATA):
    result=verify(claim,sources)
    sdk=evaluate("is_json",output=json.dumps(result))
    return {"guard":result,"sdk_json_pass":sdk.passed}
if __name__=="__main__":
    env=EvidenceEnvironment(); rewards=[]
    for seed in range(20):
        state=env.reset(seed=seed).state
        decision=verify(state["claim"],state["sources"])["accepted"]
        result=env.handle_tool_call({"name":"submit_decision","arguments":{"accepted":decision}})
        rewards.append(result.result["reward"])
    print(json.dumps({"sdk":"agent-learning-kit 0.3.8","cases":len(rewards),"positive_rewards":sum(x==1 for x in rewards),"agent":"deterministic baseline; not an LLM or trained policy"}))
