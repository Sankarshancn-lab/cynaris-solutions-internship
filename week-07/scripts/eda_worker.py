import io
import json
import sys
from importlib.metadata import version
from pathlib import Path

import pandas as pd


def main():
    engine, directory, source_rows = sys.argv[1:]
    base = Path(directory)
    df = pd.read_json(io.StringIO((base / "dataset.json").read_text(encoding="utf-8")), orient="table")
    if df.empty or len(df) > 10_000 or len(df.columns) > 100:
        raise ValueError("Invalid profiling input size.")
    target = base / "report.html"
    excluded = []
    # Avoid expensive high-cardinality text distributions in Sweetviz. The UI still
    # profiles every column, and ydata receives the complete selected sample.
    if engine == "ydata":
        from ydata_profiling import ProfileReport

        report = ProfileReport(df, title="CIA | ydata-profiling", minimal=True,
                               progress_bar=False, pool_size=2)
        report.to_file(target)
        package = "ydata-profiling"
        cols = list(df.columns)
    elif engine == "sweetviz":
        import sweetviz as sv

        excluded = [str(c) for c in df.columns
                    if not pd.api.types.is_numeric_dtype(df[c])
                    and df[c].nunique(dropna=True) > 200]
        selected = df.drop(columns=excluded)
        if selected.shape[1] == 0:
            raise ValueError("All columns exceed Sweetviz's high-cardinality threshold.")
        report = sv.analyze([selected, "CIA dataset"], pairwise_analysis="off")
        report.show_html(str(target), open_browser=False)
        package = "sweetviz"
        cols = list(selected.columns)
    else:
        raise ValueError("Unexpected profiling engine.")
    (base / "metadata.json").write_text(json.dumps({
        "engine": engine, "library": package, "version": version(package),
        "source_rows": int(source_rows), "rows_profiled": len(df),
        "columns_profiled": cols, "excluded_columns": excluded,
        "mode": "minimal" if engine == "ydata" else "pairwise_off",
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
