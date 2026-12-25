"""Generate one reproducible historical report and verify all outputs."""

import csv
import hashlib
import json
import math
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from pptx import Presentation

from .charts import html, series
from .metrics import read_rows
from .narrative import money, story
from .presentation import deck

ROOT = Path(__file__).resolve().parents[3]
HASHES = {
    "data/processed/superstore_cleaned.csv": "d9fdc55e05fea0b82bfe9a7ac4e943259d12c92ee9356e3a40ab30b2105c1e6e",
    "database/internship.db": "305ea69ecac6af8c53750f4862f9a6ff6bcb325ce42be9133f290e115bb42b23",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def protected():
    for name, expected in HASHES.items():
        with (ROOT / name).open("rb") as f:
            check(
                hashlib.file_digest(f, "sha256").hexdigest() == expected,
                "Hash mismatch " + name,
            )


def validate(report, folder):
    file = folder / "executive.pptx"
    with ZipFile(file) as z:
        check(
            z.testzip() is None and sum(n.endswith(".xlsx") for n in z.namelist()) == 5,
            "Chart workbooks",
        )
    prs = Presentation(file)
    check(len(prs.slides) == 9, "Slide count")
    charts = []
    text = ""
    for slide in prs.slides:
        words = " ".join(s.text for s in slide.shapes if s.has_text_frame)
        check(
            report["period"] in words and "superstore_cleaned.csv" in words,
            "Attribution",
        )
        text += words
        for shape in slide.shapes:
            check(
                0 <= shape.left
                and 0 <= shape.top
                and shape.left + shape.width <= prs.slide_width
                and shape.top + shape.height <= prs.slide_height,
                "Shape outside slide",
            )
            if shape.has_chart:
                charts.append(shape.chart)
    check(len(charts) == len(report["insights"]) == 5, "Chart count")
    for key in ("sales", "profit", "gross_loss"):
        check(money(report["totals"][key]) in text, "Missing amount")
    page = (folder / "index.html").read_text(encoding="utf-8")
    check(
        json.loads((folder / "story.json").read_text(encoding="utf-8"))
        == json.loads(json.dumps(report, default=str)),
        "Story mismatch",
    )
    with (folder / "evidence.csv").open(encoding="utf-8-sig", newline="") as f:
        evidence = list(csv.DictReader(f))
    check(
        len(evidence) == sum(len(i["groups"]) for i in report["insights"]), "CSV size"
    )
    for c, item in zip(charts, report["insights"]):
        labels, values = series(item)
        check([v.label for v in c.plots[0].categories] == labels, "Chart categories")
        check(
            item["headline"] in text and "chart-" + item["id"] in page,
            "Missing finding",
        )
        actual = c.series[0].values
        check(
            len(actual) == len(values)
            and all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(actual, values)),
            "Chart data",
        )
        for field in ("sales", "profit", "gross_loss", "lines"):
            check(
                sum(g[field] for g in item["groups"].values())
                == report["totals"][field],
                "Reconciliation " + field,
            )
        for label, g in item["groups"].items():
            row = evidence.pop(0)
            check(
                row["group"] == label
                and row["id"] == item["id"]
                and all(row[k] == str(v) for k, v in g.items()),
                "CSV values",
            )


def export(report, folder):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "story.json").write_text(
        json.dumps(report, default=str, indent=2), encoding="utf-8"
    )
    with (folder / "evidence.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["id", "dimension", "group", *report["totals"]]
        )
        writer.writeheader()
        for item in report["insights"]:
            for label, g in item["groups"].items():
                writer.writerow(
                    dict(id=item["id"], dimension=item["dimension"], group=label, **g)
                )
    html(report, folder / "index.html")
    deck(report, folder / "executive.pptx")
    validate(report, folder)


def main():
    protected()
    try:
        report = story(read_rows(ROOT / "data/processed/superstore_cleaned.csv"))
        t = report["totals"]
        check(
            (t["lines"], t["orders"], t["customers"]) == (9994, 5009, 793),
            "Source counts",
        )
        for k, expected in [
            ("sales", "2297200.86"),
            ("profit", "286397.02"),
            ("gross_loss", "156131.29"),
        ]:
            check(
                abs(t[k] - Decimal(expected)) <= Decimal(".005"),
                "Historical baseline " + k,
            )
        export(report, ROOT / "week-11/.runtime/reports")
    finally:
        protected()


if __name__ == "__main__":
    main()
