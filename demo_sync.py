"""Opt-in sharing of one built-in demo index via the existing GitHub CLI."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


REPO = "G3rges2025/AgentGuard"
REPO_ID = 1520068389
BRANCH = "demo-sync"
PATH = ".agentguard/demo.json"
REPOSITORY = "repos/" + REPO
CONTENTS = REPOSITORY + "/contents/" + PATH


class Conflict(Exception):
    """A peer updated the demo. Reload before making another choice."""


def _unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate field.")
    return values


def _state(step, sha):
    if (type(step) is not int or not 0 <= step <= 3 or not isinstance(sha, str)
            or not re.fullmatch("[a-f0-9]{40}", sha)):
        raise ValueError("Invalid demo state.")
    return {"step": step, "sha": sha}


def parse_update(text):
    body = json.loads(text, object_pairs_hook=_unique)
    if not isinstance(body, dict) or set(body) != {"step", "sha"}:
        raise ValueError("Expected a step and a revision.")
    return _state(body["step"], body["sha"])


def _cli():
    # In particular, Windows can search the working directory before PATH.
    # Never launch a copy of gh supplied inside a project checkout.
    name = "gh.exe" if os.name == "nt" else "gh"
    executable = shutil.which(name)
    if not executable or not os.path.isabs(executable):
        raise FileNotFoundError("GitHub CLI unavailable.")
    path = Path(executable).resolve()
    if (path.parent == Path.cwd().resolve() or path.is_relative_to(Path(__file__).resolve().parent)
            or (os.name == "nt" and path.suffix.lower() != ".exe")):
        raise ValueError("Use a separately installed GitHub CLI.")
    return str(path)


def _api(endpoint, payload=None):
    # The CLI owns authentication. No tokens or arbitrary ticket strings are
    # accepted by this adapter. Neither stdout nor stderr goes to the client.
    args = [_cli(), "api", "--hostname", "github.com",
            "--method", "GET" if payload is None else "PUT", endpoint]
    data = b""
    if payload is not None:
        args.extend(["--input", "-"])
        data = json.dumps(payload).encode("ascii")
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1",
               GH_NO_EXTENSION_UPDATE_NOTIFIER="1", GH_HOST="github.com")
    completed = subprocess.run(args, input=data, env=env, timeout=4, shell=False,
                               capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if completed.returncode:
        if payload is not None and b"HTTP 409" in completed.stderr:
            raise Conflict()
        raise RuntimeError("GitHub request failed.")
    result = json.loads(completed.stdout.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(result, dict):
        raise ValueError("Invalid GitHub response.")
    return result


def _verify_private():
    metadata = _api(REPOSITORY)
    if (type(metadata.get("id")) is not int or metadata["id"] != REPO_ID
            or metadata.get("private") is not True or metadata.get("full_name") != REPO):
        raise ValueError("Private repository required.")


def _file(info):
    if not isinstance(info, dict) or info.get("type") != "file" or info.get("path") != PATH:
        raise ValueError("Invalid demo file.")
    return info.get("sha")


def read():
    _verify_private()
    info = _api(CONTENTS + "?ref=" + BRANCH)
    sha = _file(info)
    encoded = info.get("content")
    if info.get("encoding") != "base64" or not isinstance(encoded, str) or len(encoded) > 512:
        raise ValueError("Invalid demo encoding.")
    raw = base64.b64decode(encoded.replace("\n", "").replace("\r", ""), validate=True)
    state = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if (not isinstance(state, dict) or set(state) != {"step", "version"}
            or type(state["version"]) is not int or state["version"] != 1):
        raise ValueError("Invalid demo version.")
    return _state(state["step"], sha)


def write(step, sha):
    _state(step, sha)
    current = read()
    if sha != current["sha"]:
        raise Conflict()
    if step == current["step"]:
        return current
    content = json.dumps({"version": 1, "step": step}, separators=(",", ":")).encode("ascii")
    _verify_private()
    result = _api(CONTENTS, {
        "message": "Select the shared AgentGuard example [skip ci]",
        "branch": BRANCH,
        "sha": current["sha"],
        "content": base64.b64encode(content).decode("ascii"),
    })
    return _state(step, _file(result.get("content")))
