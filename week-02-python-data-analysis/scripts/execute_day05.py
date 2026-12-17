"""Build and execute the Week 2 NumPy analytics notebook."""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

WEEK = Path(__file__).resolve().parents[1]

NOTEBOOK = WEEK / "notebooks/09_numpy_time_series.ipynb"


def build_notebook() -> nbformat.NotebookNode:
    """Create the reproducible W2D5T1 notebook."""
    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    cells = [
        markdown(
            """# W2D5T1 - NumPy Time-Series Analysis

**Company:** Cynaris Solutions

**Project:** SQL Business Intelligence with Vanna AI

**Dataset:** Superstore Sales

## Objectives

- Calculate monthly revenue growth using NumPy.
- Calculate four-week moving averages.
- Identify maximum and minimum revenue months.
- Append retrospective revenue features.
- Preserve the original cleaned dataset.

## Methodology

Use calendar-month and Monday-start weekly aggregations.

NumPy provides vectorized differences and moving windows.

All original transaction records are preserved through
validated many-to-one feature joins."""
        ),
        code(
            """import sys
from pathlib import Path

import pandas as pd
from IPython.display import Image, Markdown, display

week = Path.cwd()

if week.name == "notebooks":
    week = week.parent
elif (week / "week-02-python-data-analysis").is_dir():
    week = week / "week-02-python-data-analysis"

sys.path.insert(0, str(week / "scripts"))"""
        ),
        markdown("## Execute analytical workflow"),
        code(
            """from numpy_analytics import run

results = run()
display(results)"""
        ),
        markdown("## Monthly revenue and growth"),
        code(
            """exports = week / "outputs/exports"

monthly = pd.read_csv(
    exports / "monthly_revenue_growth.csv"
)

display(monthly.head(12))

display(
    Image(
        filename=str(
            week / "outputs/figures/day_05/18_monthly_revenue_growth.png"
        )
    )
)"""
        ),
        markdown("## Four-week moving average"),
        code(
            """weekly = pd.read_csv(
    exports / "weekly_moving_average.csv"
)

display(weekly.head(12))

display(
    Image(
        filename=str(
            week / "outputs/figures/day_05/19_weekly_moving_average.png"
        )
    )
)"""
        ),
        markdown("## Enriched transaction dataset"),
        code(
            """enriched = pd.read_csv(
    exports / "numpy_enriched_data.csv",
    dtype={"postal_code": "string"},
)

features = [
    "row_id",
    "order_date",
    "sales",
    "revenue_month",
    "week_start",
    "monthly_revenue",
    "monthly_growth_pct",
    "weekly_revenue",
    "moving_average_4_weeks",
]

display(enriched[features].head(10))
display(enriched.shape)"""
        ),
        markdown("## Technical report"),
        code(
            """report = week / "reports/day05_numpy_analysis_report.md"

display(
    Markdown(
        report.read_text(encoding="utf-8")
    )
)"""
        ),
        markdown(
            """## Conclusion

NumPy provides vectorized historical revenue-growth
calculations and moving averages.

The enriched dataset preserves all original transaction
records and financial values.

The added features are retrospective and should not be
used directly as leakage-free forecasting inputs.

## Requirements checklist

- NumPy monthly growth using np.diff().
- Four-week moving average.
- Maximum and minimum revenue months.
- Correct monthly and weekly feature alignment.
- Enriched cleaned dataset.
- Financial and row-count reconciliation.
- Executable notebook.
- Documented business findings and limitations."""
        ),
    ]

    return nbformat.v4.new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.11",
            },
        },
    )


def main() -> None:
    """Execute and validate the notebook."""
    NOTEBOOK.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    notebook = build_notebook()

    client = NotebookClient(
        notebook,
        timeout=300,
        kernel_name="python3",
        resources={
            "metadata": {
                "path": str(WEEK),
            }
        },
    )

    client.execute()

    nbformat.validate(notebook)

    cells = [cell for cell in notebook.cells if cell.cell_type == "code"]

    if not cells:
        raise RuntimeError("Notebook contains no code")

    if not all(cell.execution_count is not None for cell in cells):
        raise RuntimeError("Unexecuted notebook cells")

    if any(output.output_type == "error" for cell in cells for output in cell.outputs):
        raise RuntimeError("Notebook execution failed")

    nbformat.write(
        notebook,
        NOTEBOOK,
    )

    print(f"Executed and validated: {NOTEBOOK.name}")
    print("DAY 5 NOTEBOOK EXECUTION PASSED")


if __name__ == "__main__":
    main()
