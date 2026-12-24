# MetricLoom BI

**Ask business questions. Explore data. Make informed decisions.**

A local, AI-assisted business intelligence application that brings natural-language analytics, automated exploratory data analysis (EDA), interactive visualization and read-only SQL querying into one workspace.

| | |
|---|---|
| Project | P74 — Week 7: AI Data Analyst and Business Intelligence |
| Developer | Sankarshan C N |
| Internship | Data Analyst Intern — Cynaris Solutions Pvt. Ltd. |
| Application | Python / Streamlit |
| Validation | 73 automated tests passed; local integration benchmarks completed |

## 1. Business problem

Business teams often depend on analysts to write SQL, prepare spreadsheets, identify data-quality issues and build repetitive reports. This can delay decisions and make it difficult for non-technical users to explore data independently.

MetricLoom BI addresses this problem by combining four analytical capabilities: conversational analytics, automated data profiling, chart generation and database querying.

Its central design principle is:

> The AI interprets the question; Pandas or SQLite calculates the answer.

Instead of relying on a language model to guess business figures, the application uses a validated analytical plan or SQL query to calculate results from the actual data.

### Objectives

- Enable business users to ask questions in everyday language.
- Identify missing values, duplicate records, data types and statistical patterns.
- Create interactive charts from datasets and analytical results.
- Translate business questions into executable, read-only SQL using Vanna AI.
- Keep data processing local and make results inspectable and exportable.

## 2. Internship task mapping

| Task | Implemented deliverable | Validation |
|---|---|---|
| W7D1 | CSV upload, data-quality inspection, PandasAI and local LLM analytics | 6/6 live benchmark questions |
| W7D2 | Automated EDA with ydata-profiling and SweetViz; downloadable HTML reports | 2/2 profiling engines |
| W7D3 | Plotly and Apache ECharts; automatic chart recommendations and chart-data export | 8/8 chart types |
| W7D4 | Vanna AI, ChromaDB and Ollama integration with guarded SQLite execution | 9/9 live SQL questions |
| W7D5 | Integrated BI workspace, executive KPIs, histories, exports and system status | Integrated application tests |

Source-level linting and all 73 automated tests passed after the rebranding and directory cleanup. Manual screenshot evidence is retained separately; the complete post-rebrand visual review and repository submission are separate acceptance steps.

## 3. Application modules

| Module | What it does |
|---|---|
| **Data Workspace** | Load the Superstore sample or upload a CSV. Preview records, data types, missing cells, duplicates and unique values. Export the column profile. |
| **Executive Overview** | View retail revenue, profit, profit margin, order count and business performance charts when the expected dataset fields are available. |
| **AI Data Analyst** | Translate natural-language questions into restricted analytical instructions and calculate the result using Pandas. |
| **Automated EDA** | Inspect data quality, descriptive statistics, categories and Pearson correlations. Generate independent profiling reports. |
| **Visualization Studio** | Select a data source, chart type, grouping field, aggregation, measure and chart engine. Inspect or export the calculated chart data. |
| **SQL Analyst** | Generate Vanna AI SQL against an approved database table, review the SQL before execution and download results. |
| **Query History** | Review and export CSV and SQL analyses from the current session, or clear the session history. |
| **System Status** | Review recorded validation results and check live model and database availability. |

## 4. System architecture

```mermaid
flowchart TD
    U[Business user] --> UI[Streamlit workspace]
    UI --> CSV[CSV sample or upload]
    CSV --> D[Dataset validation and profiling]
    D --> P[Pandas data processing]
    UI --> AI[AI Data Analyst]
    AI --> L[Local Ollama model]
    L --> R[Restricted analytical plan]
    R --> P
    D --> E[Isolated EDA worker]
    E --> H[ydata-profiling and SweetViz HTML]
    UI --> V[Vanna AI SQL worker]
    V --> C[ChromaDB schema and example retrieval]
    C --> Q[Local Ollama SQL generation]
    Q --> S[SQLGlot validation and SQLite preparation]
    S --> DB[(Read-only SQLite)]
    DB --> O[Results]
    P --> O
    O --> CH[Shared chart-data preparation]
    CH --> PL[Plotly]
    CH --> EC[Apache ECharts]
    O --> X[Tables and CSV exports]
```

### CSV analytics workflow

1. Validate the uploaded CSV and inspect its schema.
2. Send the user's question and relevant schema context to the local model through the PandasAI integration.
3. Validate the resulting restricted analytical plan.
4. Execute only supported operations using deterministic Pandas calculations.
5. Display the calculated result and make the relevant output available for export.

The application intentionally does not execute arbitrary model-generated Python. This is a controlled alternative to unrestricted generated-code execution.

### SQL analytics workflow

1. Select the approved Superstore or NSE 500 scope.
2. Retrieve relevant schema definitions, example questions and SQL documentation using Vanna AI and ChromaDB.
3. Generate SQL with the local Ollama model.
4. Parse the SQL, enforce the scope policy and prepare it against SQLite.
5. Present the validated query for the user to inspect.
6. On explicit execution, use the read-only connection to calculate results.
7. Display the result, suitable chart and session query history.

The SQL model is not the source of numerical business answers. It generates the query; SQLite executes it.

## 5. Technology stack

| Technology | Role |
|---|---|
| Python 3.11 | Application and analytical services |
| Streamlit | Interactive BI frontend |
| Pandas / NumPy | Dataset handling and deterministic calculations |
| PandasAI | AI-assisted CSV analysis integration |
| Ollama — `qwen2.5-coder:3b` | Local language model |
| ydata-profiling / SweetViz | Automated EDA and HTML profiling |
| Plotly / Apache ECharts | Interactive chart rendering |
| Vanna AI | Retrieval-assisted text-to-SQL |
| ChromaDB | Local retrieval store for SQL training context |
| SQLite | Business database |
| SQLGlot | SQL parsing and policy validation |
| pytest / Streamlit AppTest / Ruff | Tests, UI checks and source linting |

The application, profiling worker and Vanna worker use separate Python environments to avoid dependency conflicts. Validated package pins are recorded in `requirements-locks/`.

## 6. Datasets and business metrics

The project reuses the existing internship repository datasets; it does not create or modify the source database.

| Dataset | Location | Scope |
|---|---|---|
| Superstore CSV | `../data/processed/superstore_cleaned.csv` | 9,994 transaction rows; 21 columns |
| Superstore SQLite | `../database/internship.db`, table `order_items` | 9,994 transaction rows |
| NSE 500 SQLite | Same database, table `nse500_companies` | 500 company records; 20 distinct industries |

Paths are relative to the `week-07` directory. NSE 500 data represents the supplied snapshot, not current market information.

### Superstore executive metrics

| KPI | Verified sample value | Calculation |
|---|---:|---|
| Total revenue | $2,297,200.86 | Sum of sales |
| Net profit | $286,397.02 | Sum of profit across all rows |
| Profit margin | 12.47% | Net profit / revenue × 100 |
| Gross loss | $156,131.29 | Absolute sum of negative-profit transaction rows |
| Distinct orders | 5,009 | Count of unique order IDs |
| Distinct customers | 793 | Count of unique customer IDs |
| Missing cells | 0 | Missing values in cleaned CSV |
| Exact duplicate rows | 0 | Identical records in cleaned CSV |

Gross loss and net profit are different measures. Gross loss excludes positive-profit rows; net profit includes both positive and negative rows. Monetary values are rounded for presentation.

### NSE 500 example insights

| Metric | Sample result |
|---|---:|
| Listed company records | 500 |
| Distinct industries | 20 |
| Largest industry: Financial Services | 98 companies |
| Automobile and Auto Components | 40 companies |

Use the actual industry labels from the dataset when applying exact-match filters.

## 7. Project structure

```text
week-07/
├── app/
│   └── app.py                       # Streamlit entry point
├── src/
│   ├── analyst.py                   # Restricted AI analysis
│   ├── data_workspace.py            # CSV validation and profiling
│   ├── business_overview.py         # Executive metrics
│   ├── eda_service.py               # Profiling worker integration
│   ├── eda_ui.py
│   ├── chart_data.py                # Shared chart calculations
│   ├── chart_renderers.py           # Plotly and ECharts
│   ├── chart_ui.py
│   ├── sql_catalog.py               # Approved database scopes
│   ├── sql_security.py              # SQL safety policy
│   ├── sql_service.py               # SQL worker integration
│   ├── sql_ui.py
│   ├── vanna_backend.py             # Vanna retrieval and SQL generation
│   ├── workspace_state.py           # Session data and query history
│   └── system_ui.py
├── scripts/                         # Worker entry points and live checks
├── tests/                           # Automated milestone tests
├── docs/                            # Reports, tracker and runbook
├── requirements-locks/
│   ├── app.txt
│   ├── eda.txt
│   └── vanna.txt
├── requirements-m1.txt              # Milestone dependency declarations
├── requirements-m2.txt
├── requirements-m3.txt
├── reports/                         # Selected validation status JSON
├── .streamlit/
│   └── config.toml
├── .gitignore
└── README.md
```

Local runtime environments, generated reports, training stores, screenshots, caches and the archive of one-time milestone installers are excluded from the Week 7 Git candidates. The archived installers are historical development artifacts, not application entry points.

## 8. Installation and running locally

### Prerequisites

- Windows and Python 3.11 (the existing app environment was validated on Python 3.11).
- The internship repository with both existing dataset files described in Section 6.
- Local Ollama running with the `qwen2.5-coder:3b` model available.
- Three compatible Python environments:

| Environment | Expected location | Dependency record |
|---|---|---|
| Application | `week-07/.venv` | `requirements-locks/app.txt` |
| EDA | `week-07/.venv-eda` | `requirements-locks/eda.txt` |
| SQL / Vanna | Sibling `Vanna AI/.venv` outside the internship repository | `requirements-locks/vanna.txt` |

The last location is a dependency of the current implementation, not an additional project to commit. In the validated setup, the internship repository and the Vanna AI project are sibling directories under the Windows user profile.

### Launch on the validated machine (Windows CMD)

```cmd
cd /d "%USERPROFILE%\cynaris-solutions-internship\week-07"
.venv\Scripts\activate.bat
ollama list
.venv\Scripts\python.exe -m streamlit run app/app.py --server.address 127.0.0.1 --server.port 8507
```

Open **http://127.0.0.1:8507** in a browser. Use **Ctrl+C** in CMD to stop the server.

If the local model is not available, first start the local Ollama service and provision the specified model using the existing Ollama installation. Do not replace the model or upgrade the validated environments merely to launch the app.

### Reproducing on a different machine

Review the three package snapshots, create the separate environments at the expected paths and install the corresponding dependency sets. For example, from a fresh Week 7 copy, with no existing app environment:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-locks\app.txt
.venv\Scripts\python.exe -m pip check
py -3.11 -m venv .venv-eda
.venv-eda\Scripts\python.exe -m pip install -r requirements-locks\eda.txt
.venv-eda\Scripts\python.exe -m pip check
```

Provision the sibling Vanna environment separately using the Vanna dependency snapshot, check its dependencies, and ensure the database and model are available before running the live checks. Do not reinstall over an existing working Vanna project. The snapshots contain the portable package pins captured from the validated machine; a complete clean-machine reproduction has not yet been demonstrated and may need platform-specific adjustments.

## 9. Usage and example business questions

### CSV analysis

1. Choose **Superstore sample** or **Upload CSV** in the sidebar.
2. Select **Data Workspace** to examine the dataset.
3. Open **AI Data Analyst**, enter a business question and run the analysis.
4. Inspect the result and export it if needed.

Examples:

| Question | Analytical operation |
|---|---|
| What is the total revenue? | Sum of sales |
| Which region generates the highest profit? | Group by region, sum profit, rank |
| Show the top 10 products by sales. | Group by product, sum sales, rank |
| Compare monthly revenue. | Aggregate sales by calendar month |
| Identify products with negative profit. | Aggregate profit, filter negative totals |
| Which category has the highest profit margin? | Compare aggregate profit / sales |

### Automated EDA

Select **Automated EDA** to inspect dataset quality, numerical and categorical summaries, and correlations. In the HTML reports tab, generate and download independent ydata-profiling and SweetViz reports.

- **ydata-profiling:** column statistics, distributions, missing values and relationships.
- **SweetViz:** visual summaries of distributions and associations; configured high-cardinality exclusions apply.
- Report generation uses an isolated EDA environment. Large inputs may be sampled, rather than profiled in full.

### Visualization

Select **Visualization Studio**, choose a chart source, and configure the chart type, grouping, aggregation and measurement. Use the recommended type or choose manually. Render with Plotly, ECharts or both, and inspect the calculated chart data.

| Chart | Analytical purpose |
|---|---|
| Bar | Compare categories or ranked results |
| Line | Observe monthly trends |
| Scatter | Explore relationships between numeric variables |
| Histogram | Examine a numeric distribution |
| Box | Compare spread and quartiles |
| Heatmap | Inspect numeric correlations |
| Donut | Show parts of a non-negative total |
| Treemap | Show relative category sizes |

Both chart engines consume the same prepared data, reducing the risk of inconsistent calculations.

### SQL analysis

Select **SQL Analyst**, choose a database scope, type a question, click **Generate SQL**, inspect the query, then click **Execute SQL**. Review the result and download the CSV as needed.

| Scope | Example question |
|---|---|
| Superstore | What is the total revenue? |
| Superstore | What is the total loss? |
| Superstore | Show the top 10 products by sales. |
| Superstore | Which region has the highest total profit? |
| Superstore | How many distinct orders are there? |
| Superstore | Which products have negative total profit? |
| NSE 500 | How many companies are listed? |
| NSE 500 | How many unique industries are there? |
| NSE 500 | Show the top five industries by company count. |
| NSE 500 | List all companies in the Automobile and Auto Components industry. |

Representative SQL for the documented metrics:

```sql
-- Total revenue
SELECT SUM(sales) AS total_revenue
FROM order_items;
```

```sql
-- Gross loss, expressed as a positive monetary amount
SELECT COALESCE(-SUM(profit), 0) AS total_loss
FROM order_items
WHERE profit < 0;
```

```sql
-- Top five industries by number of company records
SELECT industry, COUNT(*) AS companies
FROM nse500_companies
GROUP BY industry
ORDER BY companies DESC
LIMIT 5;
```

These are illustrative correct queries, not a promise that every model-generated query will have identical text or semantics. Generation and execution are deliberately separate.

## 10. Data protection and reliability

| Control | Purpose |
|---|---|
| CSV input limits | Reject oversized inputs (10 MiB, 100,000 rows and 100 columns). |
| Restricted analytical plans | Prevent unrestricted execution of generated Python in the app. |
| Approved SQL scopes | Constrain each query to its permitted database table. |
| SQL parsing and preparation | Reject invalid or disallowed statements before execution. |
| SQLite read-only connection and authorizer | Provide an independent database-level policy against writes and unauthorized operations. |
| Query limits | Apply a maximum of 1,000 returned rows and a five-second SQL execution timeout. |
| Separate worker processes | Isolate dependency environments for EDA and SQL. |
| Local model and storage | Avoid an external LLM API in the configured workflow. |
| Export and history controls | Apply CSV export handling and keep query history in session state. |

These controls are appropriate for the tested local prototype; they are not a substitute for an independent production security assessment, authentication or tenant isolation. Profiling reports and exports may contain original dataset values. Share them only with authorized recipients.

## 11. Validation and testing

### Recorded validation

| Verification | Result |
|---|---|
| Ruff source linting | Passed |
| Automated pytest suite | 73 passed |
| Deprecation warnings | 3 (pandas/NumPy; no failed tests) |
| Live CSV benchmark | 6/6 |
| Live EDA engines | 2/2 |
| Chart-type checks | 8/8 |
| Live SQL benchmark | 9/9 |
| Protected source data and database | Reported unchanged |
| Post-cleanup regression test | 73 passed in 4.08 seconds |

The live CSV and SQL benchmarks comprise 15 evaluated questions. These are finite test sets, not a general accuracy guarantee. The post-cleanup run confirms regression-test success; the live benchmark results come from the recorded milestone validations.

### Re-run the checks (Windows CMD)

Run from `week-07`:

```cmd
.venv\Scripts\python.exe -m ruff check src app tests scripts
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe -u scripts\validate_live.py
.venv\Scripts\python.exe -u scripts\validate_m2_live.py
.venv\Scripts\python.exe -u scripts\validate_m3_live.py
"%USERPROFILE%\Vanna AI\.venv\Scripts\python.exe" -u scripts\validate_m4_live.py
```

Live checks require the local datasets, model and worker environments to be available. EDA checks may create local reports. The SQL checks use the approved read-only database.

See the [validation summary](docs/validation_summary.md), [requirements tracker](docs/requirements_tracker.md), [weekly report](docs/weekly_report.md) and [runbook](docs/m6_runbook.md) for milestone evidence and detailed operational notes.

## 12. Screenshots and demonstration evidence

The manual demonstration covers:

- Data Workspace preview and column-quality report.
- Executive Overview KPIs and sales/profit charts.
- AI analysis results and profiling reports.
- Plotly and ECharts comparison of monthly sales.
- SQL generation, results, charts and query history.
- NSE 500 company and industry queries.
- System Status live service checks.
- The updated MetricLoom BI heading.

Screenshots from before the brand change are historical functional evidence and may show the previous name. The new title has been observed on the rebranded Data Workspace. A full post-rebrand screenshot set should be captured before final presentation. Screenshots containing customer names or report data remain private and are not linked to this Git README.

## 13. Business value and limitations

MetricLoom BI demonstrates how a single analytical workspace can help business teams:

- Reduce repetitive manual query-writing.
- Detect data-quality issues before reporting.
- Explore sales trends, product performance and profitability.
- Make analytical calculations more transparent through visible instructions and SQL.
- Export results for review and further analysis.

These are intended workflow benefits, not measured organizational cost savings.

### Current limitations

- Local, single-user prototype; no authentication, role-based access or multi-tenant isolation.
- Language-model output can be ambiguous or semantically incorrect even if a query is syntactically valid.
- Exact-match filters need correct dataset labels; an empty result may indicate a label mismatch rather than no relevant companies.
- The CSV analyst supports a bounded set of operations, not arbitrary Python execution.
- Large or high-cardinality inputs may require sampling or profiling exclusions.
- Query history is session-local, and uploaded data are not a durable shared catalog.
- The tested setup depends on local datasets, a compatible sibling Vanna environment and Ollama.
- No production deployment, formal security audit or clean-machine installation acceptance has been completed.

### Future enhancements

- Semantic matching and clarification for ambiguous business questions.
- Wider benchmark coverage, including complex and adversarial queries.
- Authentication, role-based access and durable audit records.
- Configurable database connections and portable environment setup.
- Scheduled reports, reusable dashboards and organization-level governance.

## 14. Documentation

- [W7D1 — CSV AI analytics](docs/m1.md)
- [W7D2 — Automated EDA](docs/m2.md)
- [W7D3 — Visualization](docs/m3.md)
- [W7D4 — Vanna SQL analytics](docs/m4.md)
- [W7D5 — Integrated application](docs/m5.md)
- [Operational runbook](docs/m6_runbook.md)
- [Visual acceptance checklist](docs/m6_visual_checklist.md)
- [Requirements tracker](docs/requirements_tracker.md)
- [Validation summary](docs/validation_summary.md)
- [Weekly internship report](docs/weekly_report.md)

---

**MetricLoom BI** was developed by Sankarshan C N during the Cynaris Solutions data analytics internship. P74 is the internship project identifier. The prototype is technically validated on the recorded development setup; final Git commit, push and internship portal submission are separate steps.
