"""Only exact verified sample data is permitted by the API."""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "data/processed/superstore_cleaned.csv"
DATABASE = ROOT.parent / "database/internship.db"
sys.path.insert(0, str(ROOT.parent / "week-07/src"))
sys.path.insert(0, str(ROOT / "src"))

from data_workspace import load_csv  # noqa: E402
from metricloom_reporting.insights import (  # noqa: E402
    SAMPLE_CSV_HASH,
    SAMPLE_DB_HASH,
    file_sha256,
    from_frame,
    from_industries,
)
from sql_catalog import connect_readonly  # noqa: E402

from .schemas import Scope  # noqa: E402


def load_scope(scope: Scope):
    if scope == Scope.superstore:
        raw = SOURCE.read_bytes()
        if hashlib.sha256(raw).hexdigest() != SAMPLE_CSV_HASH:
            raise ValueError("Approved sample fingerprint mismatch.")
        frame = load_csv(raw, SOURCE.name)
        return from_frame(frame, sample_verified=True), frame, None
    if scope == Scope.nse500:
        if file_sha256(DATABASE) != SAMPLE_DB_HASH:
            raise ValueError("Approved database fingerprint mismatch.")
        conn = connect_readonly()
        try:
            columns = {row[1].casefold(): row[1] for row in conn.execute('PRAGMA table_info("nse500_companies")')}
            if "industry" not in columns:
                raise ValueError("Industry column missing.")
            field = columns["industry"].replace('"', '""')
            counts = conn.execute(f'SELECT "{field}", COUNT(*) FROM "nse500_companies" '
                                  f'WHERE "{field}" IS NOT NULL GROUP BY "{field}"').fetchall()
        finally:
            conn.close()
        if file_sha256(DATABASE) != SAMPLE_DB_HASH:
            raise ValueError("Approved database changed during read.")
        return from_industries(counts, sample_verified=True), None, counts
    raise ValueError("Unapproved data scope.")
