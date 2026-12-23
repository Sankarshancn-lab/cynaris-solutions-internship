# DuckDB, Pandas and Polars Performance Analysis

## Objective

Compare equivalent analytical workloads across three dataset sizes and four execution modes.

## Methodology

- Synthetic data generated using seed 42.
- 100,000, 500,000 and 1,000,000 records.
- One warm-up and five measured trials.
- Computation and file-based workloads measured separately.
- Query output converted to Pandas for reconciliation.
- Validation excluded from the recorded execution time.
- Operating system caches were not cleared.
- File workloads include reading and computation.
- Integer cents were used for synthetic financial values.

## Measured Results

| Rows | Workload | Fastest engine | Median ms | Speedup |
|---:|---|---|---:|---:|
| 100,000 | compute | Polars lazy | 6.3207 | 5.818x |
| 100,000 | csv | Polars eager | 8.4612 | 4.667x |
| 100,000 | parquet | Polars lazy | 6.9137 | 3.004x |
| 500,000 | compute | DuckDB | 11.5229 | 6.224x |
| 500,000 | csv | Polars eager | 22.1959 | 6.942x |
| 500,000 | parquet | Polars lazy | 17.1892 | 4.467x |
| 1,000,000 | compute | DuckDB | 13.7487 | 9.866x |
| 1,000,000 | csv | Polars lazy | 41.7067 | 6.971x |
| 1,000,000 | parquet | Polars eager | 44.4424 | 3.949x |

## Interpretation

DuckDB recorded the lowest median time for the larger in-memory aggregation workloads. Polars performed particularly well for CSV analytics.

## Limitations

The benchmark uses synthetic data without missing values. Results apply to the measured hardware, software versions and analytical workload.

Five measurements per configuration are insufficient to establish universal performance superiority. The larger Parquet workloads showed considerable variation. Native thread settings and operating system caching may influence execution times.

## Data types and null handling

Synthetic numerical fields use integer values. The real Superstore dataset contains no missing values. Nullable-data performance was not tested. Cross-engine comparisons require equivalent null and aggregation semantics.