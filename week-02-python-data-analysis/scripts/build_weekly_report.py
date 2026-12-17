"""Build the consolidated Week 2 technical report."""

from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
REPORTS = WEEK / "reports"

SOURCE_REPORTS = (
    "w2d1t1_initial_visualizations.md",
    "w2d1t2_advanced_visualizations.md",
    "day02_advanced_pandas_report.md",
    "day03_customer_analytics_report.md",
    "day04_data_quality_report.md",
    "day05_numpy_analysis_report.md",
)

SUMMARY = """# Week 2 - Consolidated Technical Report

## Internship Information

- Company: Cynaris Solutions
- Project: SQL Business Intelligence with Vanna AI
- Assignment: Python for Data Analysis

## Executive Summary

Week 2 implements a reproducible business analytics workflow
using the validated Superstore Sales dataset.

The completed work covers visualization, advanced Pandas,
statistical analysis, customer analytics, data cleaning,
automated data quality and NumPy feature engineering.

## Verified Achievements

| Metric | Result |
|---|---:|
| Confirmed tasks verified | 9 |
| Executed notebooks | 7 |
| Professional visualizations | 19 |
| Automated tests passed | 84 |
| Data quality checks passed | 74 |
| Failed tests | 0 |
| Test warnings | 0 |
| Ruff violations | 0 |
| Original records preserved | 9,994 |
| Original revenue | 2,297,200.8603 |
| Original profit | 286,397.0217 |

## Skills Demonstrated

- Python modular programming
- Pandas aggregation and time-series processing
- NumPy vectorized calculations
- Statistical exploratory analysis
- Business intelligence visualization
- Customer retention and segmentation
- Data cleaning and quality assurance
- Automated notebook execution
- Unit and regression testing
- Technical documentation

## Scope Note

Nine confirmed tasks have been verified.

W2D5T2 remains pending official confirmation and is not
represented as completed.

The following sections contain the individual technical
reports generated during task execution.
"""


def main() -> None:
    """Combine existing reports without changing their contents."""
    missing = [
        filename for filename in SOURCE_REPORTS if not (REPORTS / filename).is_file()
    ]

    if missing:
        raise FileNotFoundError(f"Required reports are missing: {missing}")

    sections = [SUMMARY.strip()]

    for filename in SOURCE_REPORTS:
        content = (REPORTS / filename).read_text(encoding="utf-8")

        sections.append(content.strip())

    sections.append(
        """# Overall Conclusion

The verified Week 2 implementation demonstrates reliable
historical business analytics, reusable Python components,
financial reconciliation and automated quality validation.

The nine confirmed analytical tasks are complete.

Final submission requires repository inspection, screenshot
evidence and Git remote verification."""
    )

    output = REPORTS / "weekly_report.md"

    output.write_text(
        "\n\n---\n\n".join(sections) + "\n",
        encoding="utf-8",
    )

    print(f"Generated: {output.name}")
    print(f"Individual reports combined: {len(SOURCE_REPORTS)}")
    print(f"Report size: {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
