"""Generate and execute both Day 2 analytical notebooks."""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

WEEK = Path(__file__).resolve().parents[1]
NOTEBOOKS = WEEK / "notebooks"

SETUP = """import sys
from pathlib import Path

import pandas as pd
from IPython.display import Image, Markdown, display

week = Path.cwd()

if week.name == "notebooks":
    week = week.parent
elif (week / "week-02-python-data-analysis").is_dir():
    week = week / "week-02-python-data-analysis"

sys.path.insert(0, str(week / "scripts"))"""


def create_notebook(
    title: str,
    objectives: str,
    execution: str,
    results: str,
    conclusion: str,
) -> nbformat.NotebookNode:
    """Build a notebook using a consistent documentation structure."""
    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    cells = [
        markdown(
            f"""# {title}

**Company:** Cynaris Solutions

**Dataset:** Superstore Sales

**Project:** SQL Business Intelligence with Vanna AI

## Objectives and methodology

{objectives}

The validated processed dataset is reused without modification.
Revenue is calculated by summing order-line sales."""
        ),
        code(SETUP.strip()),
        markdown("## Execute analytical workflow"),
        code(execution.strip()),
        markdown("## Results and visualizations"),
        code(results.strip()),
        markdown(conclusion.strip()),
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


def execute_notebook(
    notebook: nbformat.NotebookNode,
    filename: str,
) -> None:
    """Execute and validate a notebook before saving it."""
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

    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]

    if not all(cell.execution_count is not None for cell in code_cells):
        raise RuntimeError("Notebook contains unexecuted code cells")

    path = NOTEBOOKS / filename

    nbformat.write(notebook, path)

    print(f"Executed and validated: {filename}")


def main() -> None:
    """Build and execute both Day 2 notebooks."""
    NOTEBOOKS.mkdir(parents=True, exist_ok=True)

    pandas_notebook = create_notebook(
        title="W2D2T1 - Advanced Pandas and Time Series",
        objectives="""- Construct a region-category revenue pivot.
- Aggregate transactions into consecutive calendar days.
- Calculate a trailing seven-day rolling average.
- Reconcile totals and export analytical CSV files.""",
        execution="""from advanced_pandas import run_pandas

results = run_pandas()
display(results)""",
        results="""exports = week / "outputs/exports"

pivot = pd.read_csv(exports / "revenue_pivot.csv")
daily = pd.read_csv(exports / "daily_rolling_revenue.csv")

display(Markdown("### Regional and category revenue pivot"))
display(pivot)

display(Markdown("### Daily revenue and rolling average"))
display(daily.head(14))

display(
    Image(
        filename=str(
            week / "outputs/figures/day_02/08_daily_rolling_revenue.png"
        )
    )
)""",
        conclusion="""## Conclusion and requirements

Daily aggregation ensures that the moving average uses
calendar days rather than arbitrary transaction rows.

### Requirements checklist

- Pandas pivot table.
- Region-category revenue summary.
- Chronological date handling.
- Seven-day rolling average.
- CSV exports.
- Revenue reconciliation.
- Executable analytical notebook.""",
    )

    seasonal_notebook = create_notebook(
        title="W2D2T2 - Seasonal Decomposition",
        objectives="""- Aggregate daily revenue into monthly observations.
- Apply Statsmodels additive seasonal decomposition.
- Use a 12-month annual seasonal period.
- Analyze observed, trend, seasonal and residual components.
- Identify the strongest recurring seasonal month.
- Preserve undefined boundary values.""",
        execution="""from advanced_pandas import run_seasonal

results = run_seasonal()
display(results)""",
        results="""exports = week / "outputs/exports"
components = pd.read_csv(exports / "seasonal_components.csv")

display(components.head(15))

for filename in (
    "09_seasonal_decomposition.png",
    "10_monthly_seasonal_pattern.png",
):
    display(
        Image(
            filename=str(
                week / "outputs/figures/day_02" / filename
            )
        )
    )

report = week / "reports/day02_advanced_pandas_report.md"
display(Markdown(report.read_text(encoding="utf-8")))""",
        conclusion="""## Conclusion and requirements

Additive decomposition separates historical monthly
revenue into trend, seasonal and residual effects.

The analysis is descriptive and does not establish
future forecasting accuracy.

### Requirements checklist

- Daily-to-monthly resampling.
- Statsmodels seasonal_decompose().
- Twelve-month seasonal period.
- Four decomposition components.
- Peak seasonal month identification.
- Component reconstruction validation.
- Business interpretations.""",
    )

    execute_notebook(
        pandas_notebook,
        "03_pandas_advanced_analysis.ipynb",
    )

    execute_notebook(
        seasonal_notebook,
        "04_seasonal_decomposition.ipynb",
    )

    print("DAY 2 NOTEBOOK EXECUTION PASSED")


if __name__ == "__main__":
    main()
