import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_workspace import load_csv  # noqa: E402
from eda_service import generate_report, overview  # noqa: E402

path = ROOT.parent / "data" / "processed" / "superstore_cleaned.csv"
df = load_csv(path.read_bytes(), path.name)
out = ROOT / "outputs" / "eda"
out.mkdir(parents=True, exist_ok=True)
results = {}
for engine in ("ydata", "sweetviz"):
    print("Generating real", engine, "report on", df.shape, flush=True)
    try:
        html, meta = generate_report(df, engine)
        (out / (engine + "_superstore.html")).write_bytes(html)
        results[engine] = dict(meta, passed=True, report=str(out / (engine + "_superstore.html")))
        print("PASS", json.dumps(results[engine]), flush=True)
    except Exception as exc:
        results[engine] = {"passed": False, "error": str(exc)}
        print("FAIL", engine, str(exc), flush=True)
summary = overview(df)
results["dataset"] = {"rows": len(df), "columns": len(df.columns),
                      "missing": int(summary["missing"]["missing"].sum()),
                      "duplicates": summary["duplicates"]}
(ROOT / "reports" / "m2_live.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
raise SystemExit(0 if all(results[e]["passed"] for e in ("ydata", "sweetviz")) else 1)
