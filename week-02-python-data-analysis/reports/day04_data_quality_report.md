# Day 4 - Data Cleaning and Data Quality

## 1. Objectives

- Develop a reusable data cleaning pipeline.
- Normalize column names and data types.
- Remove exact duplicate records.
- Impute missing numerical business values.
- Generate automated data quality reports.
- Identify statistical outliers using z-scores.

## 2. W2D4T1 - Cleaning Pipeline

The existing Week 1 processed dataset is used as input.

Neither the original raw dataset nor the Week 1 processed
dataset is overwritten.

### Cleaning methodology

1. Normalize column names.
2. Validate the required schema.
3. Strip whitespace from text fields.
4. Remove exact duplicates.
5. Impute missing numerical values using medians.
6. Convert date columns.
7. Correct numerical and identifier data types.
8. Preserve five-digit postal-code formatting.
9. Validate business rules.
10. Export the cleaned dataset and cleaning audit.

Missing identifiers and dates are rejected rather than invented.

Missing quantity values use the median rounded to the nearest
integer, with half values rounded upward.

### Cleaning results

| Metric | Result |
|---|---:|
| Input rows | 9,994 |
| Output rows | 9,994 |
| Output columns | 21 |
| Missing values before | 0 |
| Missing values after | 0 |
| Duplicates removed | 0 |
| Duplicates after | 0 |
| Numerical imputations | 0 |

The production dataset was already cleaned during Week 1.
No artificial missing values or duplicate records are introduced.

Cleaning behavior is demonstrated using separate synthetic
test fixtures.

## 3. W2D4T2 - Automated Data Quality

| Metric | Result |
|---|---:|
| Quality checks | 74 |
| Passed checks | 74 |
| Failed checks | 0 |
| Overall status | PASS |

The checks cover missing values, duplicate records, schema,
data types, financial validity, shipping dates and identifiers.

## 4. Three-Standard-Deviation Outlier Analysis

Population z-score:

z = (value - mean) / population standard deviation

Observations with absolute z-score greater than 3 are flagged.

Constant columns produce no statistical outlier flags.

| Variable | Flagged observations | Percentage |
|---|---:|---:|
| sales | 127 | 1.27% |
| quantity | 113 | 1.13% |
| discount | 300 | 3.00% |
| profit | 107 | 1.07% |

Statistical outliers are advisory findings.

They are not automatically classified as data errors
and are not removed.

The distribution of sales and profit is highly skewed,
so z-score flags should be interpreted alongside the
IQR analysis performed on Day 3.

## 5. Financial Reconciliation

| Metric | Result |
|---|---:|
| Revenue | 2,297,200.8603 |
| Profit | 286,397.0217 |
| Unique orders | 5,009 |
| Unique customers | 793 |
| Negative-profit records | 1,871 |

Legitimate negative-profit transactions are preserved.

## 6. Deliverables

- clean_data.csv
- cleaning_audit.json
- dq_report.csv
- zscore_outliers.csv
- Reusable cleaning script
- Automated quality validation script
- Automated tests

## 7. Conclusion

The cleaning pipeline produces an auditable dataset and
the automated data quality process distinguishes invalid
business records from legitimate statistical anomalies.

Final submission readiness is established after automated
tests and deliverable verification.
