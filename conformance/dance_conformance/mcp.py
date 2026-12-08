"""A small MCP client for stdio servers: JSON-RPC 2.0, one message per line.

It speaks only what the suite needs: initialize, notifications/initialized,
tools/list and tools/call. Requests may overlap (a `watch` can wait while
another call runs on another session); answers are matched by id.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from typing import Any

from . import __version__

PROTOCOL_VERSION = "2025-06-18"


class McpError(Exception):
    """The server broke the protocol, died, or did not answer in time."""


@dataclass
class ToolResult:
    """What one tools/call returned.

    ok      False when the call was refused: isError true, or a JSON-RPC error.
    data    The answer as an object: structuredContent if the server sent
            one, else the first text content parsed as JSON, else None.
    text    The text content, joined (the refusal reason when ok is False).
    """

    ok: bool
    data: dict[str, Any] | None
    text: str
    raw: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return (self.data or {}).get(key, default)


class McpSession:
    def __init__(self, argv: list[str], name: str, env: dict[str, str] | None = None) -> None:
        if not argv or not all(isinstance(a, str) for a in argv):
            raise McpError(f"{name}: argv must be a non-empty list of strings")
        self.name = name
        self.argv = argv
        self._err = tempfile.TemporaryFile()
        try:
            self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._err,
                                         env=env, start_new_session=True)
        except OSError as exc:
            raise McpError(f"{name}: could not start {argv[0]}: {exc}") from None
        self._next = 0
        self._write = threading.Lock()
        self._waiting: dict[int, queue.Queue[dict[str, Any]]] = {}
        self._wlock = threading.Lock()
        self._closed = False
        self._reader = threading.Thread(target=self._read, name=f"mcp-{name}", daemon=True)
        self._reader.start()
        self.server_info: dict[str, Any] = {}
        self.tools: list[dict[str, Any]] = []

    # ── transport ──────────────────────────────────────────────────────────
    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                continue  # not ours to answer; the server's own noise
            if not isinstance(msg, dict) or "id" not in msg or "method" in msg:
                continue  # notifications and server requests are ignored
            with self._wlock:
                q = self._waiting.get(msg["id"])
            if q is not None:
                q.put(msg)
        with self._wlock:
            for q in self._waiting.values():
                q.put({"_eof": True})

    def stderr_tail(self, n: int = 600) -> str:
        try:
            self._err.seek(0)
            data = self._err.read().decode("utf-8", "replace")
        except (OSError, ValueError):
            return ""
        return data[-n:].strip()

    def _send(self, msg: dict[str, Any]) -> None:
        if self.proc.poll() is not None:
            raise McpError(f"{self.name}: server exited ({self.proc.returncode}): {self.stderr_tail()}")
        data = (json.dumps(msg) + "\n").encode("utf-8")
        with self._write:
            try:
                assert self.proc.stdin is not None
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError) as exc:
                raise McpError(f"{self.name}: could not write to the server: {exc}") from None

    def request(self, method: str, params: dict[str, Any] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        with self._wlock:
            self._next += 1
            rid = self._next
            q: queue.Queue[dict[str, Any]] = queue.Queue()
            self._waiting[rid] = q
        try:
            msg: dict[str, Any] = {"jsonrpc": "2.0", "id": rid, "method": method}
            if params is not None:
                msg["params"] = params
            self._send(msg)
            try:
                reply = q.get(timeout=timeout)
            except queue.Empty:
                raise McpError(f"{self.name}: no answer to {method} within {timeout:.0f} s") from None
            if reply.get("_eof"):
                raise McpError(f"{self.name}: server closed its output during {method}: {self.stderr_tail()}")
            return reply
        finally:
            with self._wlock:
                self._waiting.pop(rid, None)

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    # ── MCP ────────────────────────────────────────────────────────────────
    def initialize(self, timeout: float = 30.0) -> dict[str, Any]:
        reply = self.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "dance-conformance", "version": __version__},
        }, timeout=timeout)
        if "error" in reply or not isinstance(reply.get("result"), dict):
            raise McpError(f"{self.name}: initialize failed: {reply.get('error')}")
        self.server_info = reply["result"]
        self.notify("notifications/initialized")
        listed = self.request("tools/list", {}, timeout=timeout)
        if "error" in listed or not isinstance((listed.get("result") or {}).get("tools"), list):
            raise McpError(f"{self.name}: tools/list failed: {listed.get('error')}")
        self.tools = listed["result"]["tools"]
        return self.server_info

    def call(self, tool: str, arguments: dict[str, Any], timeout: float = 40.0) -> ToolResult:
        reply = self.request("tools/call", {"name": tool, "arguments": arguments}, timeout=timeout)
        if "error" in reply:
            err = reply.get("error") or {}
            return ToolResult(False, None, str(err.get("message", err)), reply)
        result = reply.get("result")
        if not isinstance(result, dict):
            raise McpError(f"{self.name}: tools/call {tool} returned no result object")
        texts = [c.get("text", "") for c in result.get("content", []) or []
                 if isinstance(c, dict) and c.get("type") == "text"]
        text = "\n".join(t for t in texts if isinstance(t, str))
        data = result.get("structuredContent") if isinstance(result.get("structuredContent"), dict) else None
        if data is None and texts:
            try:
                parsed = json.loads(texts[0])
                data = parsed if isinstance(parsed, dict) else None
            except ValueError:
                data = None
        return ToolResult(not result.get("isError", False), data, text, result)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        try:
            self._err.close()
        except OSError:
            pass


def child_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env.update(extra or {})
    return env
