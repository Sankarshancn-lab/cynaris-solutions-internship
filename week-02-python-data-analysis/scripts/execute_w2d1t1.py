"""Build and execute the initial KPI visualization notebook."""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

WEEK = Path(__file__).resolve().parents[1]
NOTEBOOK = WEEK / "notebooks/01_initial_kpi_visualizations.ipynb"


def build_notebook() -> nbformat.NotebookNode:
    """Create a reproducible notebook with documented objectives."""
    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    cells = [
        markdown(
            """# W2D1T1 - Initial KPI Visualizations

**Company:** Cynaris Solutions

**Project:** SQL Business Intelligence with Vanna AI

**Dataset:** Superstore Sales

## Objectives

- Analyze chronological monthly revenue.
- Compare revenue across regions.
- Calculate category revenue contributions.
- Compare product subcategory revenue.
- Export four professional PNG visualizations.

## Methodology

Reuse the validated Week 1 processed dataset.
Revenue is the sum of order-line sales.
All aggregation totals are reconciled before plotting.
"""
        ),
        code(
            """import sys
from pathlib import Path

from IPython.display import Image, Markdown, display

week = Path.cwd()

if week.name == "notebooks":
    week = week.parent

sys.path.insert(0, str(week / "scripts"))
"""
        ),
        markdown("## Execute the visualization workflow"),
        code(
            """from initial_visualizations import CHART_NAMES, run

results = run()
display(results)
"""
        ),
        markdown("## Visualization results"),
        code(
            """for name in CHART_NAMES:
    display(Image(filename=str(week / "outputs/figures/day_01" / name)))
"""
        ),
        markdown("## Business insights and reconciliation"),
        code(
            """report = week / "reports/w2d1t1_initial_visualizations.md"
display(Markdown(report.read_text(encoding="utf-8")))
"""
        ),
        markdown(
            """## Conclusion

The visualizations describe historical revenue performance
across time, regions and product categories.

## Requirements checklist

- Monthly revenue line chart.
- Regional revenue bar chart.
- Category distribution pie chart.
- Additional subcategory revenue chart.
- Four PNG exports.
- Business interpretations.
- Revenue reconciliation.
- Reproducible notebook execution.

Final verification is recorded separately after testing
and visual inspection.
"""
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
    """Execute the notebook and save its verified execution outputs."""
    NOTEBOOK.parent.mkdir(parents=True, exist_ok=True)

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
    nbformat.write(notebook, NOTEBOOK)

    print(f"Executed: {NOTEBOOK.name}")


if __name__ == "__main__":
    main()
