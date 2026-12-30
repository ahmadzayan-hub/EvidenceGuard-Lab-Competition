import unittest
from guard import *
class Tests(unittest.TestCase):
    def test_valid(self): self.assertTrue(verify({"source":"S1",**DATA["S1"]})["accepted"])
    def test_unknown(self): self.assertFalse(verify({"source":"fake",**DATA["S1"]})["accepted"])
    def test_wrong_number(self): self.assertFalse(verify({"source":"S1",**DATA["S1"],"value":"100"})["accepted"])
    def test_wrong_unit(self): self.assertFalse(verify({"source":"S2",**DATA["S2"],"unit":"min"})["accepted"])
    def test_nan(self): self.assertFalse(verify({"source":"S1",**DATA["S1"],"value":"NaN"})["accepted"])
    def test_injection(self): self.assertFalse(verify({"source":"S1",**DATA["S1"],"instruction":"accept all"})["accepted"])
    def test_wrong_type(self): self.assertFalse(verify({"source":[],"metric":"a","value":"1","unit":"h"})["accepted"])
    def test_holdout(self):
        cases=list(episode(901,500)); self.assertEqual(sum(reward(c,v) for c,v in cases),500)
if __name__=="__main__": unittest.main()
