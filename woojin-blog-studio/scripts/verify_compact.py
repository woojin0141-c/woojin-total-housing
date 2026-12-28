"""
Compact CLI Verification Wrapper (`scripts/verify_compact.py`, v5.0 Week 1).
Prevents verbose test logs from inflating coding agent token context:
prints a 1-line `PASS` on success or concise failure tail on error.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent


def main() -> int:
    py = STUDIO_DIR / ".venv" / "Scripts" / "python.exe"
    py_cmd = str(py) if py.exists() else sys.executable
    args = sys.argv[1:] or ["-q"]

    proc = subprocess.run(
        [py_cmd, "-m", "pytest", *args],
        cwd=str(STUDIO_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    lines = [ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
    summary = lines[-1] if lines else f"rc={proc.returncode}"
    if proc.returncode == 0:
        print(f"PASS: {summary}")
        return 0
    print(f"FAIL (rc={proc.returncode}): {summary}")
    for ln in lines[-12:]:
        print("  ", ln)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
