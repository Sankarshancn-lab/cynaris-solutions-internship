import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chart_data import chart_table, make_chart  # noqa: E402
from chart_renderers import echarts_options, plotly_figure  # noqa: E402
from data_workspace import load_csv, safe_csv  # noqa: E402

path = ROOT.parent / "data" / "processed" / "superstore_cleaned.csv"
df = load_csv(path.read_bytes(), path.name)
out = ROOT / "outputs" / "charts"
out.mkdir(parents=True, exist_ok=True)
cases = [
    ("Bar", "region", "sales"), ("Line", "order_date", "sales"),
    ("Scatter", "sales", "profit"), ("Histogram", "sales", None),
    ("Box", "region", "profit"), ("Heatmap", None, None),
    ("Donut", "category", "sales"), ("Treemap", "category", "sales"),
]
results = {}
for kind, x, y in cases:
    try:
        s = make_chart(df, kind, x, y)
        f, opt = plotly_figure(s), echarts_options(s)
        if kind in {"Bar", "Line", "Donut", "Treemap"}:
            assert math.isclose(sum(s["values"]), float(df.sales.sum()), abs_tol=.001)
            if kind == "Line":
                assert len(s["labels"]) == 48
            if kind == "Bar":
                assert dict(zip(s["labels"], s["values"])) == df.groupby("region").sales.sum().to_dict()
        if kind in {"Bar", "Line", "Histogram"}:
            assert list(f.data[0].y) == opt["series"][0]["data"] == s["values"]
        if kind == "Histogram":
            assert sum(s["values"]) == len(df)
        if kind in {"Donut", "Treemap"}:
            assert list(f.data[0].values) == [i["value"] for i in opt["series"][0]["data"]]
        if kind == "Scatter":
            assert len(s["points"]) == 1000
            assert [[a,b] for a,b in zip(f.data[0].x, f.data[0].y)] == opt["series"][0]["data"]
        if kind == "Box":
            assert list(f.data[0].median) == [p[2] for p in opt["series"][0]["data"]]
            assert all(math.isclose(box[2], df[df.region == lab].profit.median()) for lab, box in zip(s["labels"], s["boxes"]))
        if kind == "Heatmap":
            i, j = s["labels"].index("sales"), s["labels"].index("profit")
            assert np.isclose(s["matrix"][i][j], df.sales.corr(df.profit))
        f.write_html(str(out / (kind.lower() + "_plotly.html")), include_plotlyjs=True)
        (out / (kind.lower() + "_echarts.json")).write_text(json.dumps(opt, allow_nan=False), encoding="utf-8")
        (out / (kind.lower() + "_data.csv")).write_bytes(safe_csv(chart_table(s)))
        results[kind] = {"passed": True, "chart_title": s["title"], "rows": len(df), "note": s["note"]}
    except Exception as exc:
        results[kind] = {"passed": False, "error": str(exc)}
    print(kind, json.dumps(results[kind]), flush=True)
(ROOT / "reports" / "m3_live.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print("M3 CHARTS:", sum(x["passed"] for x in results.values()), "/", len(results), flush=True)
raise SystemExit(0 if all(x["passed"] for x in results.values()) else 1)
