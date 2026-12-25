"""Generate the end-to-end demo using a real Groq narrative and action ranking."""
import hashlib
import json
import sys
import tempfile
import time
import zipfile
from getpass import getpass
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "week-07/src"))
sys.path.insert(0, str(ROOT / "src"))
from data_workspace import load_csv  # noqa: E402
from metricloom_reporting.groq_service import generate  # noqa: E402
from metricloom_reporting.insights import (  # noqa: E402
    SAMPLE_CSV_HASH,
    SAMPLE_DB_HASH,
    file_sha256,
    from_frame,
    from_industries,
)
from metricloom_reporting.recommendations import recommend  # noqa: E402
from metricloom_reporting.report_service import export_pptx, make_payload  # noqa: E402
from sql_catalog import DB, connect_readonly  # noqa: E402


def main():
    csv = ROOT.parent / "data/processed/superstore_cleaned.csv"
    before = (file_sha256(csv), file_sha256(DB))
    if before != (SAMPLE_CSV_HASH, SAMPLE_DB_HASH):
        raise SystemExit("BLOCKED: approved sample fingerprints changed.")
    if input("Approve sending only verified Superstore aggregates and action candidates to Groq? Type YES: ").strip() != "YES":
        raise SystemExit("Cancelled. No cloud requests sent.")
    key = getpass("Groq API key (hidden): ").strip()
    if not key:
        raise SystemExit("Key not supplied.")
    started = time.monotonic()
    raw = csv.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SAMPLE_CSV_HASH:
        raise SystemExit("BLOCKED: sample changed during read.")
    df = load_csv(raw, csv.name)
    context = from_frame(df, sample_verified=True)
    summary = generate(context, request_cloud=True, consent=True, api_key=key)
    print("Superstore executive summary:", summary.source, "|", summary.status, flush=True)
    actions = recommend(context, request_cloud=True, consent=True, api_key=key)
    print("Superstore recommendations:", actions.source, "|", actions.status, flush=True)
    print("Validated actions:", len(actions.actions))
    live = summary.source == "Groq AI-selected narrative" and actions.source == "Groq AI-ranked recommendations"
    report = export_pptx(make_payload(context, df, summary=summary, recommendations=actions))
    folder = Path(tempfile.mkdtemp(prefix="metricloom-m5-"))
    path = folder / "metricloom_superstore_demo.pptx"
    path.write_bytes(report)
    (folder / "executive_summary.md").write_text(summary.text, encoding="utf-8")
    (folder / "recommendations.md").write_text(actions.markdown(), encoding="utf-8")
    with zipfile.ZipFile(BytesIO(report)) as archive:
        names = archive.namelist()
        slide_names = [n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
        charts = [n for n in names if n.startswith("ppt/charts/chart") and n.endswith(".xml")]
        slide_text = b"".join(archive.read(n) for n in slide_names)
        assert summary.source.encode() in slide_text and actions.source.encode() in slide_text
    print("Superstore presentation:", path)
    print("Slides:", len(slide_names), "| Editable charts:", len(charts))

    conn = connect_readonly()
    try:
        columns = {row[1].casefold(): row[1] for row in conn.execute('PRAGMA table_info("nse500_companies")')}
        field = columns["industry"].replace('"', '""')
        counts = conn.execute(f'SELECT "{field}", COUNT(*) FROM "nse500_companies" '
                              f'WHERE "{field}" IS NOT NULL GROUP BY "{field}"').fetchall()
    finally:
        conn.close()
    nse = from_industries(counts, sample_verified=True)
    nse_report = export_pptx(make_payload(nse, counts=counts))
    nse_path = folder / "metricloom_nse500_demo.pptx"
    nse_path.write_bytes(nse_report)
    nse_metrics = {e.id: e.value for e in nse.evidence}
    assert nse_metrics["companies"] == 500 and nse_metrics["industries"] == 20
    print("NSE 500 local demo:", nse_metrics["companies"], "company records;",
          nse_metrics["industries"], "industries;", nse_path)
    # Check a compatible "uploaded" frame without sharing private data.
    upload = from_frame(df.head(5), sample_verified=False)
    blocked = generate(upload, request_cloud=True, consent=True, api_key=key,
                       transport=lambda *_: (_ for _ in ()).throw(AssertionError("Unexpected cloud request")))
    assert blocked.source == "Deterministic fallback" and not upload.cloud_allowed
    unchanged = before == (file_sha256(csv), file_sha256(DB))
    result = {"superstore_summary_source": summary.source, "superstore_recommendation_source": actions.source,
              "model": summary.model, "actions": len(actions.actions), "slides": len(slide_names),
              "editable_charts": len(charts), "nse_records": nse_metrics["companies"],
              "nse_industries": nse_metrics["industries"], "upload_cloud_blocked": True,
              "source_integrity": unchanged, "seconds": round(time.monotonic()-started, 2),
              "status": "PASS" if live and unchanged else "BLOCKED"}
    (folder / "demo_validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Upload cloud protection: PASS")
    print("Original CSV and DB unchanged:", "PASS" if unchanged else "FAIL")
    print("Evidence folder:", folder)
    print("M5 end-to-end demo:", result["status"], "|", result["seconds"], "seconds")
    return 0 if live and unchanged else 1


if __name__ == "__main__":
    raise SystemExit(main())
