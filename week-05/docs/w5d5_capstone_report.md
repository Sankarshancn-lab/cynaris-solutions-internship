# AI-Powered EDA of Indian Listed Companies

## Business objective

Analyze company representation across industries in the supplied
NSE 500 constituent dataset and evaluate natural-language analytics
against independently calculated business metrics.

## Dataset

- Companies: 500
- Industries: 20
- Source: Existing NSE 500 constituent CSV
- Analysis scope: Company counts and industry representation

## Key findings

- Largest industry: Financial Services
- Companies in the largest industry: 98
- Largest industry share: 19.6%
- Top two industries: 33.4%
- Top five industries: 55.8%
- Top ten industries: 78.4%
- Mean industry size: 25.0
- Median industry size: 19.0
- Company-count HHI: 0.090952
- Effective industry count: 10.9948
- Shannon entropy: 3.841652 bits

## Analytical methodology

Pandas provides independent reference calculations.
DuckDB performs grouped SQL aggregation and analytical windows.
Polars implements equivalent eager and lazy operations.
PandasAI uses a local Ollama model with Docker isolation.
AutoViz and SweetViz provide automated exploratory reports.

## AI evaluation

Correct answers: 10/10 (40.0%)

## Business recommendations

1. Use industry-stratified sampling when selecting companies
   for comparative business research.
2. Report both absolute company counts and percentage shares.
3. Give smaller industries explicit coverage when designing
   research samples so large groups do not dominate the analysis.
4. Revalidate constituent membership before using this snapshot
   for current-period corporate research.
5. Independently verify natural-language analytical results.

## Limitations

Company counts do not measure revenue, profit, market capitalization,
index weighting, market power or investment performance.

The HHI measures concentration of company counts across industry
categories. It is not a market-share concentration measure.

Industry size is derived from industry membership. Associations
between those variables are structural and should not be interpreted
as independent discoveries.

The dataset is a supplied snapshot. Its current membership, effective
date and redistribution permissions require separate source review.
