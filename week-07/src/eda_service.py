import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKER_PY = ROOT / ".venv-eda" / "Scripts" / "python.exe"
WORKER = ROOT / "scripts" / "eda_worker.py"
MAX_PROFILE_ROWS = 10_000
MAX_REPORT_BYTES = 30 * 1024 * 1024
ENGINES = {"ydata", "sweetviz"}


def profile_sample(df):
    if df.empty:
        raise ValueError("Dataset is empty.")
    if len(df) <= MAX_PROFILE_ROWS:
        return df.copy()
    return df.sample(n=MAX_PROFILE_ROWS, random_state=74).sort_index().copy()


def overview(df):
    numeric = df.select_dtypes(include="number")
    categorical = df.select_dtypes(exclude="number")
    from chart_data import numeric_columns
    correlation_measures = df[numeric_columns(df)]
    return {
        "numeric": numeric.describe().T if not numeric.empty else pd.DataFrame(),
        "categorical": categorical.describe().T if not categorical.empty else pd.DataFrame(),
        "correlation": correlation_measures.corr(method="pearson") if correlation_measures.shape[1] > 1 else pd.DataFrame(),
        "missing": pd.DataFrame({"column": df.columns, "missing": df.isna().sum().values,
                                 "missing_pct": (df.isna().mean().values * 100).round(2)}),
        "duplicates": int(df.duplicated().sum()),
    }


def generate_report(df, engine, timeout=300):
    if engine not in ENGINES:
        raise ValueError("Unsupported profiling engine.")
    if not WORKER_PY.is_file():
        raise RuntimeError("The dedicated EDA environment is missing.")
    sample = profile_sample(df)
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="cia_eda_") as folder:
        base = Path(folder)
        # Data crosses the process boundary as JSON, never executable pickle.
        (base / "dataset.json").write_text(sample.to_json(orient="table", index=False, double_precision=15),
                                          encoding="utf-8")
        log = base / "worker.log"
        env = dict(os.environ, PYTHONUTF8="1", MPLBACKEND="Agg", OMP_NUM_THREADS="2",
                   MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", NUMBA_NUM_THREADS="2")
        try:
            with log.open("w", encoding="utf-8") as out:
                result = subprocess.run([str(WORKER_PY), str(WORKER), engine, str(base), str(len(df))],
                                        cwd=base, env=env, stdout=out, stderr=subprocess.STDOUT,
                                        timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"{engine} timed out after {timeout} seconds.") from exc
        if result.returncode:
            detail = log.read_text(encoding="utf-8", errors="replace")[-1800:]
            raise RuntimeError(f"{engine} report failed: {detail}")
        report = base / "report.html"
        if not report.is_file() or not 0 < report.stat().st_size <= MAX_REPORT_BYTES:
            raise RuntimeError("Report missing or exceeds 30 MiB.")
        raw = report.read_bytes()
        if b"<html" not in raw[:8192].lower():
            raise RuntimeError("Worker did not produce valid HTML.")
        meta = json.loads((base / "metadata.json").read_text(encoding="utf-8"))
        if meta["rows_profiled"] != len(sample) or meta["source_rows"] != len(df):
            raise RuntimeError("Profile row count mismatch.")
        meta.update(seconds=round(time.monotonic() - started, 2), bytes=len(raw))
        return raw, meta
