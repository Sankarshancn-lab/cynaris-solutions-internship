"""Record a fresh-checkout data preflight without altering existing M0 evidence."""
import json
import sys
from datetime import datetime
from pathlib import Path


def main() -> None:
    week = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(week / "src"))
    from metricloom_experiments.config import RUNTIME, verify_m0, verify_protected
    from metricloom_experiments.data import load_partitions

    verify_protected()
    parts = load_partitions()
    verify_protected()
    if any((RUNTIME / "m0").glob("*/m0_status.json")):
        verify_m0()
        print("PASS existing audit and dataset checks")
        return
    path = RUNTIME / "m0" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path.mkdir(parents=True)
    result = {
        "scope": "Fresh checkout data integrity and partition preflight only",
        "rows": {key: len(part.y) for key, part in parts.items()},
        "status": "PASS",
        "protected_files_after": "PASS",
    }
    with (path / "m0_status.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    print("PASS fresh checkout data preflight")


if __name__ == "__main__":
    main()
