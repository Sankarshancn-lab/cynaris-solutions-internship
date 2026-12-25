# MetricLoom BI | Week 9 • MLflow for Data Analysts

**P74 · Cynaris Solutions · Sankarshan C N · M.Tech Data Science, JSSATE Bengaluru**

Can an analyst flag a likely loss while pricing an order? This local research pipeline
compares four classifiers on Superstore order lines, registers two candidates and
checks the selected model against a later period. A separate simulated checkout
experiment demonstrates how to track uncertainty in an A/B test.

## Results from the 25 December 2026 run

| Model | Validation AP | Precision | Recall | F1 | ROC AUC | Registry |
|---|---:|---:|---:|---:|---:|---|
| Logistic regression | **0.9463** | 0.7073 | 0.9472 | 0.8099 | 0.9855 | v1, selected_candidate |
| Random forest | 0.9379 | **0.7788** | 0.8844 | **0.8282** | 0.9848 | v2 |
| Decision tree | 0.9289 | 0.6707 | **0.9774** | 0.7955 | 0.9842 | — |
| Prior baseline | 0.1784 | 0 | 0 | 0 | 0.5000 | — |

Average precision (AP) summarizes ranking quality across recall levels. It was the
selection criterion because loss rows account for only 18.72% of the data. F1 and
algorithm name break ties. Random forest had higher precision at the default decision
threshold. Logistic regression ranked losses best by AP.

**Held-out assessment.** Logistic regression flagged 503 of 527 losses and missed
24. Of 703 flags, 200 were false alarms. Accuracy was 91.98%, precision 71.55%,
recall 95.45%, F1 81.79%, AP 0.9437 and ROC AUC 0.9842. Only the selected model
received this evaluation. A reviewer would need capacity for about 28 false alarms
per 100 flags. No realized savings have been established.

## Architecture and data boundaries

```mermaid
flowchart LR
    A[Protected Superstore CSV] --> B[Validate and split by order date]
    B --> C[Fit preprocessing and four models on training rows]
    C --> D[Compare validation AP]
    D --> E[Register two candidates]
    E --> F[Reload selected version and check predictions]
    F --> G[Evaluate on held-out dates]
    C --> H[Local MLflow]
    G --> H
    I[Simulated checkout A/B] --> H
    H --> J[SQLite metadata and local artifacts]
    H --> K[MLflow UI and API comparison]
```

The Week 7 application and Week 8 reporting/API environments remain separate.
The Week 9 SQLite tracking store is under .runtime/tracking, separate from
the protected internship database. The existing CSV and database are checked
by SHA-256 before and after the pipeline.

| Partition | Order dates | Rows | Losses |
|---|---|---:|---:|
| Train | 2014-01-03 through 2016-06-22 | 4,970 | 946 |
| Validation | 2016-06-23 through 2017-04-03 | 2,231 | 398 |
| Test | 2017-04-04 through 2017-12-30 | 2,793 | 527 |

There are 9,994 rows, 21 fields and 5,009 orders. A loss means profit below zero.
Orders never span partitions. Feature inputs are segment, region, category,
sub-category, sales, quantity, discount, month and weekday. Recorded sales is a
proxy for the amount quoted after discount. Confirm that value is actually
available at decision time before operational use. Identifiers, names, shipping
information and profit are excluded. One-hot encoding and scaling are fitted on
training rows only. Learned classifiers use balanced class weights and seed 42.

## Reproduce on Windows CMD

Use the internship repository with its original data and Python 3.11.
The original environment used Python 3.11.9, MLflow 3.18.0, scikit-learn 1.7.2,
pandas 2.3.3, NumPy 2.2.6 and SciPy 1.15.3. For a fresh checkout only, from
the repository root, create the isolated environment using the existing 3.11 interpreter.

```bat
week-07\.venv\Scripts\python.exe -m venv week-09\.venv
cd week-09
.venv\Scripts\python.exe -m pip install -r requirements-locks\windows-py311.txt
.venv\Scripts\python.exe -m pip check
```

For an existing setup start in week-09. On a fresh checkout run the local
preflight once to create the prerequisite audit record. Skip server startup if
the private Week 9 server is already running.

```bat
.venv\Scripts\python.exe scripts\preflight.py
.venv\Scripts\python.exe scripts\start_mlflow.py
```

Keep that console open. From a second CMD in week-09 run the following.

```bat
.venv\Scripts\python.exe -m ruff check src scripts tests
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\run_week9.py --full
```

Open http://127.0.0.1:5009 and choose Model training. Under the Superstore
experiment compare the four runs using validation metrics. Inspect the model
registry for MetricLoom-Superstore-Loss-Risk and its selected_candidate alias.
Run scripts\run_week9.py without --full to check existing results and the simulation.
Keep the same source, package lock, CSV and tracking store to reuse completed runs.
Use one pipeline process at a time. Fresh stores generate new IDs. Changes to
training inputs or code can create new versions. Never tune on the holdout.

## Simulated checkout study

Standard checkout yielded 464/4,000 completions, simplified checkout 507/4,000.
The simulated difference was +1.075 percentage points with a 95% confidence
interval from −0.356 to +2.506 points. The two-sided pooled proportions test
gave p = 0.141. At the 5% level the evidence was inconclusive. No actual customers
were assigned. See [method and screenshots](docs/ab_and_comparison.md).

## Project map

| Path | Responsibility |
|---|---|
| src/metricloom_experiments/data.py | Feature allow-list and chronological partitions |
| training.py, tracking.py | Preprocessing, evaluation, artifacts and MLflow runs |
| registry.py, pipeline.py | Selection, model versions, inference and holdout evaluation |
| ab_testing.py, evidence.py | Simulation, statistical checks and live API verification |
| scripts/ | Local preflight, server and pipeline entry points |
| tests/ | Synthetic modeling and statistical tests |
| requirements-locks/ | Direct dependencies and Windows lock |
| docs/ | Methodology, weekly report, validation and demonstration |
| .runtime/ | Ignored local databases, models, backups and JSON evidence |

## Privacy, limitations and next steps

Keep the server on loopback. Load only trusted locally produced model files.
The input examples are synthetic. Never publish the runtime store, customer-level
records, environment files or credentials. Review screenshots for personal data.
The evaluation reflects historical orders. Future work should assess drift,
calibration, review capacity and error costs using a new time window.
See [validation](docs/validation_summary.md) and [demo](docs/demo_checklist.md).
