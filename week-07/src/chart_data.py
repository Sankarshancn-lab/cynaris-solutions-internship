import re

import numpy as np
import pandas as pd

KINDS = ("Bar", "Line", "Scatter", "Histogram", "Box", "Heatmap", "Donut", "Treemap")


def numeric_columns(df):
    # Identifiers and postal codes are not quantitative business measures.
    return [c for c in df.select_dtypes(include="number").columns
            if not re.search(r"(^|_)(id|postal_code|zip_code|zipcode)(_|$)", str(c).casefold())]


def date_columns(df):
    return [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])
            or re.search(r"(^|_)(date|month|timestamp|datetime)(_|$)", str(c).casefold())]


def recommendation(df):
    nums = numeric_columns(df)
    if nums and date_columns(df):
        return "Line"
    if any(c not in nums for c in df.columns):
        return "Bar"
    return "Scatter" if len(nums) >= 2 else "Histogram"


def finite(series):
    return pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)


def labels(series):
    return series.map(lambda v: "(Missing)" if pd.isna(v) else str(v))


def aggregate(df, x, y, agg):
    if x not in df.columns:
        raise ValueError("Select a grouping column.")
    group = labels(df[x])
    if agg == "count":
        return group.value_counts(sort=False)
    if y not in numeric_columns(df) or agg not in {"sum", "mean"}:
        raise ValueError("Select a numeric metric and a valid aggregation.")
    grouped = finite(df[y]).groupby(group, sort=False)
    return grouped.sum(min_count=1).dropna() if agg == "sum" else grouped.mean().dropna()


def make_chart(df, kind, x=None, y=None, agg="sum", limit=15):
    if kind not in KINDS or df.empty or type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Invalid chart settings.")
    nums = numeric_columns(df)
    spec = {"kind": kind, "source_rows": len(df), "note": "", "x_title": str(x or ""),
            "y_title": "count" if agg == "count" else str(y or ""), "title": kind}
    if kind in {"Bar", "Donut", "Treemap"}:
        values = aggregate(df, x, y, agg).sort_values(ascending=False, kind="stable")
        if values.empty:
            raise ValueError("No valid values to display.")
        if not np.isfinite(values.to_numpy()).all():
            raise ValueError("Non-finite aggregate.")
        if kind in {"Donut", "Treemap"}:
            if agg == "mean" or (values < 0).any() or values.sum() <= 0:
                raise ValueError("Proportion charts require nonnegative sums or counts with a positive total.")
            if len(values) > limit:
                other = "Other (remaining groups)"
                while other in values.index:
                    other += "*"
                values = pd.concat([values.head(limit), pd.Series({other: values.iloc[limit:].sum()})])
                spec["note"] = "Remaining groups are combined into Other; total is preserved."
        elif len(values) > limit:
            spec["note"] = f"Top {limit} of {len(values)} groups by displayed value."
            values = values.head(limit)
        spec.update(labels=values.index.astype(str).tolist(), values=values.astype(float).tolist(),
                    title=f"{agg.title()} of {y if agg != 'count' else 'rows'} by {x}",
                    y_title="Row count" if agg == "count" else f"{agg.title()} of {y}")
    elif kind == "Line":
        if x not in df.columns:
            raise ValueError("Select a date or numeric axis.")
        if x in date_columns(df) or x not in nums:
            dates = pd.to_datetime(df[x], errors="coerce")
            if dates.isna().any():
                raise ValueError("Date axis contains missing or invalid dates.")
            key = dates.dt.to_period("M").astype(str)
            axis = "Month"
        else:
            key = finite(df[x])
            axis = str(x)
        if agg == "count":
            values = key.value_counts(sort=False)
        else:
            if y not in nums or agg not in {"sum", "mean"}:
                raise ValueError("Select a valid numerical metric.")
            g = finite(df[y]).groupby(key)
            values = g.sum(min_count=1).dropna() if agg == "sum" else g.mean().dropna()
        values = values.sort_index()
        if values.empty or len(values) > 500 or not np.isfinite(values.to_numpy()).all():
            raise ValueError("Line chart needs 1–500 finite grouped points; use a monthly date axis.")
        spec.update(labels=values.index.astype(str).tolist(), values=values.astype(float).tolist(),
                    x_title=axis, y_title="Row count" if agg == "count" else f"{agg.title()} of {y}",
                    title=f"{agg.title()} of {y if agg != 'count' else 'rows'} by {axis}")
    elif kind == "Scatter":
        if x not in nums or y not in nums or x == y:
            raise ValueError("Select two different numeric columns.")
        points = pd.DataFrame({"x": finite(df[x]), "y": finite(df[y])}).dropna()
        if points.empty:
            raise ValueError("No finite paired observations.")
        total = len(points)
        if total > 1000:
            points = points.sample(1000, random_state=74)
        spec.update(points=points.astype(float).values.tolist(), title=f"{y} vs {x}",
                    note=f"Showing {len(points):,} of {total:,} valid paired observations.")
    elif kind == "Histogram":
        if x not in nums:
            raise ValueError("Choose a numerical column.")
        data = finite(df[x]).dropna().to_numpy(dtype=float)
        if not len(data):
            raise ValueError("No finite observations.")
        counts, edges = np.histogram(data, bins=20)
        bins = [f"{a:.6g} – {b:.6g}" for a, b in zip(edges[:-1], edges[1:])]
        spec.update(labels=bins, values=counts.tolist(), edges=edges.tolist(), title=f"Distribution of {x}",
                    x_title=str(x), y_title="Frequency", note=f"{len(data):,} valid observations; 20 equal-width bins.")
    elif kind == "Box":
        if y not in nums:
            raise ValueError("Choose a numerical measure.")
        group = labels(df[x]) if x in df.columns else pd.Series("All rows", index=df.index)
        series = finite(df[y])
        counts = group.value_counts()
        selected = counts.head(20).index
        boxes, names, outliers = [], [], []
        total_outliers = 0
        for name in selected:
            values = series[group == name].dropna().to_numpy(dtype=float)
            if not len(values):
                continue
            q1, med, q3 = np.quantile(values, [.25, .5, .75])
            iqr = q3 - q1
            inside = values[(values >= q1 - 1.5 * iqr) & (values <= q3 + 1.5 * iqr)]
            outside = values[(values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)]
            idx = len(names)
            names.append(str(name))
            boxes.append([float(inside.min()), float(q1), float(med), float(q3), float(inside.max())])
            total_outliers += len(outside)
            outliers.extend([[idx, float(v)] for v in outside[:max(0, 500-len(outliers))]])
        if not boxes:
            raise ValueError("No valid box summaries.")
        spec.update(labels=names, boxes=boxes, outliers=outliers, title=f"Distribution of {y}",
                    y_title=str(y), note=f"Up to 20 largest groups; {len(outliers):,} of {total_outliers:,} outliers shown. Tukey whiskers.")
    else:
        nums = nums[:20]
        if len(nums) < 2:
            raise ValueError("Heatmap requires two or more numeric measures.")
        corr = df[nums].apply(finite).corr()
        matrix = [[float(v) if np.isfinite(v) else None for v in row] for row in corr.to_numpy()]
        spec.update(labels=list(map(str, nums)), matrix=matrix, title="Pearson correlation heatmap",
                    note="Identifier and postal-code columns excluded; up to 20 measures.")
    return spec


def chart_table(s):
    if s["kind"] in {"Bar", "Line", "Histogram", "Donut", "Treemap"}:
        if s["kind"] == "Histogram":
            return pd.DataFrame({"lower_edge": s["edges"][:-1], "upper_edge": s["edges"][1:],
                                 "frequency": s["values"]})
        return pd.DataFrame({"group": s["labels"], "value": s["values"]})
    if s["kind"] == "Scatter":
        return pd.DataFrame(s["points"], columns=[s["x_title"], s["y_title"]])
    if s["kind"] == "Box":
        return pd.DataFrame(s["boxes"], index=s["labels"],
                            columns=["lower_whisker", "q1", "median", "q3", "upper_whisker"]).rename_axis("group").reset_index()
    return pd.DataFrame(s["matrix"], index=s["labels"], columns=s["labels"]).rename_axis("metric").reset_index()
