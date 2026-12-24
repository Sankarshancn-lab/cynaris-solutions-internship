import csv
import io

import pandas as pd

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 100


def load_csv(raw: bytes, name: str) -> pd.DataFrame:
    if not name.lower().endswith(".csv") or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Choose a nonempty CSV of at most 10 MiB.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    if "\x00" in text:
        raise ValueError("Binary input is not a CSV.")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        headers = next(reader)
        headers = [c.strip() for c in headers]
        if not 1 <= len(headers) <= MAX_COLUMNS or not all(headers):
            raise ValueError("Invalid CSV headers.")
        if len(set(headers)) != len(headers):
            raise ValueError("Duplicate column names.")
        count = 0
        for row in reader:
            if not row:
                continue
            if len(row) != len(headers):
                raise ValueError("Inconsistent number of fields.")
            count += 1
            if count > MAX_ROWS:
                raise ValueError("CSV exceeds 100,000 rows.")
    except (StopIteration, csv.Error) as exc:
        raise ValueError("Invalid CSV format.") from exc
    if not count:
        raise ValueError("CSV contains no data rows.")
    df = pd.read_csv(io.StringIO(text), header=0, names=headers,
                     on_bad_lines="error", low_memory=False)
    if len(df) != count:
        raise ValueError("CSV parsing mismatch.")
    return df


def profile(df):
    return pd.DataFrame({"column": df.columns, "dtype": df.dtypes.astype(str).values,
                         "missing": df.isna().sum().values,
                         "unique": df.nunique(dropna=True).values})


def safe_csv(df):
    def clean(v):
        if isinstance(v, str) and (v.startswith(("\t", "\r", "\n"))
                                   or v.lstrip().startswith(("=", "+", "-", "@"))):
            return "'" + v
        return v
    copy = df.copy()
    for c in copy.columns:
        if pd.api.types.is_object_dtype(copy[c]) or pd.api.types.is_string_dtype(copy[c]):
            copy[c] = copy[c].map(clean)
    copy.columns = [clean(str(c)) for c in copy.columns]
    return copy.to_csv(index=False).encode("utf-8")
