"""Loopback integration with a fake GitHub CLI. No live credentials or calls."""
import base64
from contextlib import redirect_stdout
from http.client import HTTPConnection
import io
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
import unittest
from unittest.mock import patch

from serve import ConsoleServer, main


SHA = "a" * 40
NEW = "b" * 40
PRIVATE = {"id": 1520068389, "private": True, "full_name": "G3rges2025/AgentGuard"}
FILE = {"type": "file", "path": ".agentguard/demo.json", "sha": SHA}
UPDATE = {"step": 2, "sha": SHA}
SECRET = "fictional-marker-must-never-leak"


def cli(obj, error=b""):
    return subprocess.CompletedProcess(["gh"], int(bool(error)), json.dumps(obj).encode(), error)


def file_state(raw=b'{"version":1,"step":0}\n', **extra):
    info = dict(FILE, encoding="base64", content=base64.encodebytes(raw).decode())
    return cli({**info, **extra})


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.cli = self.enterContext(patch("demo_sync.subprocess.run"))
        fake_exe = Path(__file__).resolve().parents[2] / "mock-gh-install" / "gh.exe"
        self.which = self.enterContext(patch("demo_sync.shutil.which", return_value=str(fake_exe)))
        self.enterContext(patch("http.server.socket.getfqdn", return_value="localhost"))
        self.server = self.enterContext(ConsoleServer(None, team=True))
        worker = Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(self.server.shutdown)

    def request(self, body=None, path="/api/demo", *, headers_only=False, **headers):
        config = {"X-AgentGuard": self.server.token}
        if body is not None:
            config.update({"Content-Type": "application/json", "Origin": self.server.origin})
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            # The handler rejects these requests from headers alone. A second
            # packet racing the early close can reset a Windows loopback socket.
            if headers_only:
                config["Content-Length"] = str(len(body))
        config.update(headers)
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request("GET" if body is None else "POST", path, None if headers_only else body,
                         {key: value for key, value in config.items() if value is not None})
            response = conn.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            data = response.read()
            self.assertNotIn(SECRET.encode(), data)
            return response.status, json.loads(data)
        finally:
            conn.close()

    def test_startup_does_not_require_model_or_call_cli(self):
        with patch("serve.probe", return_value=False), patch.object(ConsoleServer, "serve_forever"), \
                patch.dict(sys.modules, {"nextguard.runtime": None}), redirect_stdout(io.StringIO()):
            for args in ([], ["--team"]):
                with patch.object(sys, "argv", ["serve.py", *args]):
                    main()
        self.assertTrue(self.request(path="/api/status")[1]["team"])
        with ConsoleServer(None) as default:
            self.assertFalse(default.team)
        self.server.team = False
        self.assertFalse(self.request(path="/api/status")[1]["team"])
        self.assertEqual(self.request()[0], 404)
        self.assertEqual(self.request(UPDATE)[0], 404)
        self.cli.assert_not_called()
        self.which.assert_not_called()

    def test_missing_or_checkout_executable_is_never_run(self):
        for candidate in (None, "gh", str(Path(__file__).resolve().with_name("gh.exe"))):
            self.which.return_value = candidate
            self.assertEqual(self.request()[0], 503)
        self.cli.assert_not_called()

    def test_demo_is_bound_to_local_session_and_fixed_route(self):
        for body in (None, UPDATE):
            for headers in ({"Host": "example.invalid"}, {"Origin": "https://example.invalid"},
                            {"X-AgentGuard": None}, {"X-AgentGuard": "bad"},
                            {"Sec-Fetch-Site": "cross-site"}):
                with self.subTest(body=body, headers=headers):
                    self.assertEqual(self.request(body, headers_only=True, **headers)[0], 403)
            self.assertEqual(self.request(body, "/api/demo?step=1", headers_only=True)[0], 404)
        self.assertEqual(self.request(UPDATE, headers_only=True, Origin=None)[0], 403)
        self.assertEqual(self.request(UPDATE, headers_only=True, **{"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request(b"x" * 257, headers_only=True)[0], 413)
        self.assertEqual(self.request(**{"Content-Length": "1"})[0], 413)
        self.cli.assert_not_called()

    def test_rejects_extra_duplicate_missing_invalid_fields_before_cli(self):
        invalid = [b"\xff", b"{", b"null", [], {}, {"ticket": SECRET}, dict(UPDATE, ticket=SECRET),
                   ('{"step":1,"step":2,"sha":"' + SHA + '"}').encode()]
        invalid += [dict(UPDATE, step=x) for x in (True, 1.0, "1", -1, 4, None, [])]
        invalid += [dict(UPDATE, sha=x) for x in (None, 123, SHA.upper(), SHA + "\n", SHA[1:], "q" * 40)]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertEqual(self.request(bad)[0], 400)
        self.cli.assert_not_called()

    def test_read_only_returns_example_and_blob_sha(self):
        self.cli.side_effect = [cli(PRIVATE), file_state()]
        self.assertEqual(self.request(), (200, {"step": 0, "sha": SHA}))
        first, second = self.cli.call_args_list
        self.assertEqual(first.args[0][1:], ["api", "--hostname", "github.com", "--method",
                                           "GET", "repos/G3rges2025/AgentGuard"])
        self.assertEqual(second.args[0][-1],
                         "repos/G3rges2025/AgentGuard/contents/.agentguard/demo.json?ref=demo-sync")
        for call in (first, second):
            self.assertFalse(call.kwargs["shell"])
            self.assertEqual(call.kwargs["input"], b"")
            self.assertEqual(call.kwargs["env"]["GH_PROMPT_DISABLED"], "1")
            self.assertLessEqual(call.kwargs["timeout"], 5)

    def test_write_only_commits_the_canonical_example(self):
        result = cli({"content": dict(FILE, sha=NEW), "commit": {"message": SECRET}})
        self.cli.side_effect = [cli(PRIVATE), file_state(), cli(PRIVATE), result]
        self.assertEqual(self.request(UPDATE), (200, {"step": 2, "sha": NEW}))
        self.assertEqual(self.cli.call_count, 4)
        put = self.cli.call_args
        self.assertEqual(put.args[0][1:], ["api", "--hostname", "github.com", "--method", "PUT",
                                          "repos/G3rges2025/AgentGuard/contents/.agentguard/demo.json",
                                          "--input", "-"])
        payload = json.loads(put.kwargs["input"])
        self.assertEqual(set(payload), {"message", "sha", "branch", "content"})
        self.assertEqual(payload["sha"], SHA)
        self.assertEqual(payload["branch"], "demo-sync")
        self.assertIn("[skip ci]", payload["message"])
        self.assertEqual(base64.b64decode(payload["content"]), b'{"version":1,"step":2}')

    def test_access_is_rechecked_before_writes(self):
        for bad in (dict(PRIVATE, id=3), dict(PRIVATE, private=False),
                    dict(PRIVATE, private=1), dict(PRIVATE, full_name="different/project")):
            self.cli.side_effect = [cli(bad)]
            self.assertEqual(self.request()[0], 503)
            self.cli.side_effect = [cli(PRIVATE), file_state(), cli(bad)]
            self.assertEqual(self.request(UPDATE)[0], 503)
        self.assertTrue(all("PUT" not in c.args[0] for c in self.cli.call_args_list))

    def test_invalid_remote_state_is_never_forwarded_or_overwritten(self):
        for bad in (file_state(path="different"), file_state(sha="bad"), file_state(type="dir"),
                    file_state(encoding="raw"), file_state(content="!"),
                    file_state(b'{"version":true,"step":0}'), file_state(b'{"version":2,"step":0}'),
                    file_state(b'{"version":1,"step":4}'), file_state(b'{"version":1,"step":false}'),
                    file_state(b'{"version":1,"step":1,"step":2}'),
                    file_state(b'{"version":1,"step":0,"extra":1}')):
            self.cli.side_effect = [cli(PRIVATE), bad]
            self.assertEqual(self.request(UPDATE)[0], 503)
        self.assertTrue(all("PUT" not in c.args[0] for c in self.cli.call_args_list))

    def test_conflicts_and_idempotent_selection(self):
        with self.server.demo_busy:
            self.assertEqual(self.request(UPDATE)[0], 409)
        self.cli.assert_not_called()
        self.cli.side_effect = [cli(PRIVATE), file_state(sha=NEW)]
        self.assertEqual(self.request(UPDATE)[0], 409)
        self.cli.side_effect = [cli(PRIVATE), file_state()]
        same = dict(UPDATE, step=0)
        self.assertEqual(self.request(same), (200, same))
        self.assertTrue(all("PUT" not in c.args[0] for c in self.cli.call_args_list))
        self.cli.side_effect = [cli(PRIVATE), file_state(), cli(PRIVATE), cli({}, b"gh: Conflict (HTTP 409)")]
        self.assertEqual(self.request(UPDATE)[0], 409)

    def test_cli_failures_are_generic_and_unlock(self):
        self.cli.side_effect = [FileNotFoundError(SECRET), subprocess.TimeoutExpired(SECRET, 4),
                                cli({"message": SECRET}, SECRET.encode()), cli(PRIVATE), file_state()]
        for _ in range(3):
            status, result = self.request()
            self.assertEqual(status, 503)
            self.assertEqual(set(result), {"error"})
        self.assertEqual(self.request()[0], 200)
