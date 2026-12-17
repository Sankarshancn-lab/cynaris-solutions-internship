"""Generate and execute both Day 3 customer analytics notebooks."""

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
    """Create a documented and reproducible analytical notebook."""
    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    cells = [
        markdown(
            f"""# {title}

**Company:** Cynaris Solutions

**Project:** SQL Business Intelligence with Vanna AI

**Dataset:** Superstore Sales

## Objectives and methodology

{objectives}

The validated processed dataset is reused without modification.
Original transaction records are preserved.
"""
        ),
        code(SETUP.strip()),
        markdown("## Execute analytical workflow"),
        code(execution.strip()),
        markdown("## Analytical results and visualizations"),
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
    """Execute notebook and verify all code cells."""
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

    if not code_cells:
        raise RuntimeError("Notebook contains no code")

    if not all(cell.execution_count is not None for cell in code_cells):
        raise RuntimeError("Unexecuted notebook cells")

    if any(
        output.output_type == "error" for cell in code_cells for output in cell.outputs
    ):
        raise RuntimeError("Notebook execution errors")

    nbformat.write(
        notebook,
        NOTEBOOKS / filename,
    )

    print(f"Executed and validated: {filename}")


def main() -> None:
    """Generate both Day 3 notebooks."""
    NOTEBOOKS.mkdir(parents=True, exist_ok=True)

    eda = create_notebook(
        title="W2D3T1 - Comprehensive Exploratory Data Analysis",
        objectives="""- Analyze numerical feature distributions.
- Compare regional sales and profit distributions.
- Calculate Pearson correlations.
- Identify IQR-based statistical outliers.
- Preserve legitimate extreme observations.
- Generate business interpretations.""",
        execution="""from customer_analytics import run_eda

results = run_eda()
display(results)""",
        results="""exports = week / "outputs/exports"

for filename in (
    "descriptive_statistics.csv",
    "outlier_analysis.csv",
    "correlation_matrix.csv",
):
    display(Markdown(f"### {filename}"))
    display(pd.read_csv(exports / filename))

for filename in (
    "11_numerical_distributions.png",
    "12_regional_boxplots.png",
    "13_correlation_heatmap.png",
):
    display(
        Image(
            filename=str(
                week / "outputs/figures/day_03" / filename
            )
        )
    )

outliers = pd.read_csv(exports / "outlier_analysis.csv")
correlations = pd.read_csv(
    exports / "correlation_matrix.csv",
    index_col=0,
)
sales_flags = outliers.loc[
    outliers["variable"] == "sales", "outlier_count"
].iloc[0]

display(
    Markdown(
        "### Business insights\\n"
        f"- Sales IQR flags: {sales_flags:,}.\\n"
        f"- Negative-profit records: "
        f"{results['negative_profit_records']:,}.\\n"
        f"- Discount-profit correlation: "
        f"{correlations.loc['discount', 'profit']:.4f}.\\n"
        "- Correlation does not establish causation."
    )
)""",
        conclusion="""## Conclusion and requirements

The EDA identifies historical transaction characteristics
without removing legitimate statistical outliers.

### Requirements checklist

- Numerical descriptive statistics.
- Histograms.
- Regional boxplots.
- Correlation heatmap.
- IQR outlier detection.
- Three business insights.
- Executable notebook.""",
    )

    cohort = create_notebook(
        title="W2D3T2 - Cohort Analysis and Customer Segmentation",
        objectives="""- Identify first recorded purchase month.
- Construct monthly customer cohorts.
- Calculate distinct-customer retention.
- Mask unavailable future periods.
- Segment customers into three revenue tiers.
- Analyze average order value.
- Compare regional reach and category revenue preferences.""",
        execution="""from customer_analytics import run_customer_analytics

results = run_customer_analytics()
display(results)""",
        results="""exports = week / "outputs/exports"

for filename in (
    "cohort_retention.csv",
    "customer_segments.csv",
    "segment_profiles.csv",
    "segment_regional_distribution.csv",
    "segment_category_preferences.csv",
):
    display(Markdown(f"### {filename}"))
    table = pd.read_csv(exports / filename)
    display(table.head(12))

for filename in (
    "14_cohort_retention_heatmap.png",
    "15_customer_segment_profiles.png",
    "16_segment_regional_distribution.png",
    "17_segment_category_preferences.png",
):
    display(
        Image(
            filename=str(
                week / "outputs/figures/day_03" / filename
            )
        )
    )

report = week / "reports/day03_customer_analytics_report.md"
display(Markdown(report.read_text(encoding="utf-8")))""",
        conclusion="""## Conclusion and requirements

Customer retention and revenue-based segmentation provide
descriptive views of historical customer activity.

### Requirements checklist

- First-purchase month.
- Monthly cohort assignment.
- Retention pivot table.
- Three customer revenue tiers.
- Segment profiling.
- Average order value analysis.
- Regional distribution.
- Category preferences.
- Cohort heatmap.
- Customer and revenue reconciliation.""",
    )

    execute_notebook(
        eda,
        "05_comprehensive_eda.ipynb",
    )

    execute_notebook(
        cohort,
        "06_cohort_segment_analysis.ipynb",
    )

    print("DAY 3 NOTEBOOK EXECUTION PASSED")


if __name__ == "__main__":
    main()
