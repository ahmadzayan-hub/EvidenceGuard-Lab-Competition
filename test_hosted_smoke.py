import os
import subprocess
import sys
import tempfile
import json
import unittest
class TelemetryTests(unittest.TestCase):
    def test_missing_credentials_is_blocked(self):
        env={k:v for k,v in os.environ.items() if k not in ("FI_API_KEY","FI_SECRET_KEY")}
        p=subprocess.run([sys.executable,"hosted_smoke.py","--hosted"],env=env,text=True,capture_output=True)
        self.assertEqual(p.returncode,2);self.assertEqual(json.loads(p.stdout)["status"],"blocked_missing_credentials")
    def test_unexpected_endpoint_is_blocked(self):
        env={**os.environ,"FI_API_KEY":"synthetic-test","FI_SECRET_KEY":"synthetic-test","FI_TRACES_URL":"https://example.invalid"}
        p=subprocess.run([sys.executable,"hosted_smoke.py","--hosted"],env=env,text=True,capture_output=True)
        self.assertEqual(p.returncode,2);self.assertEqual(json.loads(p.stdout)["status"],"blocked_endpoint_override")
    def test_local_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            env={**os.environ,"AGENT_LEARNING_HOME":d,"AGENT_LEARNING_TELEMETRY":"on","FI_API_KEY":"synthetic-test","FI_SECRET_KEY":"synthetic-test"}
            p=subprocess.run([sys.executable,"hosted_smoke.py"],env=env,text=True,capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr)
            r=json.loads(p.stdout)
            self.assertEqual(r["status"],"local")
            self.assertTrue(r["correct"]);self.assertTrue(r["ledger_recorded"])
            self.assertFalse(r["sdk_export_accepted"]);self.assertFalse(r["cloud_verified"])
