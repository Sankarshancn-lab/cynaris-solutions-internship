"""Run a real Groq ranking using only the verified supplied Superstore aggregates."""
import sys
from getpass import getpass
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
from metricloom_reporting.recommendations import recommend  # noqa: E402


def main():
    sample = ROOT.parent / "data/processed/superstore_cleaned.csv"
    if file_sha256(sample) != SAMPLE_CSV_HASH:
        raise SystemExit("BLOCKED: sample fingerprint mismatch.")
    if input("Approve sharing verified sample aggregates/action candidates with Groq? Type YES: ").strip() != "YES":
        raise SystemExit("Cancelled. No request sent.")
    key = getpass("Groq API key (hidden): ").strip()
    if not key:
        raise SystemExit("Key not supplied.")
    context = from_frame(load_csv(sample.read_bytes(), sample.name), sample_verified=True)
    report = recommend(context, request_cloud=True, consent=True, api_key=key)
    print("Source:", report.source)
    print("Status:", report.status)
    print("Model:", report.model or "none")
    print("Actions:", len(report.actions))
    for action in report.actions:
        print(action.priority, "-", action.title, "|", action.supporting_metric, "|", action.evidence_id)
    passed = report.source == "Groq AI-ranked recommendations"
    print("M2 LIVE GROQ:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
