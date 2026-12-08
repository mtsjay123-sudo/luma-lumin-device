"""The website served from its own folder, with vercel.json's rewrites, for filming. No API behind it."""
import json, sys, http.server, socketserver, os, re
root, port = sys.argv[1], int(sys.argv[2])
os.chdir(root)
rewrites = {r["source"]: r["destination"] for r in json.load(open("vercel.json")).get("rewrites", []) if "(" not in r["source"] and ":" not in r["source"]}
class H(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0].split("#")[0]
        if path in rewrites: self.path = rewrites[path] + self.path[len(path):]
        elif path.startswith("/api/"):
            self.send_response(404); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b"{}"); return
        elif "." not in path.rsplit("/", 1)[-1] and os.path.exists(path.strip("/") + ".html"): self.path = path + ".html"
        return super().do_GET()
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
with socketserver.ThreadingTCPServer(("127.0.0.1", port), H) as s:
    print("serving", port, flush=True); s.serve_forever()
