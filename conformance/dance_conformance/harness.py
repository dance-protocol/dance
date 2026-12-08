"""Talking to the implementer's harness (the protocol is in HARNESS.md)."""

from __future__ import annotations

import json
import shlex
import subprocess
from typing import Any

from .mcp import McpSession, child_env

ROLES = ("a", "b")


class HarnessError(Exception):
    """The harness failed: non-zero exit, no JSON, or a malformed answer."""


class NotApplicable(Exception):
    """The harness says this feature does not apply to its host."""


class Harness:
    def __init__(self, command: str, state_dir: str, timeout: float = 120.0) -> None:
        self.argv = shlex.split(command)
        if not self.argv:
            raise HarnessError("empty harness command")
        self.state_dir = state_dir
        self.timeout = timeout

    def env(self) -> dict[str, str]:
        return child_env({"DANCE_CONFORMANCE_STATE": self.state_dir})

    def run(self, sub: str, *args: str) -> dict[str, Any]:
        try:
            p = subprocess.run(self.argv + [sub, *args], capture_output=True, text=True, timeout=self.timeout,
                               env=self.env())
        except subprocess.TimeoutExpired:
            raise HarnessError(f"harness {sub} took longer than {self.timeout:.0f} s") from None
        except OSError as exc:
            raise HarnessError(f"could not run the harness: {exc}") from None
        if p.returncode != 0:
            tail = (p.stderr or p.stdout).strip()[-400:]
            raise HarnessError(f"harness {sub} exited {p.returncode}: {tail}")
        out = parse_one_object(p.stdout)
        if out is None:
            raise HarnessError(f"harness {sub} printed no JSON object: {p.stdout.strip()[-200:]!r}")
        if "not_applicable" in out:
            raise NotApplicable(f"harness: {sub} does not apply ({out['not_applicable']})")
        return out

    def decide(self, sub: str, thread: str) -> dict[str, Any]:
        out = self.run(sub, thread)
        if not isinstance(out.get("ok"), bool):
            raise HarnessError(f"harness {sub} must print {{\"ok\": true|false}}, got {out}")
        return out


def parse_one_object(stdout: str) -> dict[str, Any] | None:
    """The whole output as one JSON object; failing that, the last line that is one."""
    text = stdout.strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        pass
    for line in reversed(text.splitlines()):
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _argv(value: Any, what: str) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(x, str) for x in value):
        raise HarnessError(f"start: {what} must be a non-empty list of strings")
    return value


class Floor:
    """One fresh floor for one check: `start`, MCP sessions for the agents,
    and `stop` at the end, whatever happened."""

    def __init__(self, harness: Harness) -> None:
        self.harness = harness
        self.sessions: list[McpSession] = []
        self.started = False
        spec = harness.run("start")
        self.started = True
        try:
            self._read_spec(spec)
        except Exception:
            self.close()
            raise

    def _read_spec(self, spec: dict[str, Any]) -> None:
        agents = spec.get("agents")
        if not isinstance(agents, dict) or not all(r in agents for r in ROLES):
            raise HarnessError('start must print {"agents": {"a": [...], "b": [...]}, ...}')
        self.argv = {r: _argv(agents[r], f"agents.{r}") for r in ROLES}
        op = spec.get("operator")
        self.operator_argv = _argv(op, "operator") if op is not None else None
        auditor = spec.get("auditor")
        self.auditor_argv = _argv(auditor, "auditor") if auditor is not None else None
        self.single_subjects = spec.get("single_subjects") is True
        runtimes = spec.get("runtimes") or {}
        self.runtimes = {k: v for k, v in runtimes.items() if isinstance(k, str) and isinstance(v, str)}
        self._main: dict[str, McpSession] = {}

    def session(self, role: str) -> McpSession:
        """The main MCP session for role a, b, operator or auditor (opened on first use)."""
        if role not in self._main:
            self._main[role] = self.new_session(role)
        return self._main[role]

    def new_session(self, role: str) -> McpSession:
        """Another MCP server process for the same runtime (same argv)."""
        if role == "operator":
            if self.operator_argv is None:
                raise NotApplicable("the harness gives no operator runtime")
            argv = self.operator_argv
        elif role == "auditor":
            if self.auditor_argv is None:
                raise NotApplicable("the harness gives no auditor runtime")
            argv = self.auditor_argv
        else:
            argv = self.argv[role]
        s = McpSession(argv, role, env=self.harness.env())
        self.sessions.append(s)
        s.initialize()
        return s

    def close(self) -> str | None:
        for s in self.sessions:
            s.close()
        if self.started:
            try:
                self.harness.run("stop")
            except (HarnessError, NotApplicable) as exc:
                return str(exc)
        return None
