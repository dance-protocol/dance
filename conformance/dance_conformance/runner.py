"""Run checks against a harness and report."""

from __future__ import annotations

import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from . import SPEC_VERSION, __version__
from .checks import CHECKS, Check, Ctx, Fail
from .harness import Floor, Harness, HarnessError, NotApplicable
from .mcp import McpError

PASS, FAIL, NA = "pass", "fail", "n/a"


@dataclass
class Result:
    id: str
    title: str
    rule: str
    control: str
    result: str
    why: str
    optional: bool
    seconds: float
    notes: list[str] = field(default_factory=list)


def run_check(c: Check, command: str) -> Result:
    state_dir = tempfile.mkdtemp(prefix="dance-conf-")
    harness = Harness(command, state_dir)
    t0 = time.monotonic()
    notes: list[str] = []
    floor: Floor | None = None
    try:
        floor = Floor(harness)
        ctx = Ctx(floor, harness)
        try:
            why = c.fn(ctx)
            result = PASS
        finally:
            notes = ctx.notes
    except Fail as exc:
        result, why = FAIL, str(exc)
    except NotApplicable as exc:
        if c.optional:
            result, why = NA, str(exc)
        else:
            result, why = FAIL, f"required check, but {exc}"
    except (HarnessError, McpError) as exc:
        result, why = FAIL, f"error: {exc}"
    except Exception as exc:  # a bug in the suite or a wildly wrong answer; never hide it
        result, why = FAIL, f"error: {type(exc).__name__}: {exc}"
    finally:
        if floor is not None:
            problem = floor.close()
            if problem:
                notes.append(f"stop: {problem}")
        shutil.rmtree(state_dir, ignore_errors=True)
    return Result(c.id, c.title, c.rule, c.control, result, " ".join(why.split()), c.optional,
                  round(time.monotonic() - t0, 2), notes)


def run(command: str, only: list[str] | None = None,
        progress: Callable[[Result], None] | None = None) -> list[Result]:
    selected = [c for c in CHECKS if not only or c.id in only]
    out = []
    for c in selected:
        r = run_check(c, command)
        out.append(r)
        if progress:
            progress(r)
    return out


def summary(results: list[Result]) -> dict[str, int]:
    return {k: sum(1 for r in results if r.result == k) for k in (PASS, FAIL, NA)}


def report(results: list[Result], command: str) -> dict[str, Any]:
    s = summary(results)
    return {
        "suite": "dance-conformance",
        "suite_version": __version__,
        "spec": SPEC_VERSION,
        "harness": command,
        "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": s,
        "conformant": s[FAIL] == 0,
        "results": [asdict(r) for r in results],
    }


def table(results: list[Result], width: int = 110) -> str:
    idw = max([len("ID")] + [len(r.id) for r in results])
    lines = [f"{'ID':<{idw}}  {'RESULT':<6}  WHY", f"{'-' * idw}  {'-' * 6}  {'-' * 3}"]
    for r in results:
        why = r.why if len(r.why) <= width else r.why[: width - 3] + "..."
        lines.append(f"{r.id:<{idw}}  {r.result:<6}  {why}")
    s = summary(results)
    lines.append("")
    lines.append(f"{s[PASS]} pass, {s[FAIL]} fail, {s[NA]} not applicable"
                 + ("" if s[FAIL] else "  (no failures)"))
    return "\n".join(lines)
