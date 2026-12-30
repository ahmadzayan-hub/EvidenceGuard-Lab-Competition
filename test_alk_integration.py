import unittest
try:
    from alk_adapter import EvidenceEnvironment,evaluate
except ImportError:
    EvidenceEnvironment=None
@unittest.skipIf(EvidenceEnvironment is None,"ALK not installed")
class SDKTests(unittest.TestCase):
    def test_actual_sdk(self):
        self.assertTrue(evaluate("is_json",output='{"accepted":true}').passed)
        self.assertFalse(evaluate("is_json",output="not json").passed)
    def test_reward(self):
        env=EvidenceEnvironment();env.reset(seed=3)
        result=env.handle_tool_call({"name":"submit_decision","arguments":{"accepted":env.expected}})
        self.assertEqual(result.result["reward"],1)
        self.assertFalse(env.handle_tool_call({"name":"submit_decision","arguments":{"accepted":env.expected}}).success)
    def test_wrong_decision(self):
        env=EvidenceEnvironment();env.reset(seed=3)
        result=env.handle_tool_call({"name":"submit_decision","arguments":{"accepted":not env.expected}})
        self.assertEqual(result.result["reward"],-1)
