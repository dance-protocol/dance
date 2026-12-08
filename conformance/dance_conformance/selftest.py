"""Self-test: the suite must tell a good host from a bad one.

  python -m dance_conformance.selftest [--reference "<harness command>"] [--expect-fail ID ...]

It runs every check against
  controls/accept_all.py   a fake host that accepts everything
  controls/refuse_all.py   a fake host that refuses everything
  the reference dance master       if --reference or DANCE_REFERENCE_HARNESS is given
and passes only when
  1. both fakes fail the suite,
  2. every behaviour check is failed by at least one fake (no check passes
     a host that says yes to everything and also one that says no to
     everything), and
  3. the reference dance master has no failures, apart from checks named with
     --expect-fail (each is still printed).
"""

from __future__ import annotations

import argparse
import os
import shlex
import sys
from pathlib import Path

from .checks import CHECKS
from .runner import FAIL, Result, run, summary

HERE = Path(__file__).resolve().parents[1]


def control_command(name: str) -> str:
    return f"{shlex.quote(sys.executable)} {shlex.quote(str(HERE / 'controls' / name))}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dance_conformance.selftest")
    p.add_argument("--reference", default=os.environ.get("DANCE_REFERENCE_HARNESS"),
                   help="harness command for the reference dance master (or set DANCE_REFERENCE_HARNESS)")
    p.add_argument("--expect-fail", action="append", default=[], metavar="ID",
                   help="a check the reference dance master is known to fail; repeat for more")
    a = p.parse_args(argv)

    runs: dict[str, list[Result]] = {}
    for name in ("accept_all.py", "refuse_all.py"):
        print(f"running the suite against controls/{name} ...", file=sys.stderr)
        runs[name] = run(control_command(name))
    if a.reference:
        print("running the suite against the reference dance master ...", file=sys.stderr)
        runs["reference"] = run(a.reference)

    cols = list(runs)
    idw = max(len(c.id) for c in CHECKS)
    print(f"{'ID':<{idw}}  " + "  ".join(f"{c:<13}" for c in cols))
    for i, c in enumerate(CHECKS):
        print(f"{c.id:<{idw}}  " + "  ".join(f"{runs[col][i].result:<13}" for col in cols))
    print()

    problems: list[str] = []
    for name in ("accept_all.py", "refuse_all.py"):
        if summary(runs[name])[FAIL] == 0:
            problems.append(f"controls/{name} passed the suite")
    for i, c in enumerate(CHECKS):
        if c.interface:
            continue
        if all(runs[n][i].result != FAIL for n in ("accept_all.py", "refuse_all.py")):
            problems.append(f"{c.id}: neither fake host fails it")
    if "reference" in runs:
        for r in runs["reference"]:
            if r.result == FAIL:
                line = f"reference fails {r.id}: {r.why}"
                if r.id in a.expect_fail:
                    print(f"expected: {line}")
                else:
                    problems.append(line)
        for i in a.expect_fail:
            if not any(r.id == i and r.result == FAIL for r in runs["reference"]):
                problems.append(f"--expect-fail {i}, but the reference dance master does not fail it; drop the flag")
    else:
        print("reference dance master not run: pass --reference or set DANCE_REFERENCE_HARNESS")

    if problems:
        print("SELF-TEST FAILED")
        for line in problems:
            print(f"  {line}")
        return 1
    print("self-test passed: both fakes fail, every behaviour check catches at least one fake"
          + ((", and the reference dance master passes" + (" apart from --expect-fail checks" if a.expect_fail else ""))
             if "reference" in runs else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
