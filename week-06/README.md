<!-- week6-crm-index -->
# Week 6 | Natural language SQL and business reporting

This project connects local question answering to two reporting workflows. Superstore demonstrates how a metric definition changes a generated query. The CRM application lets sales managers compare teams, review open opportunities and ask for a company-wide KPI.

![CRM overview](screenshots/day_05/W6D5_01_crm_dashboard.png)

| Milestone | Evidence |
|---|---|
| 1. Schema-only baseline | [Saved evaluation](reports/evaluation/baseline_20261223T185825622877Z.jsonl) · 9/10 |
| 2. Domain retrieval | [Evaluation](docs/day02.md) · 10/10 on the same questions |
| 3. Superstore dashboard | [Superset checks](docs/day03.md) |
| 4. Executive reporting | [Five KPI comparisons](docs/day04.md) |
| 5. CRM sales application | [Setup and results](docs/day05.md) · [Final QA](reports/evaluation/week06_final.json) |

[Weekly report](docs/weekly_report.md)

The original Day 1 README is preserved at commit 505281b. The Day 1 evidence hash refers to that revision.

---

# Week 6 | SQL intelligence with Vanna and Superset

## Day 1 | Superstore natural language SQL baseline

**Cynaris Solutions · Data Analyst Internship · P74**

Can a local model answer ten business questions using only a restricted sales schema?
The first run produced nine correct answers. All ten queries executed.

**10 executed  ·  9 correct  ·  90% accuracy  ·  Median 267.54 ms  ·  Mean 686.70 ms**

### Method

The Superstore dataset contains 9,994 line items across 5,009 orders.
Vanna builds the prompt using the question and the five columns in the
[approved schema](src/day01/database.py). The [local adapter](src/day01/generator.py)
calls Ollama over loopback. No custom training, retrieved examples or retries
were used. SQLGlot checks the query structure before SQLite runs the query.

SQLite opens in read-only mode. An authorizer restricts tables, columns and
functions. The executor limits query time and accepts one numeric scalar.
This demonstration covers fixed aggregate questions. It has not been
validated for arbitrary user SQL, joins or production deployment.

The [reference calculations](src/day01/reference.py) use the cleaned CSV.
Counts must match exactly and monetary answers are compared to cents.
The [evaluator](src/day01/run.py) records each first attempt and latency.

### Results

| # | Question | Actual | Expected | Result | Total ms |
|---|---|---:|---:|---|---:|
| 1 | How many order item rows are there? | 9,994.0000 | 9,994.0000 | Correct | 4569.58 |
| 2 | What is total sales revenue? | 2,297,200.8603 | 2,297,200.8603 | Correct | 291.20 |
| 3 | What is total profit? | 286,397.0217 | 286,397.0217 | Correct | 231.61 |
| 4 | How many distinct orders were placed? | 5,009.0000 | 5,009.0000 | Correct | 271.65 |
| 5 | How many distinct customers placed orders? | 793.0000 | 793.0000 | Correct | 284.51 |
| 6 | How many units were sold in total? | 37,873.0000 | 37,873.0000 | Correct | 215.20 |
| 7 | What is average order value, defined as total sales per distinct order? | 229.8580 | 458.6147 | Incorrect | 299.67 |
| 8 | How many order item rows had negative profit? | 1,871.0000 | 1,871.0000 | Correct | 263.43 |
| 9 | What was the highest sales amount on one order item row? | 22,638.4800 | 22,638.4800 | Correct | 233.22 |
| 10 | What was the largest quantity on a single order item row? | 14.0000 | 14.0000 | Correct | 206.92 |

### Why question 7 failed

An order can contain several items. AVG(sales) averages line items and
returned 229.86. The correct order-level value was 458.61. Using the
line-item average would understate average order value by about 50%.

```sql
SELECT SUM(sales) / NULLIF(COUNT(DISTINCT order_id), 0) AS average_order_value
FROM order_items;
```

Keep the original failure. For Day 2, document the table grain and KPI
definitions using separate examples. Repeat the same held-out questions
and compare first attempts. Ten scalar questions give limited evidence
about performance on other business tasks.

### Runtime and reproduction

- **Python** — 3.11.9
- **Ruff 0.17.7** — Lint passed / 7 files already formatted
- **Pytest 8.3.5** — 5 tests passed
- **SQLite and CSV** — Integrity passed / 7 KPIs reconciled
- **Source verification** — Both SHA-256 hashes match the saved run
- **Saved runtime** — Vanna 0.7.9 / SQLGlot 30.38.0
- **Saved model** — qwen2.5-coder:3b
- Baseline Ollama server — 0.40.21
- Model digest — `f72c60cabf6237b07f6e632b2c48d533cef25eda2efbd34bed21c5e9c01e6225`
- Report verification — 2026-12-23 19:13 UTC

The launcher uses the internship environment for checks and looks for
Vanna in the active environment, week-06/.venv or a virtual environment
under the user's Vanna AI folder. The local model must be available
through Ollama on port 11434 for a new evaluation. These versions
describe the observed setup and do not constitute a full dependency lock.

Required inputs relative to the repository root

- `database/internship.db`
- `week-02-python-data-analysis/outputs/exports/clean_data.csv`

Run checks from Windows CMD in the repository root.

```bat
call .venv\Scripts\activate.bat
python week-06\scripts\run_day01.py --check-only
```

To create a separate new evaluation, omit the check-only flag.
The [tests](tests/test_day01.py) cover read-only enforcement, row and
order counts, restricted queries, parser checks and numeric precision.

### Evidence

[Original SQL, attempts and source hashes](reports/evaluation/baseline_20261223T185825622877Z.jsonl)

Baseline SHA-256 — `f17ed4b93ac4b4fa777f0ad125bae11b75ebed7e372c6ed42669732aeea48423`

The first screenshot combines fresh checks with saved runtime metadata.
The remaining screenshots display saved attempts in a local browser report.
They preserve the failed answer and do not represent a fresh inference run.

![Environment verification](screenshots/day_01/W6D1_01_environment_validation.png)
![Natural language to SQL](screenshots/day_01/W6D1_02_natural_language_sql.png)
![Baseline evaluation](screenshots/day_01/W6D1_03_baseline_evaluation.png)
