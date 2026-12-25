# Demonstration and handoff

## Local startup

Keep Docker Desktop running. For a configured installation run these commands from week-11 in CMD.
The helper starts only the existing project containers. It preserves volumes.

```cmd
.venv\Scripts\python.exe "%USERPROFILE%\week11-installers\week11_finish.py" --start
.venv\Scripts\python.exe "%USERPROFILE%\week11-installers\week11_finish.py" --login
```

Close local applications with the following command when finished.

```cmd
.venv\Scripts\python.exe "%USERPROFILE%\week11-installers\week11_finish.py" --stop
```

Metabase uses its own application database on the existing PostgreSQL service.
The saved questions use the reporting view through the read-only analyst role.
Open the MetricLoom retail collection to inspect the eight graphical questions and two
SQL breakdowns. In the query builder, group revenue by region, add a category filter and
compare the result with the dashboard. Save experiments under new names.

## Evidence checklist

1. Retain the executive overview and five insight screenshots. Replace the discount screenshot after checking the negative label.
2. Capture the PowerPoint summary and discount slide in presentation mode.
3. Capture the published Superset dashboard with its two bottom tables visible.
4. Capture the Metabase overview and its collection of saved questions.
5. In both tools select West, apply filters and capture the same state. Net profit should round to $108,418.45. Clear filters and verify that the original totals return.
6. Test Category and Segment separately. Compare matching evidence.csv rows and clear filters between cases.
7. Retain the final test summary with no passwords, session links or private environment details visible.

## Review before publication

Check only week-11 paths. Review screenshots for secrets, personal data and unrelated windows.
Keep local service volumes, raw sales rows, installers, private logs and credentials out of Git.
Review historical suite counts individually. A failed or missing suite requires investigation.
No automatic commit, push, merge or submission is performed.
