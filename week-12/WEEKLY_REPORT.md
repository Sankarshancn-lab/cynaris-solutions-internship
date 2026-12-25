# Week 12 | Full AI Data Analyst Platform

## What I learned
I learned to compare analytical query engines, measure the cost of a cache miss, and check that cached results match the source. I also learned how read-only snapshots, SQL validation and redacted audit events work together. Reviewing the user interface helped me connect those controls to actual business questions.

## Work completed
I reviewed the architecture, reconciled eight reports against SQLite, implemented a bounded LRU cache with expiration and source checks, and tested a restricted SQL gateway. I integrated these components into a four-page Streamlit application. The local Qwen model selects from eight approved reports. The application also supports offline examples. I prepared the demo, documented the results and ran 12 service checks and 13 automated interface checks.

## Results and business relevance
The dataset contains 9,994 order lines and 5,009 orders. Revenue totaled $2,297,200.86 and profit totaled $286,397.02. West led sales at $725,457.82. Technology led category profit at $145,454.95. Furniture generated about $742,000 in sales but only $18,451 in profit. I would investigate discounts and product mix before recommending a pricing change.

Across 360 measured executions, the four-thread DuckDB configuration averaged 2.70x the SQLite speed using per-query median ratios. Across 600 timed cache requests, primed cache hits averaged 12.03x the uncached speed. These controlled measurements exclude snapshot setup and do not estimate business savings.

## Challenges and limitations
I isolated the Streamlit environment to resolve dependency issues. The forecast repeats the same months from the previous year and covers January through March 2018. Historical mean absolute error was $15,467.89 over the last 12 observed months. This is a local single-analyst prototype. The security suite passed 50 checks. The original scan flagged 1 configuration item(s) for separate review. CSV download controls were tested. File contents need a separate comparison.

## Tools
Python, SQLite, DuckDB, SQLGlot, Streamlit, Plotly, pandas, Ollama, Qwen2.5-Coder, Git and GitHub.
