# Cynaris Solutions — Data Analytics Internship Portfolio

An end-to-end data analytics portfolio covering SQL, business intelligence, statistical analysis, machine learning and AI-assisted analytics.

**Sankarshan C N | M.Tech Data Science | JSS ATE, Bengaluru**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-Analytics-336791)
![Power BI](https://img.shields.io/badge/Power_BI-Dashboards-F2C811)
![DuckDB](https://img.shields.io/badge/DuckDB-Analytics-FFF000)
![Pandas](https://img.shields.io/badge/Pandas-Data_Analysis-150458?logo=pandas)
![Streamlit](https://img.shields.io/badge/Streamlit-MetricLoom-FF4B4B?logo=streamlit&logoColor=white)

## Portfolio Highlights

- **Business analytics:** Analyzed 9,994 Superstore records covering 5,009 orders, $2.30M in revenue, $286K in profit and a 12.47% profit margin.
- **Business intelligence:** Developed a Power BI dashboard with a star schema, 16 DAX measures, 4 report pages, 42 visuals and row-level security.
- **Natural-language SQL:** Improved Vanna query accuracy from 9/10 to 10/10 on the same evaluation questions after adding domain retrieval.
- **Machine learning:** Achieved 95.45% recall, 71.55% precision and 0.984 ROC AUC on a held-out loss prediction dataset.

## Projects

| Week | Project | Technologies | Key Result |
|---|---|---|---|
| 01 | [Data Foundations & SQL](week-01-data-foundations-sql/) | SQLite, DuckDB, SQL | Data pipeline, advanced queries and business KPI exports |
| 02 | [Python Data Analysis](week-02-python-data-analysis/) | Pandas, NumPy | Exploratory analysis, cohort analysis, segmentation and data quality checks |
| 03 | [Business Intelligence Dashboards](week-03-data-visualization-dashboards/) | Power BI, DAX, Excel, Looker Studio | 16 DAX measures, 4 report pages, 42 visuals and row-level security |
| 04 | [Statistical Analytics](week-04/) | Python, Statistics, ARIMA | Statistical inference, regression and revenue forecasting |
| 05 | [Advanced Analytics & Benchmarking](week-05/) | PandasAI, Ollama, DuckDB, Polars | Automated EDA, analytical engine benchmarks and NSE 500 capstone |
| 06 | [Natural-Language SQL & CRM Analytics](week-06/) | Vanna AI, Superset, SQL | Query accuracy improved from 90% to 100% on the same 10-question evaluation |
| 07 | [MetricLoom BI](week-07/) | Streamlit, Vanna AI, SQL | AI-assisted analytics application with read-only SQL |
| 08 | [AI Reporting & API Integration](week-08/) | Python, PowerPoint, FastAPI | Executive summaries, presentation exports and API service |
| 09 | [ML Experiment Tracking & A/B Testing](week-09/) | MLflow, Machine Learning, Statistics | Held-out recall: 95.45%; precision: 71.55%; ROC AUC: 0.984 |
| 10 | [Sales Forecasting & Anomaly Detection](week-10/) | ARIMA, Python | ARIMA test MAE: $5,668.59; WAPE: 25.05% |
| 11 | Stakeholder Reporting | TODO | Deferred; implementation incomplete |
| 12 | [MetricLoom Final Capstone](week-12/) | Python, DuckDB, Streamlit | Capstone published on the `upgrade/p74-sales-analytics` branch |

## Featured Project — MetricLoom BI

MetricLoom is an AI-assisted business intelligence application designed to help users explore business data through natural-language questions and analytical reports.

The project combines natural-language SQL, read-only database access and an interactive analytics interface.

```mermaid
flowchart LR
    A[Business Question] --> B[MetricLoom Streamlit App]
    B --> C[AI-Assisted Query Generation]
    C --> D[Read-Only SQL]
    D --> E[Analytical Database]
    E --> F[Query Results]
    F --> G[KPIs and Visualizations]
```

### Core Capabilities

- Natural-language interaction with structured business data.
- Read-only SQL for analytical queries.
- Interactive business intelligence dashboards.
- Business KPI exploration and AI-assisted analytics.

[Explore MetricLoom BI](week-07/) · [View the Final Capstone](week-12/)

## Application Preview

**Week 6 — CRM Analytics Dashboard**

![CRM Analytics Dashboard](week-06/screenshots/day_05/W6D5_01_crm_dashboard.png)

## Skills Demonstrated

| Skill Area | Practical Experience |
|---|---|
| Data Analysis | Exploratory analysis, data cleaning, cohort analysis, segmentation and KPI reporting |
| SQL | Analytical queries, database pipelines and read-only data access |
| Business Intelligence | Power BI, DAX, dimensional modeling, Excel, Looker Studio and Superset |
| Statistical Analysis | Statistical inference, regression and A/B testing |
| Machine Learning | Loss prediction, model evaluation, time-series forecasting and anomaly detection |
| AI-Assisted Analytics | Vanna AI, Ollama, PandasAI and natural-language SQL |
| Software Development | Streamlit, FastAPI, MLflow, automated testing and Git version control |
| Business Communication | Executive summaries, analytical dashboards and PowerPoint reporting |

## Quick Start

**Requirements:** Python 3.11 and Git.

For a fresh installation only, run these commands from a parent directory outside any existing repository. If the repository is already cloned, skip this step and use its root directory.

```cmd
git clone --branch upgrade/p74-sales-analytics https://github.com/Sankarshancn-lab/cynaris-solutions-internship.git
cd cynaris-solutions-internship
```

On Windows, verify that the Python command points to Python 3.11. Create a virtual environment only if one does not already exist:

```cmd
python --version
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip check
```

If a virtual environment already exists, skip the creation command and activate it instead. Each weekly project has its own setup instructions and dependency requirements. Refer to the relevant project documentation before running its scripts or applications.

- [Dataset Setup](data/README.md)
- [Internship Progress Tracker](docs/internship_progress.md)
- [Final Capstone Documentation](week-12/README.md)

## Data and Limitations

The Superstore dataset is the primary dataset used for business analytics throughout the internship.

| Business Metric | Value |
|---|---:|
| Records | 9,994 |
| Orders | 5,009 |
| Revenue | $2.30M |
| Profit | $286K |
| Profit Margin | 12.47% |

- Raw datasets, databases, virtual environments and runtime artifacts are excluded from Git.
- Dataset redistribution permissions must be reviewed before sharing underlying data.
- Vanna accuracy improvements were measured on the same 10 questions and do not establish performance on unseen questions.
- Machine learning and forecasting metrics represent the reported experimental evaluations, not guaranteed real-world performance.
- Some additional Week 3 and Week 6 implementation files remain under local review.
- Week 11 is incomplete.
- The CI workflow covers weekly Python syntax validation, Week 1 pytest and six Week 12 fixture-based self-tests. Successful GitHub CI execution remains to be verified.
- This repository demonstrates internship implementations and technical experiments, not a production deployment.

## Contact

**Sankarshan C N**
M.Tech — Data Science
JSS ATE, Bengaluru

- **GitHub:** [Sankarshancn-lab](https://github.com/Sankarshancn-lab)
- **LinkedIn:** TODO
- **Email:** TODO
