"""Run quality checks; report failures without claiming submission approval."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEEK = Path(__file__).resolve().parents[1]


def main() -> None:
    commands = [
        [sys.executable, "-m", "pip", "check"],
        [sys.executable, "-m", "ruff", "check", str(WEEK)],
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--check",
            str(WEEK / "scripts"),
            str(WEEK / "tests"),
        ],
        [sys.executable, "-m", "pytest", str(WEEK / "tests"), "-q"],
    ]
    failed = []
    for command in commands:
        print("RUN:", " ".join(command), flush=True)
        if subprocess.run(command, cwd=ROOT, check=False).returncode:
            failed.append(command)
    if failed:
        raise SystemExit(f"VALIDATION FAILED: {len(failed)} checks")
    print("AUTOMATED CHECKS PASSED; manual privacy and requirements review remain.")


if __name__ == "__main__":
    main()
