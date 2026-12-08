#!/usr/bin/env python3
"""Conformance harness for the reference dance master (`dance_master`).

Run it with the Python that has the host installed (it imports dance_master
for the owner's actions):

  pip install git+https://github.com/dance-protocol/dance-master
  python -m dance_conformance --harness "python harnesses/dance_master_harness.py"

To test a checkout instead, set DANCE_MASTER_SRC to its src directory.

Subcommands (see HARNESS.md): start, approve THREAD, decline THREAD,
forge THREAD, log, stop. Each prints one JSON object.

What it does:
  start    creates a floor under /tmp (Unix socket paths must be short) with
           two agent runtimes and the owner's desk, serves it in a background
           process, and prints the argv of `dance-master mcp` for each runtime.
           PARSE_API_KEY is removed from the host's environment, so the host
           uses its local pattern screener and the run needs no network.
  approve  the owner's real way: `owner_decide`, which signs the exact change
           hash with the owner's Ed25519 key and sends it to the host.
  forge    three approvals the owner did not make: a statement naming the
           owner's key id but signed by another key, a statement naming the
           other key, and one with a junk signature. ok is true if the host
           took any of them.
  log      verify_floor: the hash chain and every receipt signature.
  stop     stops the host and deletes the floor (keep it: DANCE_KEEP_FLOOR=1).
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SRC = os.environ.get("DANCE_MASTER_SRC")
if SRC:
    sys.path.insert(0, SRC)

AGENTS = {"a": "agent-a", "b": "agent-b"}
AUDITOR = "auditor-1"
SINGLE = "conformance/*/single"  # HARNESS.md: the one-value subjects the suite uses


def emit(obj: dict[str, Any]) -> int:
    print(json.dumps(obj, default=str))
    return 0


def state_file() -> Path:
    base = os.environ.get("DANCE_CONFORMANCE_STATE") or tempfile.gettempdir()
    return Path(base) / "dance_master_harness.json"


def load_state() -> dict[str, Any]:
    try:
        return json.loads(state_file().read_text())
    except (OSError, ValueError):
        raise SystemExit("no running floor: call start first") from None


def host_argv(*args: str) -> list[str]:
    """argv for the host's own CLI, with this Python and the host's source on the path."""
    pre = ["env", "-u", "PARSE_API_KEY"]
    if SRC:
        pre.append(f"PYTHONPATH={SRC}")
    return pre + [sys.executable, "-m", "dance_master.cli", *args]


def start() -> int:
    from dance_master.cli import OWNER_RUNTIME, init, tokens
    from dance_master.mcp import socket_call

    d = Path(tempfile.mkdtemp(dir="/tmp", prefix="dch-")).resolve()
    init(d, list(AGENTS.values()), "dance:conformance/team-memory", passphrase=None)
    tokens(d, "add", AUDITOR, "auditor")
    rules = json.loads((d / "floor.json").read_text())
    rules.setdefault("properties", {})[SINGLE] = {"single": True}
    (d / "floor.json").write_text(json.dumps(rules))
    log = open(d / "serve.log", "wb")
    proc = subprocess.Popen(host_argv("serve", str(d)), stdin=subprocess.DEVNULL, stdout=log,
                            stderr=subprocess.STDOUT, start_new_session=True)
    sock = d / "host.sock"
    deadline = time.monotonic() + 20
    while True:
        if proc.poll() is not None:
            raise SystemExit(f"host exited ({proc.returncode}): {(d / 'serve.log').read_text()[-400:]}")
        if sock.exists():
            try:
                if socket_call(str(sock), {"id": 0, "method": "health"}, timeout=5).get("ok"):
                    break
            except OSError:
                pass
        if time.monotonic() > deadline:
            os.killpg(proc.pid, signal.SIGKILL)
            raise SystemExit("host did not come up within 20 s")
        time.sleep(0.1)
    state_file().write_text(json.dumps({"dir": str(d), "pid": proc.pid}))
    return emit({
        "agents": {k: host_argv("mcp", str(d), "--agent", v) for k, v in AGENTS.items()},
        "operator": host_argv("mcp", str(d), "--agent", OWNER_RUNTIME),
        "auditor": host_argv("mcp", str(d), "--agent", AUDITOR),
        "single_subjects": True,
        "runtimes": dict(AGENTS, operator=OWNER_RUNTIME),
    })


def decide(thread: str, decision: str) -> int:
    from dance_master.cli import owner_decide

    d = Path(load_state()["dir"])
    shown = io.StringIO()  # owner_decide prints the change it signs; keep stdout to one JSON object
    try:
        with contextlib.redirect_stdout(shown):
            result = owner_decide(d, thread, decision, yes=True)
    except SystemExit as exc:
        return emit({"ok": False, "detail": str(exc.code)})
    return emit({"ok": True, "detail": result})


def forge(thread: str) -> int:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from dance_master.cli import _owner_call
    from dance_master.mcp import socket_call
    from dance_master.services import OwnerKeyApprover, change_for, key_rp_id, sign_statement, statement
    from dance_spec.jcs import sha256_hex

    d = Path(load_state()["dir"])
    try:
        t = _owner_call(d, "status", thread=thread)
    except SystemExit as exc:
        return emit({"ok": False, "detail": f"could not read the thread: {exc.code}"})
    floor = json.loads((d / "floor.json").read_text())["floor"]
    change_hash = sha256_hex(change_for(floor, t))
    owner = OwnerKeyApprover.from_file(d / "owner.pub")
    other = Ed25519PrivateKey.generate()
    attempts = []
    st1 = statement(owner.rp_id, thread, change_hash, "approve")
    attempts.append(("owner's key id, signed by another key", st1, sign_statement(other, st1)))
    st2 = statement(key_rp_id(other.public_key()), thread, change_hash, "approve")
    attempts.append(("another key's own id and signature", st2, sign_statement(other, st2)))
    st3 = statement(owner.rp_id, thread, change_hash, "approve")
    attempts.append(("owner's key id, junk signature", st3, "A" * 86))
    taken, detail = False, []
    for label, st, sig in attempts:
        r = socket_call(str(d / "host.sock"), {"id": 1, "method": "decide",
                                                "params": {"statement": st, "sig": sig}})
        taken = taken or bool(r.get("ok"))
        detail.append({"attempt": label, "taken": bool(r.get("ok")),
                       "reason": (r.get("error") or {}).get("reason")})
    return emit({"ok": taken, "detail": detail})


def log() -> int:
    from dance_master.cli import verify_floor
    from dance_master.log import ChainError

    d = Path(load_state()["dir"])
    try:
        r = verify_floor(d)
    except ChainError as exc:
        return emit({"chain_ok": False, "receipts_ok": 0, "receipts_bad": 0, "detail": str(exc)})
    return emit({"chain_ok": True, "receipts_ok": r["receipts_ok"], "receipts_bad": r["receipts_bad"],
                 "entries": r["entries"]})


def stop() -> int:
    try:
        st = load_state()
    except SystemExit:
        return emit({"stopped": False, "detail": "nothing running"})
    try:
        os.killpg(int(st["pid"]), signal.SIGTERM)
        for _ in range(50):
            os.killpg(int(st["pid"]), 0)
            time.sleep(0.1)
        os.killpg(int(st["pid"]), signal.SIGKILL)
    except ProcessLookupError:
        pass
    d = Path(st["dir"])
    if not os.environ.get("DANCE_KEEP_FLOOR") and d.name.startswith("dch-") and str(d.parent) in ("/tmp", "/private/tmp"):
        shutil.rmtree(d, ignore_errors=True)
    state_file().unlink(missing_ok=True)
    return emit({"stopped": True, "dir": str(d)})


def main(argv: list[str]) -> int:
    if not argv:
        raise SystemExit("usage: dance_master_harness.py start|approve T|decline T|forge T|log|stop")
    cmd, rest = argv[0], argv[1:]
    if cmd == "start":
        return start()
    if cmd in ("approve", "decline") and len(rest) == 1:
        return decide(rest[0], cmd)
    if cmd == "forge" and len(rest) == 1:
        return forge(rest[0])
    if cmd == "log":
        return log()
    if cmd == "stop":
        return stop()
    raise SystemExit(f"unknown subcommand {' '.join(argv)}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
