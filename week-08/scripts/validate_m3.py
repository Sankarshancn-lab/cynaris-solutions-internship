"""Create and inspect the actual sample report, without invoking Groq."""
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "week-07/src"))
sys.path.insert(0, str(ROOT / "src"))
from data_workspace import load_csv  # noqa: E402
from metricloom_reporting.insights import (  # noqa: E402
    SAMPLE_CSV_HASH,
    file_sha256,
    from_frame,
)
from metricloom_reporting.report_service import export_pptx, make_payload  # noqa: E402


def main():
    sample = ROOT.parent / "data/processed/superstore_cleaned.csv"
    verified = file_sha256(sample) == SAMPLE_CSV_HASH
    if not verified:
        raise SystemExit("Sample fingerprint mismatch.")
    df = load_csv(sample.read_bytes(), sample.name)
    context = from_frame(df, sample_verified=True)
    result = export_pptx(make_payload(context, df))
    folder = Path(tempfile.mkdtemp(prefix="metricloom-m3-"))
    path = folder / "metricloom_executive_report.pptx"
    path.write_bytes(result)
    with zipfile.ZipFile(path) as archive:
        entries = archive.namelist()
        slides = sum(n.startswith("ppt/slides/slide") and n.endswith(".xml") for n in entries)
        charts = sum(n.startswith("ppt/charts/chart") and n.endswith(".xml") for n in entries)
    print("Report:", path)
    print("Slides:", slides)
    print("Editable charts:", charts)
    print("File bytes:", len(result))
    print("Actual sample export: PASS (structural validation)")
    print("Visual review: open the report in PowerPoint and inspect all slides.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
