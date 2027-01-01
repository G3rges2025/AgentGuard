"""Optional local Qwen interface. Only the bundled UI and two API paths are served."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from threading import Lock
import webbrowser

from console_engine import LocalEngine, probe

ROOT = Path(__file__).resolve().parent
FILES = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/web/style.css": ("web/style.css", "text/css"),
    "/web/mark.svg": ("web/mark.svg", "image/svg+xml"),
    **{f"/web/{name}.js": (f"web/{name}.js", "text/javascript")
       for name in ("training", "portable", "archive", "batch", "app")},
}
MAX_BODY = 12_288


def single_ticket(pairs):
    if len(pairs) != 1 or pairs[0][0] != "ticket":
        raise ValueError("Expected one ticket.")
    return dict(pairs)


class ConsoleServer(ThreadingHTTPServer):
    def __init__(self, engine, port=0):
        super().__init__(("127.0.0.1", port), ConsoleHandler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host
        self.engine = engine
        self.token = secrets.token_hex(24)
        self.busy = Lock()

    def handle_error(self, request, client_address):
        # Connections may close while a ticket is processing. Never log payloads.
        pass


class ConsoleHandler(BaseHTTPRequestHandler):
    server_version = "AgentGuard"
    sys_version = ""
    timeout = 12

    def log_message(self, *args):
        pass

    def reply(self, status, obj, content="application/json"):
        payload = obj if isinstance(obj, bytes) else json.dumps(obj, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; "
                         "style-src 'self'; img-src 'self'; connect-src 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def valid_source(self, post=False):
        origins = self.headers.get_all("Origin", [])
        return (self.headers.get_all("Host") == [self.server.host]
                and ((not post and not origins) or origins == [self.server.origin])
                and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"))

    def do_GET(self):
        if not self.valid_source():
            return self.reply(403, {"error": "Use the local console URL."})
        if self.path == "/api/status":
            engine = self.server.engine
            return self.reply(200, {"qwen": engine is not None, "token": self.server.token,
                                    "model": getattr(engine, "version", "v2") if engine else None})
        if self.path not in FILES:
            return self.reply(404, {"error": "Unknown resource."})
        name, kind = FILES[self.path]
        return self.reply(200, (ROOT / name).read_bytes(), kind)

    def do_POST(self):
        if self.path != "/api/analyze":
            return self.reply(404, {"error": "Unknown resource."})
        if (not self.valid_source(post=True)
                or self.headers.get_all("X-AgentGuard") != [self.server.token]):
            return self.reply(403, {"error": "Refresh the local console."})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Expected JSON."})
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 6
                or not 0 < int(lengths[0]) <= MAX_BODY):
            return self.reply(413, {"error": "Invalid request length."})
        try:
            body = json.loads(self.rfile.read(int(lengths[0])).decode("utf-8"),
                              object_pairs_hook=single_ticket)
            if not isinstance(body, dict) or set(body) != {"ticket"}:
                raise ValueError()
            text = body["ticket"]
            if (not isinstance(text, str) or not text.strip() or "\0" in text
                    or len(text.encode("utf-16-le")) > 2000):
                raise ValueError()
        except (ValueError, RecursionError, OSError):
            return self.reply(400, {"error": "Enter 1 to 1,000 characters of fictional ticket text."})
        if self.server.engine is None:
            return self.reply(503, {"error": "Qwen is unavailable. Check the local model folder."})
        if not self.server.busy.acquire(blocking=False):
            return self.reply(409, {"error": "Another analysis is running. Try again when it finishes."})
        try:
            result = self.server.engine.analyze(text.strip())
        except Exception:
            return self.reply(503, {"error": "Analysis stopped. Check the model files and Python environment."})
        finally:
            self.server.busy.release()
        return self.reply(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=ROOT / ".local", help="Existing model folder")
    parser.add_argument("--port", type=int, default=0, help="Local port, default chooses a free port")
    parser.add_argument("--open", action="store_true", help="Open the default browser")
    parser.add_argument("--engine", choices=("v2", "v3"), default="v3")
    parser.add_argument("--backend", choices=("auto", "cpu", "hybrid"), default="auto",
                        help="V3 dense projections. Auto checks CPU agreement before GPU use.")
    parser.add_argument("--prepare-only", action="store_true", help="Verify and initialize v3, then stop")
    args = parser.parse_args()
    from nextguard.runtime import AgentGuard
    engine = None
    if probe(args.local):
        engine = LocalEngine(args.local) if args.engine == "v2" else AgentGuard(args.local, args.backend)
    if args.prepare_only:
        if not isinstance(engine, AgentGuard):
            parser.error("V3 preparation requires the original local files and Python environment.")
        try:
            engine.prepare()
            print("Ready:", engine.offload.driver.name + " + CPU" if engine.offload else "CPU")
        finally:
            engine.close()
        return
    with ConsoleServer(engine, args.port) as server:
        print("Qwen files detected. Model integrity checked on first use." if engine else
              "Browser classifier only. Supply the existing Python environment and --local folder for Qwen.")
        print(f"AgentGuard  {server.origin}/   |   Press Ctrl+C to stop.", flush=True)
        if args.open:
            webbrowser.open(server.origin + "/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if isinstance(engine, AgentGuard):
                engine.close()


if __name__ == "__main__":
    main()
