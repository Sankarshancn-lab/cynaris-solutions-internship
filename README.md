# Cynaris Solutions | Data Analytics Internship Portfolio

> Turning raw data into actionable business intelligence.

![Python](https://img.shields.io/badge/Python-3.11.9-3776AB?logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-Analytics-336791)
![Power BI](https://img.shields.io/badge/Power_BI-Dashboards-F2C811)
![DuckDB](https://img.shields.io/badge/DuckDB-Analytics-FFF000)
![Pandas](https://img.shields.io/badge/Pandas-Data_Analysis-150458?logo=pandas)
![Streamlit](https://img.shields.io/badge/Streamlit-MetricLoom-FF4B4B?logo=streamlit)
![Git](https://img.shields.io/badge/Git-Version_Control-F05032?logo=git)

## Overview

A comprehensive technical portfolio documenting my work as a
**Data Analyst Intern at Cynaris Solutions Pvt. Ltd.**

This repository covers business analytics, SQL, data engineering,
business intelligence, statistical analysis, machine learning and
AI-assisted analytics through structured weekly assignments.

Each assignment is independently maintained to ensure modularity,
reproducibility and transparent progress tracking.

The independent final Vanna AI client project is maintained separately.

## Internship Details

| Particular | Details |
|---|---|
| Intern | Sankarshan C N |
| Organization | Cynaris Solutions Pvt. Ltd. |
| Role | Data Analyst Intern |
| Duration | 11 October 2026 – 11 January 2027 |
| Academic Program | M.Tech – Data Science |
| Institution | JSS Academy of Technical Education, Bengaluru |
| Domain | Data Analytics and Business Intelligence |

## Portfolio Highlights

- Analyzed 9,994 Superstore records across 5,009 orders.
- Evaluated $2.30 million in revenue and approximately $286K in profit.
- Developed Power BI dashboards with 16 DAX measures, 4 report pages,
  42 visuals and row-level security.
- Improved Vanna AI query accuracy from 90% to 100% on the same
  10-question evaluation set.
- Achieved a reported 95.45% recall, 71.55% precision and 0.984 ROC AUC
  on a held-out loss prediction dataset.
- Developed AI-assisted business intelligence applications,
  analytical dashboards and automated reporting workflows.

## Weekly Internship Portfolio

| Week | Project | Technologies |
|---|---|---|
| 01 | [Data Foundations and SQL](week-01-data-foundations-sql/) | SQLite, DuckDB, SQL |
| 02 | [Python Data Analysis](week-02-python-data-analysis/) | Pandas, NumPy |
| 03 | [Business Intelligence Dashboards](week-03-data-visualization-dashboards/) | Power BI, DAX, Excel, Looker Studio |
| 04 | [Statistical Analytics](week-04/) | Python, Statistics, ARIMA |
| 05 | [Advanced Analytics and Benchmarking](week-05/) | PandasAI, Ollama, DuckDB, Polars |
| 06 | [Natural-Language SQL and CRM Analytics](week-06/) | Vanna AI, Superset, SQL |
| 07 | [MetricLoom BI](week-07/) | Streamlit, Vanna AI, SQL |
| 08 | [AI Reporting and API Integration](week-08/) | Python, PowerPoint, FastAPI |
| 09 | [ML Experiment Tracking and A/B Testing](week-09/) | MLflow, Machine Learning, Statistics |
| 10 | [Sales Forecasting and Anomaly Detection](week-10/) | ARIMA, Python |
| 11 | [Stakeholder Reporting](week-11/) | Executive Reporting, Dashboards |
| 12 | [MetricLoom Capstone](week-12/) | Python, DuckDB, Streamlit |

For detailed implementation and validation status, refer to the
[Internship Progress Tracker](docs/internship_progress.md).

## Featured Project — MetricLoom BI

MetricLoom BI is an AI-assisted business intelligence application
designed to help users explore structured business data through
natural-language questions and interactive analytical reports.

### Architecture

```mermaid
flowchart LR
    A[Business Question] --> B[MetricLoom BI]
    B --> C[AI-Assisted SQL Generation]
    C --> D[Read-Only SQL Execution]
    D --> E[Analytical Database]
    E --> F[Validated Query Results]
    F --> G[KPIs and Visualizations]
```

### Core Capabilities

- Natural-language interaction with business data.
- AI-assisted SQL generation.
- Read-only analytical database access.
- Interactive data visualizations.
- Business KPI exploration.
- Automated analytical reporting.

[Explore MetricLoom BI](week-07/) |
[Explore the Capstone](week-12/)

## Application Preview

### CRM Analytics Dashboard

![CRM Analytics Dashboard](week-06/screenshots/day_05/W6D5_01_crm_dashboard.png)

## Skills and Technologies

| Category | Technologies and Skills |
|---|---|
| Programming | Python, SQL |
| Data Processing | Pandas, NumPy, Polars |
| Databases | SQLite, DuckDB, SQLAlchemy |
| Business Intelligence | Power BI, DAX, Superset, Looker Studio, Excel |
| Visualization | Matplotlib, Streamlit |
| Machine Learning | Classification, Model Evaluation, MLflow |
| Statistical Analysis | Regression, A/B Testing, ARIMA |
| Artificial Intelligence | Vanna AI, Ollama, PandasAI |
| API Development | FastAPI |
| Testing | pytest |
| Code Quality | Ruff |
| Version Control | Git, GitHub |

## Superstore Business Metrics

| Metric | Value |
|---|---:|
| Dataset Records | 9,994 |
| Total Orders | 5,009 |
| Total Revenue | $2.30M |
| Total Profit | $286K |
| Profit Margin | 12.47% |

## Getting Started

### Prerequisites

- Python 3.11.9
- Git
- Windows Command Prompt
- Required project datasets

### Environment Setup

Run the following commands from the repository root.

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip check
```

If a virtual environment already exists, activate it instead of
creating a new one.

Individual weekly projects may have additional dependencies and
environment requirements. Refer to their respective documentation.

## Documentation

- [Week 01 Documentation](week-01-data-foundations-sql/README.md)
- [Dataset Setup Guide](data/README.md)
- [Internship Progress Tracker](docs/internship_progress.md)
- [Capstone Documentation](week-12/README.md)

## Engineering Standards

- Clean and modular code architecture.
- Reproducible development environments.
- Automated testing and validation.
- Data accuracy and integrity.
- Structured technical documentation.
- Responsible data management.
- Consistent version control practices.

## Continuous Integration

GitHub Actions is used to support automated quality checks, including:

- Python syntax validation.
- Week 01 automated testing.
- Week 12 fixture-based self-tests.

The latest workflow results are available under the repository's
**Actions** tab.

## Data Privacy and Limitations

- Raw datasets, local databases, virtual environments and runtime
  artifacts are excluded from Git.
- Data redistribution permissions must be verified before public sharing.
- Vanna AI accuracy was evaluated using the same 10 questions and
  does not establish performance on unseen questions.
- Machine learning and forecasting metrics represent experimental
  evaluations rather than guaranteed production performance.
- Weekly implementation, testing and submission status must be
  verified independently.
- This repository represents internship implementations and technical
  experiments rather than a production deployment.

The repository should remain private until the necessary
organizational clearance is obtained.

## Author

**Sankarshan C N**

Data Analyst Intern | Cynaris Solutions Pvt. Ltd.  
M.Tech – Data Science  
JSS Academy of Technical Education, Bengaluru

**GitHub:** [Sankarshancn-lab](https://github.com/Sankarshancn-lab)

---

*From raw data to actionable insights — one milestone at a time.*