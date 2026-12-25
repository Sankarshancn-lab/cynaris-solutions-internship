"""MetricLoom • Week 12 M6. Run --verify before launching with Streamlit.
Keep M2–M5 alongside this file. Local single-analyst use only.
"""
import argparse
import atexit
import csv
import http.client
import json
import re
import sqlite3
import statistics
import sys
import tempfile
import threading
from contextlib import ExitStack, closing
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import p74_w12_m2 as m2
import p74_w12_m3 as m3
import p74_w12_m4 as m4
import p74_w12_m5 as m5

HERE = Path(__file__).resolve().parent
BASE = HERE / "capstone_review"
M5 = BASE / "m5_i13leo2n"
M4 = BASE / "m4_ns1gr_mq"
MODEL = "qwen2.5-coder:3b"
LABELS = ["Global business KPIs", "Sales and profit by region", "Profit by category",
          "Subcategory performance", "Region and category comparison", "Monthly sales trend",
          "Loss-making lines by region", "Average order value by region"]
HEADERS = [
    ["Lines", "Revenue", "Profit", "Orders", "Customers", "Units"],
    ["Region", "Revenue", "Profit", "Orders"],
    ["Category", "Revenue", "Profit", "Units"],
    ["Category", "Subcategory", "Revenue", "Profit"],
    ["Region", "Category", "Revenue", "Profit", "Units"],
    ["Month", "Revenue", "Profit", "Orders"],
    ["Region", "Loss lines", "Profit", "Revenue"],
    ["Region", "Average order value", "Customers"]]
SQL = [s.replace("FROM orders", "FROM order_items") for s in m2.WORKLOAD.values()]
REGION = "SELECT region, SUM(sales), SUM(profit), COUNT(DISTINCT order_id) FROM order_items WHERE region=? GROUP BY region"
EXAMPLES = ["What are the overall KPIs?", "Which region has the highest revenue?",
            "Which category is most profitable?", "Compare subcategory sales",
            "Compare categories by region", "Show monthly revenue",
            "Which regions have loss-making transactions?", "Average order value by region"]
check = m5.require


def prerequisites():
    root = HERE.parent
    check(HERE.name.lower() == "week-12", "Place this script in week-12.")
    m5.checked_path(root, M5, directory=True)
    for name in m5.OUTPUTS:
        check(m5.checked_path(M5, M5 / name).stat().st_size > 0, "Missing M5 output")
    ev = m5.read_json(M5 / "documentation_evidence.json")
    ctx = m5.verify_chain(root, M4)
    manifest = m5.read_csv(M5 / "evidence_manifest.csv")
    for r in manifest:
        r["bytes"] = int(r["bytes"])
    check(manifest == ctx["inventory"], "M5 manifest differs from current evidence.")
    check(all(ev[k] is True for k in ("evidence_chain_verified", "prior_evidence_unchanged",
                                     "source_bytes_unchanged")), "M5 evidence gate failed.")
    check(ev["head"] == ctx["head"] and ev["branch"] == ctx["branch"]
          and ev["source_sha256"] == ctx["events"]["M4"]["source_sha256"]
          and ev["performance"] == m5.performance(ctx) and m5.kpis_match(ev["kpis"])
          and ev["configuration_findings_open"] == len(ctx["findings"]), "M5 baseline mismatch.")
    return ctx, ev


class Audit(m4.AuditLog):
    """Retain only the latest local events. No prompts, SQL or result values."""
    def add(self, *args, **kwargs):
        with self.lock:
            if len(self.events) >= self.capacity:
                self.events.pop(0)
            super().add(*args, **kwargs)


class Platform:
    def __init__(self, source, digest):
        self.guard = m3.SourceGuard(source, digest)
        self.stack = ExitStack()
        self.lock = threading.RLock()
        self.cache = m3.ResultCache()
        self.cache.bind_version(digest)
        self.audit = Audit()
        try:
            with closing(m2.open_sqlite(source)) as src:
                projection, _ = m2.projection(src)
                m2.check_values(src, projection)
                db, self.settings, _ = self.stack.enter_context(m4.readonly_snapshot(src, projection))
            self.service = m4.SecureQueryService(db, self.guard.check, self.audit)
            self.guard.verify_hash()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.stack.close()

    def run(self, i, region=None):
        if type(i) is not int or not 0 <= i < len(SQL):
            raise ValueError("Unknown report.")
        if region is not None and i != 1:
            raise ValueError("The region filter applies to the regional report only.")
        sql, args = (REGION, (region,)) if region is not None else (SQL[i], ())
        start = perf_counter()
        with self.lock:
            self.guard.check()
            canonical = m4.validate_sql(sql, args)
            key = m3.Key(self.guard.version, "local-analyst", canonical, args)
            rows = self.cache.get(key)
            if rows is None:
                rows = self.service.execute(sql, args)
                self.cache.put(key, rows)
                status = "miss"
            else:
                self.audit.add("allow", "VALIDATED_CACHE_HIT", (perf_counter()-start)*1000, len(rows))
                status = "hit"
            self.guard.check()
            return rows, status, (perf_counter()-start)*1000


def local_request(method, route, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=45 if payload else 2)
    try:
        conn.request(method, route, body=json.dumps(payload) if payload else None,
                     headers={"Content-Type": "application/json"})
        r = conn.getresponse()
        if r.status != 200:
            raise ValueError("Local model unavailable")
        return json.loads(r.read(1000000))
    finally:
        conn.close()


def model_present():
    try:
        return MODEL in [x["name"] for x in local_request("GET", "/api/tags")["models"]]
    except Exception:
        return False


def route(question, use_llm=True, request=local_request):
    q = " ".join(question.lower().split())
    if not q or len(q) > 400:
        raise ValueError("Enter a question of up to 400 characters.")
    if use_llm:
        menu = "\n".join(f"{i}: {name}" for i, name in enumerate(LABELS))
        payload = {"model": MODEL, "stream": False, "format": "json",
                   "options": {"temperature": 0, "num_predict": 40},
                   "prompt": "Choose exactly one matching report. Respond with a JSON object with integer field id. "
                   "Return -1 for unsupported requests, writes, or unavailable filters.\n" + menu +
                   "\nQuestion: " + json.dumps(question)}
        try:
            answer = json.loads(request("POST", "/api/generate", payload)["response"])
            i = answer["id"]
            if type(i) is int and 0 <= i < len(SQL):
                return i, "Ollama · " + MODEL
        except Exception:
            pass
    for i, example in enumerate(EXAMPLES):
        if q.rstrip("?") == example.lower().rstrip("?"):
            return i, "Offline example matching"
    raise ValueError("No verified report match. Choose a sample or pick a report directly.")


def seasonal(rows):
    # Seasonal naive baseline. Only consecutive, ordered monthly data are accepted.
    def month_no(s):
        d = datetime.strptime(s, "%Y-%m")
        return d.year * 12 + d.month - 1
    months = [month_no(r[0]) for r in rows]
    check(len(months) >= 24 and all(y-x == 1 for x, y in zip(months, months[1:])),
          "Forecast needs at least 24 consecutive months.")
    sales = [float(r[1]) for r in rows]
    errors = [sales[i]-sales[i-12] for i in range(12, len(rows))]
    center = statistics.median(errors)
    mad = statistics.median(abs(v-center) for v in errors)
    flags = [(rows[i+12][0], sales[i+12], err) for i, err in enumerate(errors)
             if mad > 0 and abs(err-center) > 3.5 * 1.4826 * mad]
    pred = []
    for j in range(3):
        n = months[-1]+j+1
        pred.append((f"{n//12:04d}-{n%12+1:02d}", sales[-12+j]))
    return pred, statistics.mean(abs(e) for e in errors[-12:]), flags


def verify_service(app, source):
    tests = []
    with closing(m2.open_sqlite(source)) as s:
        proj, _ = m2.projection(s)
        for i, (name, sql) in enumerate(m2.WORKLOAD.items()):
            ref = s.execute(m2.sql_for(proj, sql)).fetchall()
            cold, a, _ = app.run(i)
            warm, b, _ = app.run(i)
            check((a,b) == ("miss","hit") and m2.same_results(ref,cold) and cold == warm,
                  name + " cache or SQLite parity failed.")
            tests.append(name + " SQLite / secure miss / hit")
    regions = app.run(1)[0]
    for r in regions[:2]:
        check(app.run(1,r[0])[0] == (r,), "Bound region mismatch.")
    tests.append("bound regional comparison")
    try:
        app.service.execute("SELECT * FROM order_items")
    except m4.PolicyError:
        tests.append("wildcard denied through M4")
    else:
        raise RuntimeError("Policy failed")
    check(any(e["decision"] == "deny" for e in app.audit.events), "Missing denial audit")
    check(all(route(q,False)[0] == i for i,q in enumerate(EXAMPLES)), "Offline examples failed")
    check(route("test",True,lambda *a: {"response": '{"id": 5}'})[0] == 5, "Model contract failed")
    tests.append("offline examples and simulated Ollama response")
    pred, mae, flags = seasonal(app.run(5)[0])
    check(len(pred)==3 and mae>=0, "Seasonal forecast failed")
    tests.append("seasonal baseline and anomaly calculation")
    app.guard.verify_hash()
    return tests


def self_test():
    with tempfile.TemporaryDirectory() as folder:
        p = Path(folder)/"sample.db"
        with closing(sqlite3.connect(p)) as c:
            c.execute("CREATE TABLE order_items(order_id TEXT,customer_id TEXT,order_date TEXT,region TEXT,category TEXT,sub_category TEXT,sales REAL,profit REAL,quantity INTEGER)")
            c.executemany("INSERT INTO order_items VALUES (?,?,?,?,?,?,?,?,?)",
                [(str(i),str(i),f"{2020+i//12}-{1+i%12:02d}-01",["East","West"][i%2],
                  "Tech","Phones",100+i,10 if i%2 else -2,1) for i in range(36)])
            c.commit()
        with closing(Platform(p,m2.sha256(p))) as app:
            tests = verify_service(app,p)
            with p.open("ab") as f:
                f.write(b"change")
            try:
                app.run(0)
            except RuntimeError:
                tests.append("stale source refused on cache hit")
            else:
                raise RuntimeError("Stale result served")
        print("SELF-TEST PASS |",len(tests),"checks on synthetic data")


def verify():
    ctx, ev = prerequisites()
    print("M5 CHAIN PASS | building secure snapshot",flush=True)
    with closing(Platform(ctx["source"], ev["source_sha256"])) as app:
        tests = verify_service(app,ctx["source"])
        check(m2.matches(dict(zip(m2.EXPECTED,app.run(0)[0][0])),m2.EXPECTED),"KPI mismatch")
        ai = "Offline examples only"
        if model_present():
            try:
                i, mode = route("Summarize sales by month", True)
                if i==5 and mode.startswith("Ollama"):
                    ai = "Live monthly intent passed"
                else:
                    ai = "Live intent mismatch or offline fallback"
            except ValueError:
                ai = "Model listed, live intent unverified"
        app.guard.verify_hash()
        data = dict(generated_utc=datetime.now(timezone.utc).isoformat(), branch=ctx["branch"],
                    head=ctx["head"],source_sha256=ev["source_sha256"],source_bytes_unchanged=True,
                    m5_sha256=m2.sha256(M5/"documentation_evidence.json"),tests=tests,
                    settings=app.settings,cache=app.cache.stats(),ollama=ai,
                    config_review_open=len(ctx["findings"]),ui_review_pending=True,
                    release_ready=False,service_checks_passed=True)
        events = list(app.audit.events)
    out = Path(tempfile.mkdtemp(dir=BASE,prefix="m6_"))
    (out/"integration_evidence.json").write_text(json.dumps(data,indent=2),encoding="utf8")
    (out/"audit.jsonl").write_text("".join(json.dumps(e)+"\n" for e in events),encoding="utf8")
    states = ["Verified"]*4+["Tests passed, configuration review open","Documentation verified",
             "Service checks passed, review UI and AI status","Pending","Pending"]
    (out/"TRACKER.md").write_text("# Week 12\n\n"+"\n".join(
        f"- {k} {name} — {state}" for (k,name),state in zip(m5.TRACKER,states)),encoding="utf8")
    (out/"DEMO.md").write_text("""# MetricLoom local rehearsal

From week-12 run `python -m streamlit run p74_w12_m6.py --server.address 127.0.0.1`.
Check overview totals. Ask the regional revenue example twice and inspect the selected report, result and cache status.
Change the regional filter. Inspect the forecast and historical error. Run the denial demo and inspect the audit log.
Capture the overview, report, forecast and denial as genuine screenshots after checking them.
The local model selects among eight registered reports. Offline matching supports the listed examples only.
Forecast uses last year's corresponding months. Flags use robust year-over-year deviations.
Scope is a local analyst session. M4 configuration review, visual checks and final QA remain open.
""",encoding="utf8")
    check(len(list(out.iterdir()))==4 and m5.read_json(out/"integration_evidence.json")==data,"Evidence check failed")
    print("M6 SERVICE PASS |",len(tests),"checks |",ai)
    print("Cache",data["cache"]," | configuration review open:",data["config_review_open"])
    print("SOURCE SHA-256 UNCHANGED | UI review pending |",out)


def ui():
    import streamlit as st
    import pandas as pd
    import plotly.express as px
    st.set_page_config(page_title="MetricLoom | Retail analytics",page_icon="📊",layout="wide")
    st.markdown("""<style>
    .block-container{max-width:1380px;padding-top:2.4rem}
    [data-testid="stMetric"]{padding:16px;border:1px solid #8393ac55;border-radius:14px}
    [data-testid="stMetricValue"]{font-size:1.63rem;font-weight:650}
    h1,h2,h3{letter-spacing:-.035em}
    </style>""",unsafe_allow_html=True)

    @st.cache_resource(show_spinner="Checking evidence and preparing the read-only data…")
    def shared():
        ctx, ev = prerequisites()
        obj = Platform(ctx["source"],ev["source_sha256"])
        atexit.register(obj.close)
        return obj,ev["configuration_findings_open"]

    app, pending = shared()
    app.guard.check()
    st.sidebar.title("MetricLoom")
    page = st.sidebar.radio("Workspace",["Overview","Ask & explore","Outlook","Audit"])
    st.sidebar.divider()
    st.sidebar.caption("Superstore  /  Local analyst")
    st.sidebar.caption("Read-only DuckDB · Source "+app.guard.version[:10])
    if pending:
        st.sidebar.warning(f"{pending} configuration item requires review before release.")
    def frame(i,region=None):
        rows,state,ms = app.run(i,region)
        return pd.DataFrame(rows,columns=HEADERS[i]),state,ms

    def chart(fig):
        fig.update_layout(height=320,margin=dict(t=20,l=5,b=10,r=10),
                          colorway=["#0bbaa6","#638bff","#e9a443"],hovermode="x unified")
        st.plotly_chart(fig,width="stretch")

    if page=="Overview":
        st.title("Sales overview")
        monthly = frame(5)[0]
        st.caption(f"{monthly.Month.iloc[0]} to {monthly.Month.iloc[-1]}  ·  All regions")
        d = frame(0)[0].iloc[0]
        cells = st.columns(4)
        for col, label, value in zip(cells,["Revenue","Profit","Orders","Profit margin"],
            [f"${d.Revenue:,.2f}",f"${d.Profit:,.2f}",f"{d.Orders:,.0f}",f"{d.Profit/d.Revenue:.2%}"]):
            col.metric(label,value)
        left,right = st.columns([1.7,1])
        with left:
            st.subheader("Monthly revenue")
            chart(px.area(monthly,x="Month",y="Revenue",labels={"Revenue":"Sales ($)"}))
        with right:
            st.subheader("Regional sales")
            region = frame(1)[0].sort_values("Revenue")
            chart(px.bar(region,x="Revenue",y="Region",orientation="h"))
        best = region.iloc[-1]
        st.info(f"{best.Region} leads with ${best.Revenue:,.2f} in sales ({best.Revenue/d.Revenue:.1%} of revenue).")
        st.subheader("Category performance")
        st.dataframe(frame(2)[0],hide_index=True,width="stretch")
    elif page=="Ask & explore":
        st.title("Ask & explore")
        available = model_present()
        st.caption("Local model listed · "+MODEL if available else "Offline mode · Choose an example or a registered report.")
        source = st.radio("Choose input",["Question","Report"],horizontal=True)
        if source=="Question":
            sample = st.selectbox("Example",EXAMPLES,index=1)
            q = st.text_input("Business question",sample,max_chars=400,key="prompt_"+str(EXAMPLES.index(sample)))
            use = st.checkbox("Use local Ollama to select a report",value=available,disabled=not available)
            if st.button("Find report",type="primary"):
                st.session_state.pop("picked",None)
                try:
                    with st.spinner("Selecting report…"):
                        st.session_state.picked=(q,*route(q,use))
                except ValueError as e:
                    st.warning(str(e))
            picked = st.session_state.get("picked")
            if not picked or picked[0]!=q:
                return
            _,i,method = picked
            st.caption(method+" · Check the selected report before interpreting the answer.")
        else:
            i=LABELS.index(st.selectbox("Report",LABELS))
        st.subheader(LABELS[i])
        region=None
        if i==1:
            selection = st.selectbox("Region",["All"]+[r[0] for r in app.run(1)[0]])
            if selection!="All":
                region=selection
        st.button("Run again")
        data,state,ms = frame(i,region)
        st.caption(f"{len(data)} rows · Cache {state} · {ms:.3f} ms for service lookup and retrieval")
        if i in (1,2,3,7):
            measure = {1:"Revenue",2:"Profit",3:"Revenue",7:"Average order value"}[i]
            group = "Subcategory" if i==3 else data.columns[0]
            data=data.sort_values(measure,ascending=False)
            top = data.iloc[0]
            st.success(f"Highest {measure.lower()} in this result: {top[group]} · ${top[measure]:,.2f}")
            chart(px.bar(data,x=group,y=measure))
        elif i==5:
            chart(px.line(data,x="Month",y=["Revenue","Profit"]))
        elif i==4:
            chart(px.bar(data,x="Region",y="Revenue",color="Category",barmode="group"))
        elif i==6:
            chart(px.bar(data,x="Region",y="Profit"))
        st.dataframe(data,hide_index=True,width="stretch")
        st.download_button("Export aggregate CSV",data.to_csv(index=False).encode("utf-8-sig"),
                           f"report_{i+1}.csv","text/csv")
        with st.expander("Approved query"):
            st.code(REGION if region else SQL[i],language="sql")
    elif page=="Outlook":
        st.title("Revenue outlook")
        rows=app.run(5)[0]
        try:
            pred,mae,flags=seasonal(rows)
        except RuntimeError as exc:
            st.warning(str(exc))
            return
        st.caption("Seasonal baseline · Each estimate uses the same month one year earlier, relative to the dataset end.")
        for col,(period,value) in zip(st.columns(3),pred):
            col.metric(period,f"${value:,.2f}")
        plot=pd.DataFrame([(r[0],r[1],"Observed") for r in rows[-15:]]+
                          [(rows[-1][0],rows[-1][1],"Forecast")]+[(m,v,"Forecast") for m,v in pred],
                          columns=["Month","Sales","Series"])
        chart(px.line(plot,x="Month",y="Sales",color="Series",markers=True))
        st.caption(f"Last 12 observed months · Mean absolute forecast error ${mae:,.2f}")
        st.subheader("Unusual year-over-year changes")
        st.caption("Historical screening uses 3.5 scaled median absolute deviations from the median change. Flags need investigation.")
        if flags:
            st.dataframe(pd.DataFrame(flags,columns=["Month","Sales","Change"]),hide_index=True)
        else:
            st.info("No flags returned by this rule.")
    else:
        st.title("Query audit")
        with app.lock:
            stats=app.cache.stats()
        for col,key in zip(st.columns(4),["hits","misses","entries","evictions"]):
            col.metric(key.title(),stats[key])
        st.caption("Session activity across this local process, including dashboard queries. The most recent 1,000 audit events are retained.")
        if st.button("Test blocked wildcard query"):
            try:
                with app.lock:
                    app.service.execute("SELECT * FROM order_items")
            except m4.PolicyError as exc:
                st.success("Denied by gateway · "+str(exc))
            else:
                st.error("Unexpected query acceptance. Stop the demo.")
        with app.lock:
            events=list(reversed(app.audit.events[-40:]))
        if events:
            st.dataframe(pd.DataFrame(events).drop(columns="event_id"),hide_index=True,width="stretch")
        with st.expander("Engine controls"):
            st.json(app.settings)


def main():
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx(suppress_warning=True) is not None:
        try:
            ui()
        except Exception as e:
            import streamlit as st
            st.error(f"Data unavailable ({type(e).__name__}). Stop the server and run --verify to check the source and evidence.")
        return
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    if args.self_test:
        self_test()
    else:
        verify()


if __name__=="__main__":
    main()
