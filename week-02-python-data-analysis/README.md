\# Week 2 - Python for Data Analysis



!\[Python](https://img.shields.io/badge/Python-3.11-blue)

!\[Tests](https://img.shields.io/badge/Tests-84%20Passed-brightgreen)

!\[Code Quality](https://img.shields.io/badge/Ruff-Passed-brightgreen)

!\[Data Quality](https://img.shields.io/badge/Quality%20Checks-74%2F74-brightgreen)



\## 1. Project Overview



\- Company: Cynaris Solutions

\- Internship Project: SQL Business Intelligence with Vanna AI

\- Weekly Assignment: Week 2 - Python for Data Analysis

\- Dataset: Superstore Sales



This assignment implements a reproducible Python-based business

analytics workflow covering data visualization, advanced Pandas,

exploratory data analysis, customer analytics, data cleaning,

automated data quality validation and NumPy time-series analysis.



The implementation builds upon the validated Week 1 dataset

without modifying the original data or completed Week 1 work.



\## 2. Objectives



\- Develop professional business intelligence visualizations.

\- Perform advanced revenue aggregation using Pandas.

\- Analyze historical trends and seasonal patterns.

\- Identify statistical outliers and numerical relationships.

\- Perform customer cohort retention analysis.

\- Build revenue-based customer segments.

\- Implement reusable data cleaning functions.

\- Automate data quality validation.

\- Calculate vectorized revenue growth and moving averages.

\- Preserve original records through validated feature engineering.



\## 3. Dataset Summary



| Metric | Value |

|---|---:|

| Records | 9,994 |

| Original columns | 21 |

| Unique orders | 5,009 |

| Unique customers | 793 |

| Unique products | 1,862 |

| Revenue | 2,297,200.8603 |

| Profit | 286,397.0217 |

| Missing source values | 0 |

| Duplicate source records | 0 |

| Monthly observations | 48 |



Observation period: January 3, 2014 to December 30, 2017.



Revenue and profit are expressed in original dataset units.

No unsupported currency assumption is made.



\## 4. Task Completion



| Task ID | Description | Status |

|---|---|---|

| W2D1T1 | Initial KPI visualizations | Verified |

| W2D1T2 | Advanced visualizations | Verified |

| W2D2T1 | Pivot tables and time-series analysis | Verified |

| W2D2T2 | Seasonal decomposition | Verified |

| W2D3T1 | Comprehensive EDA | Verified |

| W2D3T2 | Cohort analysis and segmentation | Verified |

| W2D4T1 | Data cleaning pipeline | Verified |

| W2D4T2 | Automated data quality report | Verified |

| W2D5T1 | NumPy time-series analysis | Verified |

| W2D5T2 | NumPy batch KPI processing | Pending official confirmation |



Verified completion: 9 of 9 confirmed tasks.



\## 5. Technology Stack



| Technology | Purpose |

|---|---|

| Python | Programming and automation |

| Pandas | Data manipulation and aggregation |

| NumPy | Vectorized numerical calculations |

| Matplotlib | Statistical and business charts |

| Seaborn | Heatmaps and distributions |

| Plotly | Interactive chart construction |

| Kaleido | Plotly static PNG export |

| Statsmodels | Seasonal decomposition |

| Jupyter | Reproducible analytical notebooks |

| NBFormat | Notebook construction and validation |

| NBClient | Automated notebook execution |

| Pytest | Automated testing |

| Ruff | Linting and formatting |

| Git | Version control |



\## 6. Repository Structure



```text

week-02-python-data-analysis/

├── notebooks/

├── scripts/

├── tests/

├── outputs/

│   ├── exports/

│   └── figures/

├── reports/

├── screenshots/

├── README.md

├── requirements.txt

├── requirements_traceability.md

└── submission_checklist.md

```



\## 7. Setup and Installation



Requirements:



\- Python 3.11

\- Existing repository virtual environment

\- Chrome or a compatible browser for Kaleido PNG export



Run from the repository root on Windows CMD:



```cmd

.venv\\Scripts\\activate

python -m pip install -r week-02-python-data-analysis/requirements.txt

python -m pip check

```



The required input dataset is:



```text

data/processed/superstore_cleaned.csv

```



The dataset is produced and validated during Week 1.



\## 8. Execution Instructions



Run the following commands from the repository root.



\### Day 1 - Data Visualization



```cmd

python week-02-python-data-analysis/scripts/execute_w2d1t1.py

python week-02-python-data-analysis/scripts/execute_w2d1t2.py

```



\### Day 2 - Advanced Pandas



```cmd

python week-02-python-data-analysis/scripts/execute_day02.py

```



\### Day 3 - Exploratory Data Analysis



```cmd

python week-02-python-data-analysis/scripts/execute_day03.py

```



\### Day 4 - Data Cleaning and Quality



```cmd

python week-02-python-data-analysis/scripts/data_cleaning.py

python week-02-python-data-analysis/scripts/data_quality_report.py

```



\### Day 5 - NumPy Analysis



```cmd

python week-02-python-data-analysis/scripts/execute_day05.py

```



Day 5 depends on the cleaned dataset produced during Day 4.



\## 9. Visualization Samples



\### Monthly Revenue Trend



!\[Monthly Revenue](outputs/figures/day_01/01_monthly_revenue_trend.png)



\### Revenue Treemap



!\[Revenue Treemap](outputs/figures/day_01/06_category_treemap.png)



\### Seasonal Decomposition



!\[Seasonal Decomposition](outputs/figures/day_02/09_seasonal_decomposition.png)



\### Customer Cohort Retention



!\[Cohort Retention](outputs/figures/day_03/14_cohort_retention_heatmap.png)



\### Customer Segment Profiles



!\[Customer Profiles](outputs/figures/day_03/15_customer_segment_profiles.png)



\### Four-Week Moving Average



!\[Moving Average](outputs/figures/day_05/19_weekly_moving_average.png)



\## 10. Key Business Findings



\- West is the highest-revenue region.

\- Technology is the leading revenue category.

\- Phones is the highest-revenue category-subcategory combination.

\- November 2017 recorded the highest monthly revenue of 118,447.82.

\- December has the strongest estimated recurring seasonal effect.

\- February has the weakest estimated seasonal effect.

\- High-value customers contribute 64.83% of total revenue.

\- Weighted month-one customer retention is 9.96%.

\- A total of 1,871 negative-profit order lines are preserved.

\- Statistical outliers are flagged rather than automatically removed.



\## 11. Testing and Quality Assurance



```cmd

python -m ruff check week-02-python-data-analysis

python -m ruff format --check week-02-python-data-analysis

python -m pytest week-02-python-data-analysis/tests -q -W error

```



Latest verified results:



| Validation | Result |

|---|---|

| Automated tests | 84 passed |

| Test warnings | 0 |

| Failed tests | 0 |

| Ruff violations | 0 |

| Data quality checks | 74 of 74 passed |

| Executed notebooks | 7 |

| Reviewed visualizations | 19 |

| Original transaction records preserved | 9,994 |



\## 12. Analytical Limitations



\- Historical patterns do not establish causal relationships.

\- Seasonal decomposition is descriptive, not a validated forecast.

\- First recorded customer purchase may not be the first-ever purchase.

\- Statistical outliers are not necessarily data errors.

\- The bullet chart uses a historical benchmark rather than an

&#x20; official company target.

\- The enriched NumPy features contain retrospective information

&#x20; and must not be used directly as leakage-free forecasting inputs.



\## 13. Documentation



Detailed task reports are available in the reports directory.



\- \[Weekly technical report](reports/weekly_report.md)

\- \[Requirements traceability](requirements_traceability.md)

\- \[Submission checklist](submission_checklist.md)



\## 14. Conclusion



The Week 2 assignment demonstrates a modular, tested and

reproducible Python analytics workflow.



All nine confirmed tasks have been implemented and validated

using the Superstore dataset.



The implementation preserves original records, reconciles

financial calculations and produces documented business insights.


## 15. Dataset Availability

Transaction-level and customer-level CSV exports are retained locally and excluded from Git to avoid unintended data redistribution. These files can be regenerated using the documented execution commands. Dataset access and redistribution remain subject to the original dataset terms.
