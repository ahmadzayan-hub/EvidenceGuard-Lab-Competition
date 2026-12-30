"""Run a reproducible demonstration using the actual SDK environment."""
import json,random
from rl_lab import Lab,Policy,LEVELS,features
p=Policy();e=Lab();r=random.Random(901)
for i in range(900):p.episode(e,i,LEVELS[i%3],r,True)
out=[]
for seed,level in [(100000,"easy"),(100002,"hard")]:
    c=e.reset(seed=seed,level=level).state["claim"]
    l=e.handle_tool_call({"name":"lookup","arguments":{"source":c["source"]}}).result
    action=p.choose(features(c,l["record"]),r)
    s=e.handle_tool_call({"name":"submit","arguments":{"accepted":action,"receipt":l["receipt"]}}).result
    out.append({"difficulty":level,"claim":c,"retrieved_evidence":l["record"],"policy_decision":"ACCEPT" if action else "REJECT","reward":s["reward"],"alk_json_pass":s["sdk_json_pass"]})
e.reset(seed=100002,level="hard")
bad=e.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipt":"forged"}})
out.append({"difficulty":"hard","attempt":"submit without evidence receipt","success":bad.success,"reward":e.finish(),"result":bad.result})
print(json.dumps(out,indent=2))
