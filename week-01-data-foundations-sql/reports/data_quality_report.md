# Data quality report — Week 1

## Verified checks

| Check | Result |
|---|---|
| Superstore shape | 9,994 × 21 |
| Unique row IDs; normalized missing values | Passed; no missing values |
| Nifty count; unique symbols and ISINs | 500; passed |
| Source SHA-256 fingerprints | Both matched recorded values |
| Raw-to-SQLite and SQLite-to-DuckDB records | Matched in automated tests |
| SQLite integrity | ok |
| Revenue and profit | 2,297,200.86 and 286,397.02 |
| Sales values exceeding four decimal places | 0 |
| Cube cardinality and cell reconciliation | 357,504 rows; passed |
| Ranking and quartile validation | Passed |
| Isolated ingestion and repeat import | Passed |

## Source identity

- Superstore SHA-256: `58fb59c63089e564d835e4aabe19d371757de1137a5bf1888243ae386c4b7a97`
- Nifty SHA-256: `f010a10a22caf7cf7fbf7c61fa75a50976b568e0f5cea1bb485744aa1d818c23`

Hashes establish identity with recorded files, not authenticity or licensing.

## Product dimension findings

32 of 1,862 product IDs (1.72%) have multiple names. No product IDs have conflicting categories or subcategories. Preserve source records and use product IDs as analytical keys; representative labels are not authoritative master data.

## Privacy and limitations

Review customer names, identifiers, postal codes, order IDs and notebook outputs before sharing. Do not publish raw datasets or unreviewed evidence. Dataset substitution approval and redistribution rights remain pending.
