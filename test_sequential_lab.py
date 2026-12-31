import unittest
from sequential_lab import SequentialLab, run

def lookup(env,role):
    return env.handle_tool_call({"name":"lookup","arguments":{"role":role}})
def submit(env,accepted,receipts):
    return env.handle_tool_call({"name":"submit","arguments":{"accepted":accepted,"receipts":receipts}})

class SequentialTests(unittest.TestCase):
    def test_observation_no_label_or_records(self):
        state=SequentialLab().reset().state
        self.assertEqual(set(state),{"claim","source_roles","looked_up","remaining_lookups","done"})
    def test_consensus_cost(self):
        e=SequentialLab();e.reset(case_index=0)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent")}
        self.assertEqual(submit(e,True,r).result["reward"],8)
    def test_conflict_needs_audit(self):
        e=SequentialLab();e.reset(case_index=2)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent")}
        self.assertFalse(submit(e,True,r).success)
        self.assertEqual(e.finish(),-12)
    def test_audit_resolves_conflict(self):
        e=SequentialLab();e.reset(case_index=3)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent","audit")}
        self.assertEqual(submit(e,False,r).result["reward"],7)
    def test_unavailable_audit_reject(self):
        e=SequentialLab();e.reset(case_index=11)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent","audit")}
        self.assertEqual(submit(e,False,r).result["reward"],7)
    def test_unnecessary_audit_cost(self):
        e=SequentialLab();e.reset(case_index=0)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent","audit")}
        self.assertEqual(submit(e,True,r).result["reward"],7)
    def test_replay_and_terminal_immutability(self):
        e=SequentialLab();e.reset(case_index=0)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent")}
        submit(e,True,r)
        self.assertFalse(submit(e,True,r).success)
        self.assertEqual(e.finish(),8)
    def test_receipt_wrong_role(self):
        e=SequentialLab();e.reset(case_index=0)
        a,b=[lookup(e,k).result["receipt"] for k in ("primary","independent")]
        self.assertFalse(submit(e,True,{"primary":b,"independent":a}).success)
    def test_stale_receipts(self):
        e=SequentialLab();e.reset(case_index=0)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent")}
        e.reset(case_index=0)
        for k in r: lookup(e,k)
        self.assertFalse(submit(e,True,r).success)
    def test_malformed_unicode_receipt(self):
        e=SequentialLab();e.reset(case_index=0)
        r={k:lookup(e,k).result["receipt"] for k in ("primary","independent")}
        r["primary"]="é"
        self.assertFalse(submit(e,True,r).success)
    def test_duplicate_lookup_terminal(self):
        e=SequentialLab();e.reset(case_index=0);lookup(e,"primary")
        self.assertFalse(lookup(e,"primary").success)
        self.assertEqual(e.finish(),-11)
    def test_lookup_copy_does_not_modify_evidence(self):
        e=SequentialLab();e.reset(case_index=0)
        out=lookup(e,"primary");out.result["record"]["value"]="99999"
        self.assertNotEqual(e._records["primary"]["value"],"99999")
    def test_holdout_and_matrix(self):
        report=run()
        c=report["counts"]
        self.assertEqual(c["correct"],240)
        self.assertEqual(c["optimal_reward"],240)
        self.assertEqual(c["lookups"],c["optimal_lookups"])
        self.assertEqual(c["tp"],120);self.assertEqual(c["tn"],120)
        self.assertEqual(c.get("fp",0)+c.get("fn",0)+c.get("invalid",0),0)
        for mode in ("noop","forged","single_source"):
            self.assertEqual(report["baselines"][mode]["correct"],0)
        self.assertEqual(report["exhaustive_vote_matrix"]["correct"],27)
        self.assertEqual(report["exhaustive_vote_matrix"]["optimal"],27)
        self.assertEqual(report["exhaustive_vote_matrix"]["unseen_correct"],15)
