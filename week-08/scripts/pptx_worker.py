"""Isolated PowerPoint worker; JSON stdin, .pptx bytes stdout, no network."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from metricloom_reporting.pptx_exporter import create_pptx  # noqa: E402


def main():
    data = sys.stdin.buffer.read(256_001)
    if not 0 < len(data) <= 256_000:
        return 2
    try:
        result = create_pptx(json.loads(data))
    except (ValueError, KeyError, TypeError, RuntimeError, OSError):
        return 1
    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
