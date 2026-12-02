"""Local HTTP adapter. All lab state stays on the asyncio loop."""
import asyncio
import concurrent.futures
import hmac
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from protocol.capture import capture

ASSETS = Path(__file__).resolve().parents[1] / "dashboard"
STATIC = {"/": ("index.html", "text/html"), "/ui.js": ("ui.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


def serve(lab, port: int):
    loop = asyncio.get_running_loop()
    key = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, body, mime="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src-attr 'unsafe-inline'; img-src 'self' data:; media-src data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def handle_api(self, post):
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer "+key):
                self.reply(403, b'{"error":"Open the terminal link"}')
                return
            try:
                path, _, query = self.path.partition("?")
                if post:
                    size = int(self.headers.get("Content-Length", "0"))
                    if size < 1 or size > 4096 or path != "/control":
                        raise ValueError("Invalid control request")
                    data = json.loads(self.rfile.read(size))
                    if not isinstance(data, dict):
                        raise ValueError("Invalid controls")
                    job = lab.control(data)
                elif path in ("/state", "/export", "/pcap"):
                    after = int(query.removeprefix("after=") or "0")
                    job = lab.snapshot(after, path != "/state")
                else:
                    self.reply(404, b"{}")
                    return
                value = asyncio.run_coroutine_threadsafe(job, loop).result(timeout=10)
                if path == "/pcap":
                    self.reply(200, capture(value["events"]), "application/vnd.tcpdump.pcap")
                    return
                self.reply(200, json.dumps(value).encode())
            except (ValueError, TypeError, KeyError, concurrent.futures.TimeoutError) as exc:
                self.reply(400, json.dumps({"error":str(exc)}).encode())

        def do_GET(self):
            if self.path in STATIC:
                file, mime = STATIC[self.path]
                self.reply(200, (ASSETS/file).read_bytes(), mime)
            else:
                self.handle_api(False)

        def do_POST(self):
            self.handle_api(True)

    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    Thread(target=http.serve_forever, daemon=True).start()
    return http, f"http://127.0.0.1:{http.server_port}/#{key}"

