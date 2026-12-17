# Cynaris Solutions internship

A structured internship portfolio for business analytics, SQL and Python. Weekly assignments are maintained separately from the final Vanna AI project.

## Progress

| Week | Scope | Status |
|---|---|---|
| 01 | Data foundations and SQL | Implemented; reported automated checks passed; submission review pending |
| 02–12 | Subsequent weekly assignments | Not assessed in this documentation update |

See [Week 1 documentation](week-01-data-foundations-sql/README.md), [dataset setup](data/README.md) and [progress tracker](docs/internship_progress.md).

## Environment

Windows CMD, Python 3.11.9, SQLite, DuckDB, Pandas, SQLAlchemy, Matplotlib, Jupyter, pytest and Ruff. Install the pinned dependencies in a dedicated virtual environment:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip check
```

Raw data, databases, virtual environments, runtime refresh folders and the full generated cube are excluded from Git. Review all other artifacts for privacy and redistribution rights before sharing. Prefer a private repository until clearance is established.
