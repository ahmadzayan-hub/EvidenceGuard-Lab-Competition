"""Emit one synthetic ALK episode with actual SDK telemetry.

Default local mode cannot upload anything. --hosted is an explicit opt-in
requiring a Future AGI API/secret pair from the user's environment.
"""
import argparse
import json
import os
import random
from urllib.parse import urlsplit

def hosted_config_error():
    if not all(os.environ.get(k,"").strip() for k in ("FI_API_KEY","FI_SECRET_KEY")):
        return "blocked_missing_credentials"
    for name in ("FI_BASE_URL","FI_TRACES_URL","FUTURE_AGI_API_URL","AGENT_LEARNING_API_URL","BASE_URL","FI_GRPC_URL","OTEL_EXPORTER_OTLP_ENDPOINT","OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        if os.environ.get(name):
            try:
                u=urlsplit(os.environ[name])
                if u.scheme!="https" or u.hostname!="api.futureagi.com" or u.username or u.password:
                    return "blocked_endpoint_override"
            except ValueError:
                return "blocked_endpoint_override"
    return None

def run(hosted=False):
    if hosted:
        error=hosted_config_error()
        if error:
            return {"status":error,"cloud_verified":False}
    os.environ["AGENT_LEARNING_SYNC"]="auto" if hosted else "local"
    from fi.alk.telemetry import run_telemetry
    from sequential_lab import SequentialLab, train_policy
    env=SequentialLab();policy=train_policy()
    with run_telemetry(kind="evals",name="EvidenceGuard synthetic smoke",world="evidenceguard_sequential_v1",project_name="EvidenceGuard-Lab-Competition") as recorder:
        reward=policy.episode(env,seed=994321,case_index=2,rng=random.Random(43))
        for idx,entry in enumerate(env.log):
            result=entry["result"]
            # Only bounded event metadata is exported, never source records,
            # receipt strings, credentials, user data or local filesystem paths.
            recorder.add_child("evidenceguard.tool",{"index":idx,"action":entry["action"],"success":bool(entry["success"]),"step_reward":result.get("step_reward",0)})
        recorder.set_metrics(synthetic=True,correct=bool(env.correct),lookups=len(env.receipts),reward=reward)
        recorder.set_verdict("pass" if env.correct else "fail")
    summary=recorder.summary
    # Local SDK status and receipt are not proof of dashboard visibility.
    out={"status":summary.status,"cloud_verified":False,"sdk_export_accepted":summary.status=="synced",
         "correct":env.correct,"lookups":len(env.receipts),"reward":reward,"ledger_recorded":bool(summary.run_id)}
    if hosted and summary.status=="synced":
        out["trace_id"]=summary.trace_id
        out["dashboard_url"]=summary.dashboard_url
    return out

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--hosted",action="store_true");args=parser.parse_args()
    result=run(args.hosted);print(json.dumps(result,indent=2))
    if args.hosted and not result.get("sdk_export_accepted"): raise SystemExit(2)
    if not args.hosted and not result.get("correct"): raise SystemExit(1)
