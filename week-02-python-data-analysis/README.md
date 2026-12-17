\# Python for Data Analysis



\### Week 02 | SQL Business Intelligence with Vanna AI



!\[Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square\&logo=python\&logoColor=white)

!\[Pandas](https://img.shields.io/badge/Pandas-2.2.3-150458?style=flat-square\&logo=pandas)

!\[NumPy](https://img.shields.io/badge/NumPy-1.26.4-013243?style=flat-square\&logo=numpy)

!\[Tests](https://img.shields.io/badge/Tests-84%20Passed-2EA44F?style=flat-square)

!\[Ruff](https://img.shields.io/badge/Code%20Quality-Passed-2EA44F?style=flat-square)

!\[Data Quality](https://img.shields.io/badge/Data%20Quality-74%2F74-2EA44F?style=flat-square)



A modular Python analytics workflow that transforms historical

retail transaction data into actionable business insights through

statistical analysis, customer intelligence, automated data quality

validation, and time-series feature engineering.



| Project Information | Details |

|---|---|

| Organization | Cynaris Solutions |

| Internship Project | SQL Business Intelligence with Vanna AI |

| Assignment | Week 02 — Python for Data Analysis |

| Dataset | Superstore Sales |

| Development Approach | Modular, test-driven, reproducible analytics |

| Implementation Status | All nine confirmed tasks verified |



\---



\## Overview



This project establishes the analytical foundation for a

natural-language business intelligence system.



Building on the data preparation and SQL foundations completed

during Week 1, the implementation uses Python to analyze

business performance, investigate customer purchasing behavior,

identify historical revenue patterns, and establish reliable

data quality controls.



The resulting analytical outputs support the broader Vanna AI

business intelligence project by providing validated data,

business metrics, and documented analytical methodologies.



\### Project Highlights



| 9 | 84 | 74 | 19 | 7 |

|:---:|:---:|:---:|:---:|:---:|

| Verified Tasks | Passing Tests | Quality Checks | Visualizations | Executed Notebooks |



\---



\## Analytical Workflow



```text

Week 1 Validated Dataset

&#x20;          |

&#x20;          v

&#x20; KPI Visualization

&#x20;          |

&#x20;          v

&#x20; Advanced Pandas Analysis

&#x20;          |

&#x20;          v

&#x20; Exploratory Data Analysis

&#x20;          |

&#x20;          v

&#x20; Customer Intelligence

&#x20;          |

&#x20;          v

&#x20; Data Cleaning \& Validation

&#x20;          |

&#x20;          v

&#x20; NumPy Feature Engineering

&#x20;          |

&#x20;          v

&#x20; Business Insights \& Reports

```



Each analytical component is implemented using reusable Python

functions, supported by automated tests and reproducible

execution scripts.



\---



\## Dataset



The analysis uses the Superstore Sales dataset containing

historical retail transactions recorded between January 2014

and December 2017.



| Metric | Value |

|---|---:|

| Transaction records | 9,994 |

| Original features | 21 |

| Unique customers | 793 |

| Unique orders | 5,009 |

| Unique products | 1,862 |

| Total revenue | 2,297,200.86 |

| Total profit | 286,397.02 |

| Monthly observations | 48 |

| Weekly observations | 209 |

| Missing source values | 0 |

| Duplicate source records | 0 |



Financial values are expressed in the original dataset units.



\---



\## Implementation



\### Day 01 — Business Intelligence Visualization



Developed foundational and advanced visualizations to

communicate business performance across time, geography,

product categories, and historical revenue benchmarks.



\- Monthly revenue trends

\- Regional revenue comparison

\- Category revenue distribution

\- Subcategory performance

\- Region-month revenue heatmap

\- Hierarchical revenue treemap

\- KPI bullet chart



\*\*Deliverables:\*\* Two executed notebooks, seven visualizations,

and technical reports.



\### Day 02 — Advanced Pandas \& Time-Series Analysis



Implemented advanced aggregation and statistical decomposition

to investigate historical revenue behavior.



\- Region-category pivot tables

\- Daily revenue aggregation

\- Seven-day rolling averages

\- Monthly revenue resampling

\- Additive seasonal decomposition

\- Seasonal peak identification



\*\*Deliverables:\*\* Two executed notebooks, three visualizations,

three analytical CSV exports, and a technical report.



\### Day 03 — Exploratory Data Analysis \& Customer Intelligence



Analyzed transaction characteristics and customer purchasing

behavior using statistical and revenue-based methods.



\- Numerical distribution analysis

\- Regional boxplot comparisons

\- Pearson correlation analysis

\- Interquartile range outlier detection

\- Monthly customer cohort retention

\- Revenue-based customer segmentation

\- Average order value analysis

\- Regional reach and category preferences



\*\*Deliverables:\*\* Two executed notebooks, seven visualizations,

nine analytical CSV exports, and a technical report.



\### Day 04 — Data Cleaning \& Quality Engineering



Developed reusable cleaning functions and automated validation

rules to improve analytical reliability.



\- Column name normalization

\- Exact duplicate detection and removal

\- Median-based numerical imputation

\- Date parsing and data type correction

\- Schema and identifier validation

\- Business rule enforcement

\- Three-standard-deviation outlier detection

\- Automated PASS/FAIL reporting



\*\*Deliverables:\*\* Cleaning pipeline, quality validation script,

cleaned dataset, audit file, quality reports, and automated tests.



All 74 production data quality checks passed.



\### Day 05 — NumPy Analytics \& Feature Engineering



Implemented vectorized numerical operations to calculate

historical revenue growth and smooth weekly revenue patterns.



\- Monthly growth using `numpy.diff()`

\- Four-week moving averages

\- Maximum and minimum revenue identification

\- Calendar-based feature alignment

\- Validated many-to-one feature joins

\- Transaction-level feature enrichment



\*\*Deliverables:\*\* Executed notebook, two visualizations,

three analytical CSV exports, and a technical report.



The enriched dataset contains 9,994 records and 27 features,

preserving all original transaction fields.



\---



\## Visualization Gallery



A selection of the 19 generated analytical visualizations.



\### Revenue Performance



!\[Monthly revenue trend](outputs/figures/day_01/01_monthly_revenue_trend.png)



Monthly revenue trends highlight fluctuations and historical

business performance throughout the observation period.



\### Product Category Intelligence



!\[Category revenue treemap](outputs/figures/day_01/06_category_treemap.png)



Hierarchical revenue analysis illustrates the contribution

of product categories and subcategories.



\### Seasonal Revenue Patterns



!\[Seasonal decomposition](outputs/figures/day_02/09_seasonal_decomposition.png)



Historical revenue is decomposed into observed, trend,

seasonal, and residual components.



\### Customer Retention



!\[Customer cohort retention](outputs/figures/day_03/14_cohort_retention_heatmap.png)



Cohort analysis measures subsequent purchasing activity

relative to each customer's first recorded purchase month.



\### Customer Segmentation



!\[Customer segment profiles](outputs/figures/day_03/15_customer_segment_profiles.png)



Revenue-based segmentation identifies differences in customer

value, revenue contribution, and average order value.



\### Weekly Revenue Smoothing



!\[Four-week moving average](outputs/figures/day_05/19_weekly_moving_average.png)



A trailing four-week moving average reduces short-term

fluctuations and highlights broader historical revenue patterns.



\[View all visualizations](outputs/figures/)



\---



\## Key Business Insights



| Business Indicator | Finding |

|---|---|

| Leading region | West |

| Leading product category | Technology |

| Leading product subcategory | Phones |

| Highest revenue month | November 2017 |

| Maximum monthly revenue | 118,447.82 |

| Lowest revenue month | February 2014 |

| Minimum monthly revenue | 4,519.89 |

| Strongest estimated seasonal month | December |

| High-value customer revenue share | 64.83% |

| Weighted month-one customer retention | 9.96% |

| Highest four-week moving average | 27,948.30 |

| Negative-profit order lines | 1,871 |



\### Business Implications



\*\*Customer prioritization:\*\* High-value customers account for

nearly two-thirds of recorded revenue, indicating an opportunity

for targeted customer retention strategies.



\*\*Seasonal planning:\*\* Stronger estimated year-end seasonal

effects may inform future inventory and promotional planning,

subject to further forecasting validation.



\*\*Profitability investigation:\*\* Negative-profit transactions

and the observed negative association between discounts and

profit warrant further business investigation.



\*\*Data reliability:\*\* Automated quality checks establish a

validated foundation for downstream business intelligence

and natural-language database querying.



\---



\## Technology Stack



| Category | Technologies |

|---|---|

| Programming | Python 3.11 |

| Data Processing | Pandas, NumPy |

| Visualization | Matplotlib, Seaborn, Plotly |

| Static Chart Export | Kaleido |

| Statistical Analysis | Statsmodels |

| Analytical Environment | Jupyter, IPython |

| Notebook Automation | NBFormat, NBClient |

| Testing | Pytest |

| Code Quality | Ruff |

| Version Control | Git, GitHub |



Exact installed package versions are recorded in

\[requirements.txt](requirements.txt).



\---



\## Repository Structure



```text

week-02-python-data-analysis/

|

+-- notebooks/

|   +-- 01_initial_kpi_visualizations.ipynb

|   +-- 02_advanced_visualizations.ipynb

|   +-- 03_pandas_advanced_analysis.ipynb

|   +-- 04_seasonal_decomposition.ipynb

|   +-- 05_comprehensive_eda.ipynb

|   +-- 06_cohort_segment_analysis.ipynb

|   +-- 09_numpy_time_series.ipynb

|

+-- scripts/

|   +-- initial_visualizations.py

|   +-- advanced_visualizations.py

|   +-- advanced_pandas.py

|   +-- customer_analytics.py

|   +-- data_cleaning.py

|   +-- data_quality_report.py

|   +-- numpy_analytics.py

|   +-- execute_w2d1t1.py

|   +-- execute_w2d1t2.py

|   +-- execute_day02.py

|   +-- execute_day03.py

|   +-- execute_day05.py

|   +-- build_weekly_report.py

|

+-- tests/

|   +-- test_initial_visualizations.py

|   +-- test_advanced_visualizations.py

|   +-- test_day02.py

|   +-- test_day03.py

|   +-- test_day04.py

|   +-- test_day05.py

|

+-- outputs/

|   +-- exports/

|   +-- figures/

|       +-- day_01/

|       +-- day_02/

|       +-- day_03/

|       +-- day_05/

|

+-- reports/

+-- .gitignore

+-- README.md

+-- requirements.txt

+-- requirements_traceability.md

+-- submission_checklist.md

```



\### Design Principles



\- Analytical logic is separated from execution scripts.

\- Notebook execution is automated.

\- Generated outputs are organized independently of source code.

\- Automated tests cover numerical correctness and edge cases.

\- Original transaction records are preserved.

\- Environment-specific files and selected detailed datasets

&#x20; are excluded from version control.



\---



\## Getting Started



\### Prerequisites



\- Python 3.11

\- Git

\- Google Chrome or a compatible browser for Kaleido

\- Access to the original Superstore dataset

\- Completed Week 1 data preparation



\### Installation



Clone the repository:



```bash

git clone https://github.com/Sankarshancn-lab/cynaris-solutions-internship.git

cd cynaris-solutions-internship

```



Create a virtual environment if one does not already exist:



```cmd

python -m venv .venv

.venv\\Scripts\\activate

```



Install the Week 2 dependencies:



```cmd

python -m pip install -r week-02-python-data-analysis/requirements.txt

python -m pip check

```



\### Input Dataset



The analytical workflow requires the validated dataset

generated during Week 1:



```text

data/processed/superstore_cleaned.csv

```



Complete the Week 1 data preparation workflow before executing

Week 2.



Detailed transaction-level datasets are not distributed through

this Week 2 directory.



\---



\## Reproducing the Analysis



Run the following commands sequentially from the repository root.



```cmd

python week-02-python-data-analysis/scripts/execute_w2d1t1.py

python week-02-python-data-analysis/scripts/execute_w2d1t2.py

python week-02-python-data-analysis/scripts/execute_day02.py

python week-02-python-data-analysis/scripts/execute_day03.py

python week-02-python-data-analysis/scripts/data_cleaning.py

python week-02-python-data-analysis/scripts/data_quality_report.py

python week-02-python-data-analysis/scripts/execute_day05.py

python week-02-python-data-analysis/scripts/build_weekly_report.py

```



The scripts generate analytical datasets, visualizations,

executed notebooks, and technical reports.



Day 05 depends on the cleaned dataset generated during Day 04.



\---



\## Testing \& Quality Assurance



The implementation includes automated regression testing

for analytical functions, data transformations, statistical

calculations, and feature alignment.



\### Run Quality Checks



```cmd

python -m ruff check week-02-python-data-analysis

python -m ruff format --check week-02-python-data-analysis

python -m pytest week-02-python-data-analysis/tests -q -W error

```



\### Verified Results



| Quality Metric | Result |

|---|---:|

| Automated tests passed | 84/84 |

| Failed tests | 0 |

| Test warnings | 0 |

| Ruff violations | 0 |

| Production data quality checks | 74/74 |

| Executed notebooks | 7/7 |

| Validated visualizations | 19/19 |

| Broken documentation links | 0 |

| Original records preserved | 9,994/9,994 |



\### Financial Reconciliation



| Metric | Original Dataset | Enriched Dataset |

|---|---:|---:|

| Records | 9,994 | 9,994 |

| Revenue | 2,297,200.8603 | 2,297,200.8603 |

| Profit | 286,397.0217 | 286,397.0217 |

| Features | 21 | 27 |



All original transaction-level fields remain unchanged

during feature enrichment.



\---



\## Task Completion



| Task | Implementation | Status |

|---|---|:---:|

| W2D1T1 | Initial KPI visualizations | Verified |

| W2D1T2 | Advanced visualizations | Verified |

| W2D2T1 | Advanced Pandas analysis | Verified |

| W2D2T2 | Seasonal decomposition | Verified |

| W2D3T1 | Comprehensive EDA | Verified |

| W2D3T2 | Customer cohort and segmentation | Verified |

| W2D4T1 | Data cleaning pipeline | Verified |

| W2D4T2 | Automated quality validation | Verified |

| W2D5T1 | NumPy time-series analysis | Verified |

| W2D5T2 | NumPy batch KPI processing | Pending confirmation |



\*\*Verified completion: 9/9 confirmed tasks.\*\*



W2D5T2 remains outside the verified implementation scope

until its official requirements are confirmed.



\---



\## Documentation



| Document | Description |

|---|---|

| \[Weekly Technical Report](reports/weekly_report.md) | Consolidated methodology, implementation and findings |

| \[Requirements Traceability](requirements_traceability.md) | Task-to-implementation and validation mapping |

| \[Initial Visualizations](reports/w2d1t1_initial_visualizations.md) | Foundational KPI analysis |

| \[Advanced Visualizations](reports/w2d1t2_advanced_visualizations.md) | Advanced business intelligence charts |

| \[Visualization Validation](reports/w2d1t2_validation.md) | Advanced chart validation |

| \[Advanced Pandas](reports/day02_advanced_pandas_report.md) | Aggregation and seasonal analysis |

| \[Customer Analytics](reports/day03_customer_analytics_report.md) | EDA, retention and segmentation |

| \[Data Quality](reports/day04_data_quality_report.md) | Cleaning methodology and validation results |

| \[NumPy Analysis](reports/day05_numpy_analysis_report.md) | Growth, moving averages and feature engineering |

| \[Submission Checklist](submission_checklist.md) | Submission verification and outstanding items |



\---



\## Analytical Limitations



\- Historical correlations do not establish causation.

\- Seasonal decomposition describes historical patterns and

&#x20; is not a validated forecasting model.

\- First recorded purchase dates may differ from customers'

&#x20; actual first-ever purchases.

\- Revenue-based segments describe historical customer value.

\- Statistical outliers are not automatically data errors.

\- The KPI bullet chart uses a historical benchmark rather

&#x20; than an official company target.

\- Full-period revenue features are retrospective and would

&#x20; introduce temporal leakage if used directly for forecasting.

\- Boundary weeks and months may have partial date coverage.



\---



\## Data Availability



To avoid unintended redistribution, the following detailed

exports are retained locally and excluded from Git:



\- `clean_data.csv`

\- `customer_segments.csv`

\- `numpy_enriched_data.csv`



These files can be regenerated using the documented execution

workflow.



Dataset access, usage, and redistribution are subject to the

original dataset terms.



\---



\## Project Outcome



Week 02 establishes a validated analytical foundation for

the SQL Business Intelligence with Vanna AI internship project.



The implementation combines historical business analysis,

customer intelligence, automated data quality engineering,

and reproducible numerical feature processing within a

structured Python workflow.



\---



<div align="center">



\*\*Cynaris Solutions | SQL Business Intelligence with Vanna AI\*\*



Week 02 — Python for Data Analysis



Built with Python, supported by automated testing, and

documented for reproducibility.



</div>

