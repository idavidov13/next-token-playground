#!/usr/bin/env python3
"""Next-token playground: what will a local model write next, and with what probability?

Run:  python3 server.py            then open http://127.0.0.1:8765      (another port: python3 server.py 9000)
Needs a running Ollama (localhost:11434) with at least one model. Nothing leaves the machine:
this server listens on 127.0.0.1 only and talks to Ollama on localhost only.
"""
import json, pathlib, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nexttoken as nt

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765

class H(BaseHTTPRequestHandler):
    def send(self, code, data, ctype="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        try:
            if self.path == "/":
                self.send(200, (HERE / "index.html").read_bytes(), "text/html")
            elif self.path == "/api/setup":
                self.send(200, {"models": [{"name": m, "family": nt.family(m), "think_end": nt.THINK_END.get(nt.family(m) or "", "")} for m in nt.models()],
                                "experiments": nt.experiments()})
            else:
                self.send(404, {"error": "not found"})
        except Exception as e:
            self.send(502, {"error": f"{type(e).__name__}: {e}. Is Ollama running? Try `ollama list`."})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if self.path != "/api/next":
                return self.send(404, {"error": "not found"})
            exp = next((e for e in nt.experiments() if e["id"] == body.get("experiment")), None)
            self.send(200, nt.run(body, exp))
        except Exception as e:
            self.send(502, {"error": f"{type(e).__name__}: {e}"})

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    except OSError as e:
        sys.exit(f"Port {PORT} is not free ({e.strerror}). Try another one: python3 server.py {PORT + 1}")
    print(f"next-token playground: http://127.0.0.1:{PORT}   (Ctrl+C stops it)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()
