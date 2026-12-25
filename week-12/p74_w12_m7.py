"""MetricLoom M6 recovery and M7 QA. Python 3.11, Windows CMD.
--prepare creates a dedicated local environment outside Git.
--qa runs M6 verification and Streamlit AppTest. No Git writes or submission.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from importlib import metadata

HERE = Path(__file__).resolve().parent
BASE = HERE / "capstone_review"
APP = HERE / "p74_w12_m6.py"
ENV = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MetricLoom" / "w12-py311"
PY = ENV / "Scripts" / "python.exe"
PACKAGES = ["streamlit>=1.52,<2", "plotly>=6,<7", "pandas>=2.2,<3",
            "duckdb==2.0.1", "sqlglot==30.40.0"]
M5 = BASE / "m5_i13leo2n" / "documentation_evidence.json"


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*cmd):
    subprocess.run([str(x) for x in cmd], cwd=HERE, check=True)


def prepare():
    need(os.name == "nt" and sys.version_info[:2] == (3,11),
         "Run --prepare from the Windows Python 3.11 project interpreter.")
    need("LOCALAPPDATA" in os.environ, "LOCALAPPDATA missing.")
    if not PY.exists():
        need(not ENV.exists() or not any(ENV.iterdir()), "Dedicated environment folder is incomplete. Inspect it before retrying.")
        run(sys.executable, "-m", "venv", ENV)
    run(PY, "-c", "import sys; from pathlib import Path; sys.exit(0 if sys.version_info[:2]==(3,11) and Path(sys.prefix).resolve()==Path(sys.argv[1]).resolve() and sys.prefix!=sys.base_prefix else 1)", ENV)
    run(PY, "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
        "--only-binary=:all:", *PACKAGES)
    run(PY, "-m", "pip", "check")
    run(PY, "-c", "import streamlit, plotly, pandas, sqlglot, duckdb; from streamlit.testing.v1 import AppTest; print('STREAMLIT IMPORT PASS',streamlit.__version__)")
    print("Ready:", PY)


def ui_checks(kpis, passed):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(APP), default_timeout=180)

    def screen(title):
        app.run(timeout=180)
        need(not app.exception and not app.error, "Streamlit error on " + title)
        need(title in [t.value for t in app.title], "Missing screen: " + title)

    def mark(label):
        print("PASS |", label, flush=True)
        passed.append(label)

    screen("Sales overview")
    actual = {m.label: m.value for m in app.metric}
    expected = {"Revenue": "${:,.2f}".format(kpis["revenue"]),
                "Profit": "${:,.2f}".format(kpis["profit"]),
                "Orders": "{:,}".format(kpis["orders"]),
                "Profit margin": "{:.2%}".format(kpis["profit"]/kpis["revenue"])}
    need(all(actual.get(k) == v for k,v in expected.items()), "Overview KPI display mismatch")
    need(len(app.get("plotly_chart")) >= 2 and len(app.dataframe) >= 1, "Overview charts/table missing")
    mark("Overview KPI reconciliation and charts")
    app.sidebar.radio[0].set_value("Ask & explore")
    screen("Ask & explore")
    if app.checkbox[0].value:
        app.checkbox[0].uncheck()
    app.button[0].click()
    screen("Ask & explore")
    need(app.success and app.dataframe and any("Offline example" in c.value for c in app.caption),
         "Offline example failed")
    mark("Offline question returns regional report")
    next(r for r in app.radio if r.label=="Choose input").set_value("Report")
    screen("Ask & explore")
    options = list(app.selectbox[0].options)
    need(len(options) == 8, "Eight registered reports expected")
    for i, label in enumerate(options):
        app.selectbox[0].select(label)
        screen("Ask & explore")
        need(app.dataframe and len(app.dataframe[0].value)>0, "Report empty: "+label)
        need(len(app.get("download_button")) == 1, "Missing export control")
        if i==1:
            selector = app.selectbox[1]
            region = selector.options[1]
            selector.select(region)
            screen("Ask & explore")
            frame = app.dataframe[0].value
            need(list(frame["Region"]) == [region], "Region filter mismatch")
            next(b for b in app.button if b.label=="Run again").click()
            screen("Ask & explore")
            need(any("Cache hit" in c.value for c in app.caption)
                 and frame.equals(app.dataframe[0].value), "Repeat request cache parity failed")
            mark("Bound regional filter and cache-hit parity")
        mark(label + " and export control")
    app.sidebar.radio[0].set_value("Outlook")
    screen("Revenue outlook")
    need(len(app.metric)==3 and app.get("plotly_chart") and
         any("Mean absolute" in c.value for c in app.caption), "Forecast output missing")
    mark("Three forecast months, historical error and chart")
    app.sidebar.radio[0].set_value("Audit")
    screen("Query audit")
    app.button[0].click()
    screen("Query audit")
    need(any("Denied by gateway" in x.value for x in app.success), "Denial demonstration failed")
    log = app.dataframe[0].value
    need("deny" in set(log["decision"]) and set(log.columns)=={"utc","decision","reason","elapsed_ms","result_rows"},
         "Audit denial missing or unexpected fields")
    mark("Gateway denial and redacted audit table")


def qa():
    import p74_w12_m6 as m6
    import p74_w12_m5 as m5
    need(BASE.resolve().parent == HERE and not BASE.is_symlink(), "Unexpected output location")
    prior = set(BASE.glob("m6_*"))
    print("Checking M6 with",sys.executable,flush=True)
    run(sys.executable,"-B",APP,"--self-test")
    run(sys.executable,"-B",APP,"--verify")
    new = set(BASE.glob("m6_*")) - prior
    need(len(new)==1, "Could not identify one fresh M6 verification folder.")
    folder = new.pop()
    result = m5.read_json(folder/"integration_evidence.json")
    ctx, doc = m6.prerequisites()
    need(result["service_checks_passed"] is True and len(result["tests"])>=12
         and result["source_bytes_unchanged"] is True and result["source_sha256"]==doc["source_sha256"]
         and result["m5_sha256"]==m5.hash_file(M5), "Fresh M6 evidence failed validation")
    out = Path(tempfile.mkdtemp(prefix="m7_",dir=BASE))
    print("M7 evidence:",out,flush=True)
    data = {"utc":datetime.now(timezone.utc).isoformat(),"branch":ctx["branch"],"head":ctx["head"],
            "m6_run":folder.name,"m6_sha256":m5.hash_file(APP),"m6_checks":len(result["tests"]),
            "ai_status":result["ollama"],"config_findings_open":len(ctx["findings"]),
            "versions":{p:metadata.version(p) for p in ["streamlit","plotly","pandas","duckdb","sqlglot"]},
            "automated_ui_pass":False,"passed":[],"screenshots_reviewed":False,
            "source_rechecked":False,"release_ready":False}
    try:
        ui_checks(doc["kpis"],data["passed"])
        m5.recheck_inputs(ctx,HERE.parent)
        need(m5.hash_file(APP)==data["m6_sha256"],"M6 code changed during run")
        data.update(automated_ui_pass=True,source_rechecked=True)
    except Exception as exc:
        data["failure_type"]=type(exc).__name__
        raise
    finally:
        state="Passed" if data["automated_ui_pass"] else "Incomplete"
        (out/"qa_evidence.json").write_text(json.dumps(data,indent=2),encoding="utf8")
        (out/"requirements-tested.txt").write_text("".join(f"{k}=={v}\n" for k,v in data["versions"].items()),encoding="utf8")
        (out/"TRACKER.md").write_text(f"""# MetricLoom · Week 12
- M0–M3 verified
- M4 tests verified, {len(ctx['findings'])} configuration findings pending review
- M5 documentation verified
- M6 service tests passed, model status: {result['ollama']}
- M7 automation: {state}. Manual visual, CSV content and live AI review pending.
- M8 GitHub and portal submission pending

## Manual review
- [ ] Check readable charts and labels on Overview, Ask & explore, Outlook and Audit.
- [ ] Check the downloaded regional CSV against the visible report.
- [ ] Confirm the live model identifies a monthly sales question. Record offline fallback separately.
- [ ] Capture genuine screenshots without sensitive details.
- [ ] Inspect the flagged Week 8 test locally and record disposition without copying credentials.
- [ ] Check branch and scoped staging before submission.
""",encoding="utf8")
    print("M7 AUTOMATED QA PASS |",len(data["passed"]),"UI checks | source unchanged")
    print("AI:",data["ai_status"],"| open configuration findings:",data["config_findings_open"])
    print("Manual visual and release review pending. Evidence:",out)


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    mode=args.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--qa",action="store_true")
    options=args.parse_args()
    try:
        need(APP.is_file() and M5.is_file(), "Save M7 in week-12 alongside M6 and the previous evidence.")
        prepare() if options.prepare else qa()
    except Exception as exc:
        print("STOPPED:",type(exc).__name__,str(exc),file=sys.stderr)
        sys.exit(1)
