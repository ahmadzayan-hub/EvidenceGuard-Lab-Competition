import unittest
from rl_lab import *
class LabTests(unittest.TestCase):
    def test_no_expected_leak(self):
        e=Lab();s=e.reset(seed=42)
        self.assertNotIn("expected",s.state);self.assertNotIn("reward",s.state);self.assertNotIn("sources",s.state)
    def test_noop_fails(self):
        e=Lab();e.reset();self.assertEqual(e.finish(),-1)
    def test_forgery_fails(self):
        e=Lab();e.reset();x=e.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipt":"forged"}})
        self.assertFalse(x.success);self.assertEqual(e.finish(),-1)
    def test_wrong_source_fails(self):
        e=Lab();e.reset();x=e.handle_tool_call({"name":"lookup","arguments":{"source":"extraneous"}})
        self.assertFalse(x.success);self.assertEqual(e.finish(),-1)
    def test_wrong_decision_fails(self):
        e=Lab();e.reset();r=e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}}).result["receipt"]
        x=e.handle_tool_call({"name":"submit","arguments":{"accepted":not e._expected,"receipt":r}})
        self.assertEqual(x.result["reward"],-1)
    def test_replay_fails(self):
        e=Lab();e.reset();r=e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}}).result["receipt"]
        e.handle_tool_call({"name":"submit","arguments":{"accepted":e._expected,"receipt":r}})
        self.assertFalse(e.handle_tool_call({"name":"submit","arguments":{"accepted":e._expected,"receipt":r}}).success)
    def test_receipt_scoped(self):
        e=Lab();e.reset();r=e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}}).result["receipt"]
        e.reset();self.assertFalse(e.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipt":r}}).success)
    def test_heldout(self):
        x=run(900,180)
        for l in LEVELS:
            row=x["results"][l]
            self.assertEqual(row["good_pass"],row["n"])
            self.assertEqual(row["noop_pass"],0);self.assertEqual(row["cheat_pass"],0)
            self.assertLess(row["always_accept_pass"],row["n"]);self.assertLess(row["always_reject_pass"],row["n"])
if __name__=="__main__":unittest.main()
