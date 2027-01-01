"""Local ticket console with optional Qwen inference and opt-in demo sharing."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from threading import Lock
import webbrowser

import demo_sync
from console_engine import LocalEngine, probe

ROOT = Path(__file__).resolve().parent
FILES = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/web/style.css": ("web/style.css", "text/css"),
    "/web/mark.svg": ("web/mark.svg", "image/svg+xml"),
    **{f"/web/{name}.js": (f"web/{name}.js", "text/javascript")
       for name in ("training", "portable", "archive", "batch", "presenter", "app")},
}
MAX_BODY = 12_288


def single_ticket(pairs):
    if len(pairs) != 1 or pairs[0][0] != "ticket":
        raise ValueError("Expected one ticket.")
    return dict(pairs)


class ConsoleServer(ThreadingHTTPServer):
    def __init__(self, engine, port=0, *, team=False):
        super().__init__(("127.0.0.1", port), ConsoleHandler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host
        self.engine = engine
        self.token = secrets.token_hex(24)
        self.busy = Lock()
        self.team = team
        self.demo_busy = Lock()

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
                and self.headers.get_all("Sec-Fetch-Site", []) in ([], ["none"], ["same-origin"]))

    def demo(self, update=None):
        if not self.server.demo_busy.acquire(blocking=False):
            return self.reply(409, {"error": "Demo sync is busy. Refresh shortly."})
        try:
            state = demo_sync.read() if update is None else demo_sync.write(**update)
        except demo_sync.Conflict:
            return self.reply(409, {"error": "The shared example changed. Refresh before sharing."})
        except Exception:
            return self.reply(503, {"error": "Demo unavailable. Check GitHub CLI sign-in and private access."})
        finally:
            self.server.demo_busy.release()
        return self.reply(200, state)

    def do_GET(self):
        if not self.valid_source():
            return self.reply(403, {"error": "Use the local console URL."})
        if self.path == "/api/status":
            engine = self.server.engine
            return self.reply(200, {"qwen": engine is not None, "token": self.server.token,
                                    "team": self.server.team,
                                    "model": getattr(engine, "version", "v2") if engine else None})
        if self.path == "/api/demo" and self.server.team:
            if self.headers.get_all("X-AgentGuard") != [self.server.token]:
                return self.reply(403, {"error": "Refresh the local console."})
            if "Transfer-Encoding" in self.headers or self.headers.get_all("Content-Length", []) not in ([], ["0"]):
                return self.reply(413, {"error": "Expected an empty request."})
            return self.demo()
        if self.path not in FILES:
            return self.reply(404, {"error": "Unknown resource."})
        name, kind = FILES[self.path]
        return self.reply(200, (ROOT / name).read_bytes(), kind)

    def do_POST(self):
        sharing = self.path == "/api/demo" and self.server.team
        if self.path != "/api/analyze" and not sharing:
            return self.reply(404, {"error": "Unknown resource."})
        if (not self.valid_source(post=True)
                or self.headers.get_all("X-AgentGuard") != [self.server.token]):
            return self.reply(403, {"error": "Refresh the local console."})
        if (len(self.headers.get_all("Content-Type", [])) != 1
                or self.headers.get_content_type() != "application/json"):
            return self.reply(415, {"error": "Expected JSON."})
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 6
                or not 0 < int(lengths[0]) <= (256 if sharing else MAX_BODY)):
            return self.reply(413, {"error": "Invalid request length."})
        if sharing:
            try:
                update = demo_sync.parse_update(self.rfile.read(int(lengths[0])).decode("utf-8"))
            except (ValueError, RecursionError, OSError):
                return self.reply(400, {"error": "Expected a valid example number and revision."})
            return self.demo(update)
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
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--local", type=Path, default=ROOT / ".local", help="Existing model folder")
    parser.add_argument("--port", type=int, default=0, help="Local port, default chooses a free port")
    parser.add_argument("--open", action="store_true", help="Open the default browser")
    parser.add_argument("--team", action="store_true",
                        help="Allow explicit example sync via gh in private G3rges2025/AgentGuard")
    parser.add_argument("--engine", choices=("v2", "v3"), default="v3")
    parser.add_argument("--backend", choices=("auto", "cpu", "hybrid"), default="auto",
                        help="V3 dense projections. Auto checks CPU agreement before GPU use.")
    parser.add_argument("--prepare-only", action="store_true", help="Verify and initialize v3, then stop")
    args = parser.parse_args()
    engine = None
    if probe(args.local):
        if args.engine == "v2":
            engine = LocalEngine(args.local)
        else:
            from nextguard.runtime import AgentGuard
            engine = AgentGuard(args.local, args.backend)
    if args.prepare_only:
        if engine is None or args.engine != "v3":
            parser.error("V3 preparation requires the original local files and Python environment.")
        try:
            engine.prepare()
            print("Ready:", engine.offload.driver.name + " + CPU" if engine.offload else "CPU")
        finally:
            engine.close()
        return
    with ConsoleServer(engine, args.port, team=args.team) as server:
        print("Qwen files detected. Model integrity checked on first use." if engine else
              "Browser classifier only. Supply the existing Python environment and --local folder for Qwen.")
        if args.team:
            print("Shared examples enabled. Demo requests use GitHub CLI and the private demo-sync branch.")
        print(f"AgentGuard  {server.origin}/   |   Press Ctrl+C to stop.", flush=True)
        if args.open:
            webbrowser.open(server.origin + ("/#demo" if args.team else "/"))
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if engine is not None and args.engine == "v3":
                engine.close()


if __name__ == "__main__":
    main()
