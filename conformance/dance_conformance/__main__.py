"""python -m dance_conformance --harness "<command>" [--only ID ...] [--json] [--list]"""

from __future__ import annotations

import argparse
import json
import sys

from .checks import CHECKS
from .runner import FAIL, report, run, table


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dance_conformance",
                                description="Behaviour checks for a Dance v1 dance master, driven over MCP stdio.")
    p.add_argument("--harness", help="the harness command; the suite appends start, approve THREAD, ... (HARNESS.md)")
    p.add_argument("--only", action="append", metavar="ID", help="run only this check; repeat for more")
    p.add_argument("--json", action="store_true", help="print the full report as JSON (for CI)")
    p.add_argument("--list", action="store_true", help="list the checks and exit")
    a = p.parse_args(argv)

    if a.list:
        for c in CHECKS:
            tag = " (optional)" if c.optional else ""
            print(f"{c.id}{tag}\n  tests:   {c.rule}\n  control: {c.control}")
        return 0
    if not a.harness:
        p.error("--harness is required")
    known = {c.id for c in CHECKS}
    unknown = sorted(set(a.only or []) - known)
    if unknown:
        p.error(f"unknown check id(s): {', '.join(unknown)}; see --list")

    def progress(r: object) -> None:
        if not a.json:
            print(f"  {getattr(r, 'id')}: {getattr(r, 'result')} ({getattr(r, 'seconds')} s)", file=sys.stderr)

    results = run(a.harness, a.only, progress)
    if a.json:
        print(json.dumps(report(results, a.harness), indent=1))
    else:
        print(table(results))
    return 1 if any(r.result == FAIL for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
