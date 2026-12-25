"""MetricLoom BI local API; reuse the sibling Week 7 and Week 8 sources."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "week-07/src"))
sys.path.insert(0, str(ROOT / "src"))
