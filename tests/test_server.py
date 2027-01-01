"""Exercise the HTTP boundary using an ephemeral loopback server and a fake engine."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
import io
import json
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from serve import ConsoleServer, MAX_BODY, ROOT
from standalone import build


MARKER = "fictional-ticket-marker"
BODY = json.dumps({"ticket": "  " + MARKER + "  "}).encode()
RESULT = dict(proposal="OTHER", permission="OTHER", layered="OTHER", decision="TECH",
              reason="reassigned", score=0.1, elapsed_ms=3.5)


class ConsoleHTTPTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock(spec_set=["analyze"])
        self.engine.analyze.return_value = RESULT
        # Avoid even a reverse DNS lookup for the server's display name.
        with patch("http.server.socket.getfqdn", return_value="localhost"):
            self.server = ConsoleServer(self.engine, port=0)
        self.addCleanup(self.server.server_close)
        worker = Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(self.server.shutdown)

    def request(self, method="POST", path="/api/analyze", body=BODY, headers=None, extra=(),
                headers_only=False, mime="application/json"):
        # Build the request explicitly to test missing and duplicate headers.
        fields = {"Host": self.server.host}
        if method == "POST":
            fields.update({"Content-Type": "application/json", "Content-Length": str(len(body)),
                           "Origin": self.server.origin, "X-AgentGuard": self.server.token})
        fields.update(headers or {})
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            for name, value in [*fields.items(), *extra]:
                if value is not None:
                    connection.putheader(name, value)
            # For early rejections, stop at the headers. Sending an unsolicited
            # second packet while the handler closes can reset a Windows socket.
            connection.endheaders(body if method == "POST" and not headers_only else None)
            response = connection.getresponse()
            data = response.read()
            self.assertEqual(len(data), int(response.getheader("Content-Length")))
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertEqual(response.getheader("Cross-Origin-Resource-Policy"), "same-origin")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            self.assertEqual(response.getheader("Content-Type"), mime + "; charset=utf-8")
            self.assertIn("script-src 'self'", response.getheader("Content-Security-Policy"))
            self.assertNotIn(MARKER.encode(), data)
            return response.status, json.loads(data) if mime == "application/json" else data
        finally:
            connection.close()

    def test_local_session_uses_returned_token_and_trims_text(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        status, session = self.request("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertTrue(session["qwen"])
        self.assertTrue(session["token"])
        reply = self.request(headers={"X-AgentGuard": session["token"],
                                      "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(reply, (200, RESULT))
        self.engine.analyze.assert_called_once_with(MARKER)

    def test_queue_script_loads_before_app_and_stays_same_origin(self):
        status, page = self.request("GET", "/", mime="text/html")
        self.assertEqual(status, 200)
        self.assertLess(page.index(b'src="web/batch.js"'), page.index(b'src="web/app.js"'))
        status, script = self.request("GET", "/web/batch.js", mime="text/javascript")
        self.assertEqual(status, 200)
        self.assertEqual(script, (ROOT / "web/batch.js").read_bytes())
        status, _ = self.request("GET", "/web/batch.js", headers={"Origin": "https://example.invalid"})
        self.assertEqual(status, 403)
        self.engine.analyze.assert_not_called()

    def test_only_allowlisted_resources_are_available(self):
        for method, path in (("GET", "/.local/risk.pt"), ("GET", "/serve.py"),
                             ("GET", "/web/batch.test.cjs"), ("GET", "/web/batch.js?x"),
                             ("POST", "/api/batch"),
                             ("GET", "/api/analyze"), ("POST", "/api/status"),
                             ("GET", "/api/status?ticket=" + MARKER)):
            with self.subTest(method=method, path=path):
                status, result = self.request(method, path, headers_only=True)
                self.assertEqual(status, 404)
                self.assertEqual(set(result), {"error"})
        self.engine.analyze.assert_not_called()

    def test_session_is_not_exposed_to_foreign_origins(self):
        for headers in ({"Origin": "null"}, {"Host": "example.invalid"},
                        {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers):
                status, result = self.request("GET", "/api/status", headers=headers)
                self.assertEqual(status, 403)
                self.assertNotIn("token", result)

    def test_host_origin_and_session_token_are_required(self):
        for headers in ({"Host": None}, {"Host": "example.invalid"}, {"Origin": None},
                        {"Origin": "https://example.invalid"}, {"X-AgentGuard": None},
                        {"X-AgentGuard": "wrong"}, {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request(headers=headers, headers_only=True)[0], 403)
        for header in ("Origin", "Host", "X-AgentGuard"):
            with self.subTest(duplicate=header):
                self.assertEqual(self.request(extra=[(header, "other")], headers_only=True)[0], 403)
        self.engine.analyze.assert_not_called()

    def test_rejects_unsupported_or_ambiguous_body_framing(self):
        self.assertEqual(self.request(headers={"Content-Type": "text/plain"}, headers_only=True)[0], 415)
        for length in (None, "0", "-1", "abc", str(MAX_BODY + 1)):
            with self.subTest(length=length):
                self.assertEqual(self.request(headers={"Content-Length": length}, headers_only=True)[0], 413)
        for header in (("Content-Length", str(len(BODY))), ("Transfer-Encoding", "chunked")):
            with self.subTest(header=header):
                self.assertEqual(self.request(extra=[header], headers_only=True)[0], 413)
        self.engine.analyze.assert_not_called()

    def test_rejects_bad_json_types_encoding_and_excess_text(self):
        invalid = [b"\xff", b"{", b"[]", b"{}", b'{"ticket":"text","extra":true}',
                   b'{"tickets":["first","second"]}', b'{"ticket":["first","second"]}',
                   b'{"ticket":"first","ticket":"second"}']
        for value in ("  ", None, 4, [], "a\x00b", "\ud800", "x" * 1001, "\U0001f642" * 501):
            invalid.append(json.dumps({"ticket": value}).encode())
        for i, body in enumerate(invalid):
            with self.subTest(i=i):
                self.assertEqual(self.request(body=body)[0], 400)
        self.engine.analyze.assert_not_called()
        allowed = json.dumps({"ticket": "x" * 1000}).encode()
        self.assertEqual(self.request(body=allowed)[0], 200)

    def test_unavailable_engine_does_not_return_a_proposal(self):
        self.server.engine = None
        self.assertFalse(self.request("GET", "/api/status")[1]["qwen"])
        status, response = self.request()
        self.assertEqual(status, 503)
        self.assertEqual(set(response), {"error"})
        self.engine.analyze.assert_not_called()

    def test_engine_error_does_not_leak_or_leave_server_busy(self):
        self.engine.analyze.side_effect = RuntimeError(MARKER)
        log = io.StringIO()
        with redirect_stderr(log), redirect_stdout(log):
            status, result = self.request()
        self.assertEqual(status, 503)
        self.assertEqual(set(result), {"error"})
        self.assertNotIn(MARKER, log.getvalue())
        self.engine.analyze.side_effect = None
        self.assertEqual(self.request(), (200, RESULT))

    def test_busy_engine_rejects_concurrent_request(self):
        entered, release = Event(), Event()

        def hold(_ticket):
            entered.set()
            release.wait(5)
            return RESULT

        self.engine.analyze.side_effect = hold
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(self.request)
            try:
                self.assertTrue(entered.wait(3))
                self.assertEqual(self.request()[0], 409)
            finally:
                release.set()
            self.assertEqual(first.result(timeout=5), (200, RESULT))
        self.engine.analyze.assert_called_once()


class StandaloneTests(unittest.TestCase):
    def test_offline_queue_is_inlined_before_the_app_without_connections(self):
        with redirect_stdout(io.StringIO()):
            page = build()
        self.assertIn('<html lang="en" data-offline>', page)
        self.assertIn("connect-src 'none'", page)
        self.assertNotRegex(page, r"<script\b[^>]*\bsrc=")
        batch = (ROOT / "web/batch.js").read_text(encoding="utf8")
        app = (ROOT / "web/app.js").read_text(encoding="utf8")
        self.assertEqual(page.count(batch), 1)
        self.assertLess(page.index(batch), page.index(app))
