# Week 5 | AI-Assisted Business Analytics

**Cynaris Solutions · Data Analytics Internship**

This project evaluates natural language business analysis, automated
exploratory data analysis and analytical query performance using
Superstore sales data and an NSE 500 constituent dataset.

The implementation combines PandasAI, Ollama, Sweetviz, AutoViz,
DuckDB, Pandas and Polars with independent numerical validation.

## Project overview

| Day | Focus | Deliverable |
|---|---|---|
| 01 | Natural language analytics | [PandasAI notebook](notebooks/01_pandasai_analysis.ipynb) |
| 02 | Automated EDA | [EDA notebook](notebooks/02_automated_eda.ipynb) |
| 03 | DuckDB file analytics | [DuckDB notebook](notebooks/03_duckdb_analytics.ipynb) |
| 04 | Polars and benchmarking | [Polars notebook](notebooks/04_polars_analytics.ipynb) |
| 05 | Indian business capstone | [NSE 500 notebook](notebooks/05_indian_business_capstone.ipynb) |

## 1. Business objectives

- Evaluate the reliability of natural language analytical queries.
- Automate exploratory analysis and investigate duplicate records.
- Compare analytical engines across multiple dataset sizes.
- Reconcile business results using independent implementations.
- Examine industry representation among NSE 500 constituents.

## 2. Datasets

| Dataset | Rows | Columns | Purpose |
|---|---:|---:|---|
| Superstore | 9,994 | 21 | Sales and profitability analysis |
| NSE 500 | 500 | 5 | Company and industry representation |
| Synthetic benchmark | Up to 1,000,000 | Variable | Performance comparison |

The original datasets are preserved throughout the analysis.

## 3. Natural language analytics

PandasAI uses the locally hosted qwen2.5-coder:3b model through
Ollama. Generated analytical computations run in an isolated
Docker sandbox with networking disabled.

| Evaluation | First attempt | Assisted retry | Final resolution |
|---|---:|---:|---:|
| Superstore | 9/10 | 1/1 | 10/10 |
| NSE 500 | 4/10 | 6/6 | 10/10 |

The Superstore retry corrected an aggregation-level error by
calculating average order value from pre-aggregated order totals.

The NSE retries used engineered membership indicators to simplify
aggregation. Original predictions and assisted results are retained
separately for auditability.

[Superstore reconciliation](docs/w5d1_reconciliation.md)
· [NSE retry analysis](docs/w5d5_ai_retry_analysis.md)

## 4. Exploratory data analysis

| Superstore metric | Value |
|---|---:|
| Revenue | $2,297,200.86 |
| Profit | $286,397.02 |
| Orders | 5,009 |
| Customers | 793 |
| Average order value | $458.61 |
| Missing values | 0 |
| Complete duplicate rows | 0 |

The eight-column EDA projection contained 575 repeated combinations.
One pair of records matched across every field except row ID.
Both records were retained pending source confirmation.

The observed discount-profit correlation was approximately -0.219.
This association alone does not establish causation.

[Duplicate investigation](docs/w5d2_duplicate_review.md)
· [EDA findings](docs/w5d2_eda.md)

![Sweetviz analysis](screenshots/W5D2_01_sweetviz.png)

## 5. DuckDB and Polars

The real-data analysis reconciled 192 monthly regional groups across
48 months and four regions using Pandas, DuckDB and Polars.

The implementation covers aggregations, filtering, joins, common
table expressions, window functions and lazy query execution.

### Performance benchmark

The benchmark evaluated three dataset sizes, three workloads and
four execution approaches using five measured trials per configuration.

- 36 configurations
- 180 measured trials
- 100,000, 500,000 and 1,000,000 records
- In-memory computation, CSV and Parquet workloads

| Workload at one million rows | Fastest median | Time | Speedup over Pandas |
|---|---|---:|---:|
| Compute | DuckDB | 13.749 ms | 9.87x |
| CSV | Polars lazy | 41.707 ms | 6.97x |
| Parquet | Polars eager | 44.442 ms | 3.95x |

![Performance benchmark](outputs/figures/w5d3_w5d4_performance.png)

Timing results depend on the hardware, workload, execution order
and caching conditions. Small timing differences should be
interpreted alongside measurement variability.

[Performance analysis](docs/w5d3_w5d4_performance_analysis.md)
· [Benchmark summary](outputs/benchmarks/benchmark_summary.csv)

## 6. Indian business capstone

### Industry representation among NSE 500 constituents

The capstone investigates how companies are distributed across
industries in the supplied NSE 500 snapshot.

| Metric | Result |
|---|---:|
| Companies | 500 |
| Industries | 20 |
| Financial Services | 98 companies |
| Financial Services share | 19.6% |
| Top two industry share | 33.4% |
| Top five industry share | 55.8% |
| Top ten industry share | 78.4% |
| Company-count HHI | 909.52 |
| Effective industry count | 10.99 |
| Shannon entropy | 3.841652 bits |

![Industry representation](outputs/figures/day05/01_top_industries.png)

![Cumulative representation](outputs/figures/day05/02_cumulative_representation.png)

![Series distribution](outputs/figures/day05/03_series_distribution.png)

![Industry concentration](outputs/figures/day05/04_industry_concentration.png)

### Business findings

Financial Services and Capital Goods together represent 33.4% of
companies. The five largest industries account for 55.8%.

Analysts building company samples should consider industry-stratified
sampling to preserve representation. Smaller industries may require
additional attention when comparing industry-level outcomes.

These measures describe company counts. Market capitalization,
investment returns, index weights and financial performance are
outside the scope of the supplied dataset.

[Capstone report](docs/w5d5_capstone_report.md)
· [Business metrics](reports/day05/02_business_metrics.json)

## 7. Technology stack

| Technology | Contribution |
|---|---|
| Python 3.11 | Analysis and automation |
| Pandas and NumPy | Reference calculations |
| PandasAI | Natural language analytics |
| Ollama | Local model inference |
| Docker | Isolated code execution |
| Sweetviz and AutoViz | Automated EDA |
| DuckDB | SQL-based file analytics |
| Polars | Eager and lazy processing |
| PyArrow | Columnar data interoperability |
| Matplotlib | Visualizations |
| Pytest and Ruff | Testing and code quality |

## 8. Repository structure

| Directory | Contents |
|---|---|
| scripts/ | Analysis and validation scripts |
| notebooks/ | Executed analytical notebooks |
| tests/ | Automated tests |
| docs/ | Findings and methodology |
| reports/ | Validation reports and audit evidence |
| outputs/benchmarks/ | Raw timings and benchmark summaries |
| outputs/eda_reports/ | Automated EDA reports |
| outputs/exports/ | Analytical exports |
| outputs/figures/ | Generated charts |
| screenshots/ | Visual evidence |

## 9. Reproduction and setup

Use Python 3.11 and execute commands from the repository root.

Separate virtual environments are used for AI analytics,
automated EDA and performance benchmarking to manage
dependency compatibility.

### Required datasets

- Week 2 cleaned Superstore CSV
- NSE 500 constituent CSV

### Environment snapshots

- requirements-day01-lock.txt
- requirements-benchmark.txt
- outputs/eda_reports/day02/requirements-eda.txt

### Quality assurance commands

    python -m ruff format --check week-05/scripts week-05/tests
    python -m ruff check week-05/scripts week-05/tests
    python -m pytest week-05/tests -v

### Implementation scripts

| Script | Responsibility |
|---|---|
| pandasai_analysis.py | Natural language analytics |
| retry_w5d1.py | Assisted order-value evaluation |
| week05_eda.py | Automated exploratory analysis |
| week05_files.py | Duplicate auditing and DuckDB |
| week05_files.py --benchmark | Performance benchmarking |
| finalize_day34.py | Cross-engine reconciliation |
| indian_business_eda.py | NSE 500 capstone |
| retry_day05_ai.py | Assisted AI evaluation |

AI execution requires Ollama, the configured local language
model and a running Docker engine.

Retry execution requires the corresponding original audit evidence.

## 10. Quality assurance

| Validation | Result |
|---|---|
| Automated tests | 47 passed |
| Executed notebooks | 5 |
| Benchmark measurements | 180 |
| Benchmark configurations | 36 |
| Cross-engine reconciliation | Passed |
| Dataset preservation | Passed |
| Superstore first-attempt accuracy | 90% |
| NSE first-attempt accuracy | 40% |
| Combined resolution across attempts | 20/20 |

Original AI responses and assisted retry results are retained
separately for transparent evaluation.

## 11. Limitations

- Local language model predictions required assisted retries.
- Benchmark results depend on hardware and execution conditions.
- The NSE dataset represents a single constituent snapshot.
- Company counts cannot establish market capitalization or returns.
- Two potentially matching order lines were retained pending
  confirmation from the original data source.

## 12. Conclusion

The project demonstrates a reproducible workflow for business
data exploration, natural language querying, analytical engine
comparison and independent result validation.

The implementation highlights the importance of verifying
AI-generated answers against deterministic calculations before
using them in business decision-making.
