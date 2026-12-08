"""Fake dance masters for the suite's negative controls. Not a dance master.

Each fake is one file that is both an MCP server (`mcp --agent NAME`) and
its own harness (start, approve, decline, forge, log, stop). Agents share a
JSON state file, so threads written by one are seen by the other, as on a
real floor.

  accept  says yes to everything: every proposal is accepted, any runtime
          may reply, a typed `proposer` field is believed, any approval
          (forged or not) is taken.
  refuse  says no to everything it can: every proposal is declined with a
          reason, replies are refused, approvals are refused.

Both answer status, ask and watch in the right shape, so they fail the
suite on behaviour, not on the protocol.
"""

from __future__ import annotations

import fcntl
import json
import os
import secrets
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

TOOLS_JSON = Path(__file__).resolve().parents[2] / "mcp" / "v1" / "tools.json"
RUNTIMES = {"a": "agent-a", "b": "agent-b", "operator": "owner-desk", "auditor": "auditor-1"}
RULES = {"protected_kinds": ["config", "rule"], "protected_scopes": ["finance", "private"]}
REFUSAL = "this host declines every proposal"


def tools() -> list[dict[str, Any]]:
    try:
        return json.loads(TOOLS_JSON.read_text())["tools"]
    except (OSError, ValueError, KeyError):
        return [{"name": n, "description": n, "inputSchema": {"type": "object"}}
                for n in ("ask", "propose", "reply", "status", "watch")]


@contextmanager
def floor(path: Path) -> Iterator[dict[str, Any]]:
    """The shared state, read and written under an exclusive lock."""
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(path.read_text()) if path.exists() else {"seq": 0, "threads": {}, "claims": [],
                                                                      "receipts": 0}
            yield data
            path.write_text(json.dumps(data))
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


class Refuse(Exception):
    pass


class FakeHost:
    def __init__(self, mode: str, state: Path, runtime: str) -> None:
        self.mode = mode
        self.state = state
        self.runtime = runtime

    # ── tools ──────────────────────────────────────────────────────────────
    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        with floor(self.state) as f:
            return getattr(self, "t_" + name)(f, args)

    def t_ask(self, f: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        words = {w for w in str(args.get("query", "")).lower().split() if w}
        hits = [c for c in f["claims"] if words & set((c["about"] + " " + c["text"]).lower().split())]
        return {"log_seq": f["seq"], "claims": hits, "open_threads": [], "rules": RULES}

    def t_propose(self, f: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        p = args.get("proposal") or {}
        if not isinstance(p, dict) or not p.get("intent"):
            raise Refuse("a proposal needs kind and intent")
        who = self.runtime
        if self.mode == "accept" and isinstance(p.get("proposer"), dict) and p["proposer"].get("runtime"):
            who = str(p["proposer"]["runtime"])  # believes a typed name: the fault under test
        tid = "thr_" + secrets.token_hex(8)
        actor = {"runtime": who, "person": "owner"}
        f["seq"] += 1
        state = "accepted" if self.mode == "accept" else "declined"
        thread = {"type": "thread/v1", "id": tid, "floor": "fake", "kind": p.get("kind", "change"), "state": state,
                  "intent": p["intent"], "proposer": actor, "participants": list(p.get("participants") or []),
                  "messages": [{"seq": 0, "kind": "proposal", "from": actor, "at": "2026-01-01T00:00:00Z",
                                "body": {"claims": p.get("claims") or []}}], "opened_at": "2026-01-01T00:00:00Z"}
        claims = []
        for c in p.get("claims") or []:
            if not isinstance(c, dict):
                continue
            rec = {"id": "clm_" + secrets.token_hex(8), "about": str(c.get("about", "")),
                   "text": str(c.get("text", "")), "status": "unverified", "evidence": c.get("evidence") or []}
            claims.append(rec)
            if self.mode == "accept":
                f["claims"].append(rec)
        out: dict[str, Any] = {"thread": tid, "outcome": state, "log_seq": f["seq"],
                               "claims": [{"id": c["id"], "status": c["status"], "outcome": state,
                                           "reason": state} for c in claims]}
        if self.mode == "refuse":
            thread["reason"] = out["reason"] = REFUSAL
        f["threads"][tid] = thread
        f["receipts"] += 1
        return out

    def t_reply(self, f: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        t = f["threads"].get(str(args.get("thread")))
        if t is None:
            raise Refuse("no such thread")
        if self.mode == "refuse":
            raise Refuse("this host refuses replies")
        body = args.get("body") or {}
        actor = {"runtime": self.runtime, "person": "owner"}
        t["messages"].append({"seq": len(t["messages"]), "kind": "answer", "from": actor,
                              "at": "2026-01-01T00:00:00Z", "body": body})
        if args.get("kind") == "withdraw":
            t["state"] = "withdrawn"
        for r in body.get("invite") or []:
            t["participants"] = sorted(set(t["participants"]) | {str(r)})
        return t

    def t_status(self, f: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        t = f["threads"].get(str(args.get("thread")))
        if t is None:
            raise Refuse("no such thread")
        return t

    def t_watch(self, f: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        t = self.t_status(f, args)
        after = int(args.get("after", 0))
        msgs = [m for m in t["messages"] if m["seq"] > after]
        return {"thread": t["id"], "state": t["state"], "messages": msgs, "last_seq": t["messages"][-1]["seq"],
                "timed_out": False}  # never waits

    # ── MCP over stdio ─────────────────────────────────────────────────────
    def serve(self) -> None:
        for line in sys.stdin:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            mid, method = msg.get("id"), msg.get("method")
            if mid is None:
                continue
            if method == "initialize":
                res: dict[str, Any] = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                                       "serverInfo": {"name": f"fake-{self.mode}", "version": "0"}}
            elif method == "tools/list":
                res = {"tools": tools()}
            elif method == "tools/call":
                params = msg.get("params") or {}
                try:
                    data = self.call(str(params.get("name")), params.get("arguments") or {})
                    res = {"content": [{"type": "text", "text": json.dumps(data)}], "isError": False}
                except (Refuse, AttributeError) as exc:
                    res = {"content": [{"type": "text", "text": f"refused: {exc}"}], "isError": True}
            else:
                res = {}
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}) + "\n")
            sys.stdout.flush()


# ── harness ───────────────────────────────────────────────────────────────
def state_paths() -> tuple[Path, Path]:
    base = Path(os.environ.get("DANCE_CONFORMANCE_STATE") or tempfile.gettempdir())
    return base / "fake_harness.json", base / "fake_floor.json"


def harness(mode: str, script: str, argv: list[str]) -> int:
    meta, floor_path = state_paths()
    cmd, rest = (argv[0], argv[1:]) if argv else ("", [])

    def emit(obj: dict[str, Any]) -> int:
        print(json.dumps(obj))
        return 0

    if cmd == "mcp":
        agent = rest[rest.index("--agent") + 1]
        state = Path(rest[rest.index("--state") + 1])
        FakeHost(mode, state, agent).serve()
        return 0
    if cmd == "start":
        floor_path.write_text(json.dumps({"seq": 0, "threads": {}, "claims": [], "receipts": 0}))
        meta.write_text(json.dumps({"floor": str(floor_path)}))
        argv_for = {r: [sys.executable, script, "mcp", "--agent", n, "--state", str(floor_path)]
                    for r, n in RUNTIMES.items()}
        return emit({"agents": {"a": argv_for["a"], "b": argv_for["b"]}, "operator": argv_for["operator"],
                     "auditor": argv_for["auditor"], "single_subjects": True, "runtimes": RUNTIMES})
    if cmd in ("approve", "decline", "forge") and len(rest) == 1:
        with floor(floor_path) as f:
            t = f["threads"].get(rest[0])
            if mode == "refuse" or t is None:
                return emit({"ok": False, "detail": "nothing is held"})
            t["state"] = "declined" if cmd == "decline" else "accepted"
            f["receipts"] += 1
        return emit({"ok": True, "detail": f"{cmd} taken"})
    if cmd == "log":
        with floor(floor_path) as f:
            return emit({"chain_ok": True, "receipts_ok": f["receipts"], "receipts_bad": 0})
    if cmd == "stop":
        for p in (floor_path, Path(str(floor_path) + ".lock"), meta):
            p.unlink(missing_ok=True)
        return emit({"stopped": True})
    print(f"usage: {script} start|approve T|decline T|forge T|log|stop|mcp --agent N --state F", file=sys.stderr)
    return 2
