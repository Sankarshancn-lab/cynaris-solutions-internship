"""Audited Week 9 configuration and provenance."""
import json
from hashlib import sha256
from pathlib import Path

WEEK = Path(__file__).resolve().parents[2]
ROOT = WEEK.parent
RUNTIME = WEEK / ".runtime"
TRACKING = RUNTIME / "tracking"
URI = "http://127.0.0.1:5009"
EXPERIMENT = "MetricLoom - Superstore Loss Risk"
MODEL_NAME = "MetricLoom-Superstore-Loss-Risk"
SEED = 42
CSV = ROOT / "data/processed/superstore_cleaned.csv"
HASHES = {
    CSV: "d9fdc55e05fea0b82bfe9a7ac4e943259d12c92ee9356e3a40ab30b2105c1e6e",
    ROOT / "database/internship.db":
        "305ea69ecac6af8c53750f4862f9a6ff6bcb325ce42be9133f290e115bb42b23",
}
VALIDATION_START = "2016-06-23"
TEST_START = "2017-04-04"


def digest(path: Path) -> str:
    h = sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_protected() -> None:
    for path, expected in HASHES.items():
        if digest(path) != expected:
            raise RuntimeError(f"Protected file changed: {path.name}")


def verify_m0() -> None:
    reports = sorted((RUNTIME / "m0").glob("*/m0_status.json"))
    if not reports:
        raise RuntimeError("M0 report missing")
    report = json.loads(reports[-1].read_text(encoding="utf-8"))
    if report.get("status") != "PASS" or report.get("protected_files_after") != "PASS":
        raise RuntimeError("Latest M0 report did not pass")


def fingerprint() -> str:
    payload = [HASHES[CSV], digest(WEEK / "requirements-locks/windows-py311.txt")]
    for name in ("config.py", "data.py", "training.py", "tracking.py", "registry.py", "pipeline.py"):
        path = Path(__file__).parent / name
        payload.append(f"{path.name}:{digest(path)}")
    return sha256("|".join(payload).encode()).hexdigest()
