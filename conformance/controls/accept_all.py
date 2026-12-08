#!/usr/bin/env python3
"""Negative control: a fake host that accepts everything. It must fail the suite.

  python -m dance_conformance --harness "python3 controls/accept_all.py"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _fake import harness  # noqa: E402

if __name__ == "__main__":
    sys.exit(harness("accept", str(Path(__file__).resolve()), sys.argv[1:]))
