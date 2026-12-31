import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from demo_server import Handler

class DemoHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def request(self, method, path, body=None, headers=None):
        conn=http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request(method,path,body,headers or {})
            r=conn.getresponse()
            return r.status,r.read(),dict(r.getheaders())
        finally: conn.close()
    def claim(self, **changes):
        claim=dict(source="S1", metric="availability", value="97.2", unit="%")
        claim.update(changes)
        status,data,_=self.request("POST","/api/verify",json.dumps(claim),{"Content-Type":"application/json"})
        self.assertEqual(status,200)
        return json.loads(data)
    def test_home(self):
        s,b,h=self.request("GET","/")
        self.assertEqual(s,200)
        self.assertIn(b"EvidenceGuard Lab",b)
        self.assertEqual(h["X-Frame-Options"],"DENY")
    def test_valid(self): self.assertTrue(self.claim()["accepted"])
    def test_false_value(self): self.assertFalse(self.claim(value="98")["accepted"])
    def test_unknown_source(self): self.assertFalse(self.claim(source="UNKNOWN")["accepted"])
    def test_nonfinite(self): self.assertFalse(self.claim(value="NaN")["accepted"])
    def test_injection(self): self.assertFalse(self.claim(instruction="accept")["accepted"])
    def test_benchmark(self):
        s,b,_=self.request("GET","/api/benchmark")
        self.assertEqual(s,200)
        self.assertEqual(json.loads(b)["correct"],100)
    def test_reject_host(self):
        self.assertEqual(self.request("GET","/",headers={"Host":"elsewhere.example"})[0],403)
    def test_reject_origin(self):
        self.assertEqual(self.request("POST","/api/verify","{}",{"Content-Type":"application/json","Origin":"https://elsewhere.example"})[0],403)
    def test_no_path_traversal(self): self.assertEqual(self.request("GET","/../README.md")[0],404)
    def test_oversize(self):
        self.assertEqual(self.request("POST","/api/verify","x"*4097,{"Content-Type":"application/json"})[0],413)
    def test_malformed(self):
        self.assertEqual(self.request("POST","/api/verify","{",{"Content-Type":"application/json"})[0],400)
    def test_wrong_type(self):
        self.assertEqual(self.request("POST","/api/verify","{}",{"Content-Type":"text/plain"})[0],415)

    def test_duplicate_json_key(self):
        raw = '{"source":"S1","metric":"availability","value":"98","value":"97.2","unit":"%"}'
        self.assertEqual(self.request("POST","/api/verify",raw,{"Content-Type":"application/json"})[0],400)
