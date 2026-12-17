"""Generate and execute the Week 1 baseline analysis notebook."""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent
NOTEBOOK = WEEK / "notebooks" / "01_baseline_data_analysis.ipynb"


def main() -> None:
    """Build and execute the baseline analysis notebook."""
    notebook = nbformat.v4.new_notebook()
    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    notebook.cells = [
        markdown(
            "# Week 1 — Baseline Data Analysis\n"
            "**Cynaris Solutions Internship | W1D5T1**\n\n"
            "## Objectives\n"
            "Analyze Superstore sales and Nifty 500 constituents, "
            "inspect data quality and visualize revenue distribution."
        ),
        code(
            """from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import display

ROOT = next(
    p for p in (Path.cwd(), *Path.cwd().parents)
    if (p / "data" / "raw").is_dir()
)

WEEK = ROOT / "week-01-data-foundations-sql"
FIGURES = WEEK / "outputs" / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

pd.set_option("display.max_columns", None)
"""
        ),
        markdown("## 1. Load both datasets"),
        code(
            """sales = pd.read_csv(
    ROOT / "data/raw/superstore/Sample - Superstore.csv",
    encoding="cp1252",
)

companies = pd.read_csv(
    ROOT / "data/raw/nse500/ind_nifty500list.csv"
)

print("Superstore shape:", sales.shape)
print("Nifty 500 shape:", companies.shape)

assert len(sales) == 9994
assert len(companies) == 500

display(sales.head())
display(companies.head())
"""
        ),
        markdown("## 2. Dataset structure and data types"),
        code(
            """print("SUPERSTORE DATASET")
sales.info()

print("\\nNIFTY 500 DATASET")
companies.info()

display(sales.dtypes.to_frame("Data type"))
display(companies.dtypes.to_frame("Data type"))
"""
        ),
        markdown("## 3. Descriptive statistics"),
        code(
            """display(sales.describe(include="all").T)
display(companies.describe(include="all").T)
"""
        ),
        markdown("## 4. Missing values and duplicate records"),
        code(
            """def quality_profile(frame):
    return pd.DataFrame({
        "data_type": frame.dtypes.astype(str),
        "missing_count": frame.isna().sum(),
        "missing_pct": frame.isna().mean() * 100,
        "unique_values": frame.nunique(),
    })

display(quality_profile(sales))
display(quality_profile(companies))

print("Superstore duplicates:", sales.duplicated().sum())
print("Nifty 500 duplicates:", companies.duplicated().sum())
"""
        ),
        markdown("## 5. Superstore business KPIs"),
        code(
            """kpis = pd.Series({
    "Total revenue": sales["Sales"].sum(),
    "Total profit": sales["Profit"].sum(),
    "Total quantity": sales["Quantity"].sum(),
    "Unique orders": sales["Order ID"].nunique(),
    "Unique customers": sales["Customer ID"].nunique(),
    "Unique products": sales["Product ID"].nunique(),
})

display(kpis.to_frame("Value"))

assert abs(sales["Sales"].sum() - 2297200.86) < 0.01
assert abs(sales["Profit"].sum() - 286397.02) < 0.01
"""
        ),
        markdown("## 6. Revenue distribution"),
        code(
            """fig, ax = plt.subplots(figsize=(10, 6))

ax.hist(
    sales["Sales"].dropna(),
    bins=50,
    edgecolor="white",
)

ax.set_title("Superstore Revenue Distribution")
ax.set_xlabel("Revenue per order line")
ax.set_ylabel("Frequency")
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()
fig.savefig(
    FIGURES / "revenue_histogram.png",
    dpi=300,
    bbox_inches="tight",
)

plt.show()
"""
        ),
        markdown("## 7. Nifty 500 industry distribution"),
        code(
            """industry_counts = companies["Industry"].value_counts()

display(industry_counts.to_frame("Companies"))

fig, ax = plt.subplots(figsize=(10, 7))

industry_counts.head(15).sort_values().plot.barh(ax=ax)

ax.set_title("Nifty 500 — Top 15 Industries by Company Count")
ax.set_xlabel("Number of companies")
ax.set_ylabel("Industry")

fig.tight_layout()
fig.savefig(
    FIGURES / "nse500_industry_distribution.png",
    dpi=300,
    bbox_inches="tight",
)

plt.show()
"""
        ),
        markdown("## 8. Baseline findings and limitations"),
        code(
            """print("Superstore records:", len(sales))
print("Nifty 500 companies:", len(companies))
print("Industries:", companies["Industry"].nunique())
print("Revenue:", round(sales["Sales"].sum(), 2))
print("Profit:", round(sales["Profit"].sum(), 2))
print("BASELINE DATA ANALYSIS PASSED")
"""
        ),
        markdown(
            "The Nifty 500 constituent dataset contains company "
            "and industry metadata rather than historical stock prices. "
            "It is suitable for company-level descriptive analysis, "
            "but not stock-price forecasting. Missing values are "
            "reported rather than silently imputed."
        ),
    ]

    notebook.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }

    NOTEBOOK.parent.mkdir(parents=True, exist_ok=True)

    client = NotebookClient(
        notebook,
        timeout=300,
        kernel_name="python3",
        resources={"metadata": {"path": str(ROOT)}},
    )

    client.execute()
    nbformat.write(notebook, NOTEBOOK)

    print("[PASS] Both datasets analyzed")
    print("[PASS] Descriptive statistics generated")
    print("[PASS] Data quality analysis completed")
    print("[PASS] Notebook executed successfully")
    print("[PASS] Revenue histogram generated")
    print("[PASS] Industry distribution generated")
    print(f"Notebook: {NOTEBOOK.name}")
    print("W1D5T1 VALIDATION PASSED")


if __name__ == "__main__":
    main()
