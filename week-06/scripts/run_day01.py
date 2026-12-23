"""Run local checks and select an existing, compatible interpreter."""

import os
import subprocess
import sys
from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
ENV = dict(
    os.environ,
    PYTHONPATH=str(WEEK / "src"),
    PYTHONUTF8="1",
    PYTHONDONTWRITEBYTECODE="1",
    ANONYMIZED_TELEMETRY="False",
)


def run(python: Path, *args: str, required: bool = True) -> bool:
    result = subprocess.run([str(python), *args], cwd=WEEK, env=ENV, check=False)
    if required and result.returncode:
        raise SystemExit(result.returncode)
    return result.returncode == 0


def main() -> None:
    current = Path(sys.executable)
    run(current, "-m", "day01.run")
    if run(
        current,
        "-c",
        "import importlib.util as u; raise SystemExit(int(not u.find_spec('ruff')))",
        required=False,
    ):
        run(
            current,
            "-m",
            "ruff",
            "check",
            "--isolated",
            "--no-cache",
            "src/day01",
            "tests/test_day01.py",
            "scripts/run_day01.py",
        )
    else:
        print("Ruff unavailable")
    tests = ("-m", "unittest", "discover", "-s", "tests", "-p", "test_day01.py", "-v")
    if run(
        current,
        "-c",
        "import importlib.util as u; raise SystemExit(int(not u.find_spec('pytest')))",
        required=False,
    ):
        run(
            current,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "tests/test_day01.py",
        )
    else:
        run(current, *tests)
    if "--check-only" in sys.argv:
        return
    old = Path.home() / "Vanna AI"
    candidates = [current, WEEK / ".venv/Scripts/python.exe"]
    candidates += sorted(old.glob("*/Scripts/python.exe"))
    probe = """
from importlib.metadata import version, PackageNotFoundError
try:
    print('Vanna', version('vanna'), 'SQLGlot', version('sqlglot'))
    if version('vanna') != '0.7.9':
        raise SystemExit('Requires legacy Vanna 0.7.9')
except PackageNotFoundError as exc:
    raise SystemExit(str(exc))
from day01.generator import Baseline
Baseline('CREATE TABLE order_items (sales REAL);')
"""
    for candidate in dict.fromkeys(candidates):
        if not candidate.is_file():
            continue
        print("Checking", candidate, flush=True)
        if run(candidate, "-c", probe, required=False):
            run(candidate, "-m", "pip", "check")
            run(candidate, *tests)
            run(candidate, "-m", "day01.run", "--live")
            return
    raise SystemExit(
        "BLOCKED: no compatible Vanna and SQLGlot environment. No installation made."
    )


if __name__ == "__main__":
    main()
