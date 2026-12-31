"""Local-only, dependency-free interactive demonstration of the claim verifier."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from guard import DATA, benchmark, verify

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def send_payload(self, status, body, content_type="application/json"):
        if content_type == "application/json":
            body = json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)
    def allowed(self):
        port = self.server.server_port
        if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            self.send_payload(403, {"error":"invalid_host"})
            return False
        return True
    def do_GET(self):
        if not self.allowed(): return
        if self.path == "/":
            self.send_payload(200, Path(__file__).with_name("demo.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/benchmark":
            self.send_payload(200, benchmark())
        elif self.path == "/api/sources":
            self.send_payload(200, DATA)
        else:
            self.send_payload(404, {"error":"not_found"})
    def do_POST(self):
        if not self.allowed(): return
        if self.path != "/api/verify":
            return self.send_payload(404, {"error":"not_found"})
        if self.headers.get("Origin") not in {None, f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}:
            return self.send_payload(403, {"error":"invalid_origin"})
        if self.headers.get_content_type() != "application/json":
            return self.send_payload(415, {"error":"expected_json"})
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.send_payload(400, {"error":"invalid_length"})
        if not 0 < size <= 4096:
            return self.send_payload(413, {"error":"invalid_length"})
        try:
            claim = json.loads(self.rfile.read(size), object_pairs_hook=unique_object)
        except (ValueError, UnicodeError, RecursionError):
            return self.send_payload(400, {"error":"invalid_json"})
        self.send_payload(200, verify(claim))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"EvidenceGuard demo: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()

if __name__ == "__main__":
    main()
