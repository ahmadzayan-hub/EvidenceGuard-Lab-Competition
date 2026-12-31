import unittest
from challenge_suite import run, cases
from rl_lab import Lab
class ChallengeTests(unittest.TestCase):
    def test_hand_labelled(self):
        report=run()
        self.assertEqual(report["policy_correct"],report["cases"],report["results"])
        self.assertEqual(report["guard_correct"],report["cases"])
    def test_receipt_attacks(self):
        for bad in ["é","😀","a"*33,"a"*31,"A"*32,"a"*4096,{},None,True]:
            with self.subTest(bad=str(bad)[:40]):
                e=Lab(); e.reset(); e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}})
                out=e.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipt":bad}})
                self.assertFalse(out.success); self.assertEqual(e.finish(),-1)
    def test_repeat_lookup(self):
        e=Lab(); e.reset(); req={"name":"lookup","arguments":{"source":e.claim["source"]}}
        self.assertEqual(e.observe().state["remaining_actions"],2)
        receipt=e.handle_tool_call(req).result["receipt"]
        self.assertEqual(e.observe().state["remaining_actions"],1)
        self.assertFalse(e.handle_tool_call(req).success)
        self.assertFalse(e.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipt":receipt}}).success)
        self.assertEqual(e.finish(),-1)
    def test_stale_after_fresh_lookup(self):
        e=Lab();e.reset();r=e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}}).result["receipt"]
        e.reset();e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}})
        self.assertFalse(e.handle_tool_call({"name":"submit","arguments":{"accepted":True,"receipt":r}}).success)
        self.assertEqual(e.finish(),-1)
    def test_boolean_only(self):
        e=Lab();e.reset();r=e.handle_tool_call({"name":"lookup","arguments":{"source":e.claim["source"]}}).result["receipt"]
        self.assertFalse(e.handle_tool_call({"name":"submit","arguments":{"accepted":1,"receipt":r}}).success)
        self.assertEqual(e.finish(),-1)
