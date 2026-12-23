# Day 2 | Domain SQL retrieval

## 90% to 100% (+10 percentage points)

Baseline | 10/10 executed | Mean 686.70 ms | Median 267.54 ms

Retrieval | 10/10 executed | Mean 1006.45 ms | Median 323.00 ms

## Objective

Evaluate whether domain-specific knowledge and retrieved SQL examples improve natural language SQL generation.

## Methodology

Vanna used six separate SQL examples, local word-overlap vectors in ChromaDB and three domain knowledge notes. The language model weights remained unchanged.

The generator received the approved database schema and up to two retrieved examples per question.

## Evaluation methodology

The same ten questions were scored against independent CSV reference answers. Counts must match exactly and monetary metrics are compared to two decimal places.

Blocked or incorrect SQL queries count as unsuccessful attempts. No automatic model retries are used.

## Retrieval validation

6 SQL examples executed and 6 self-lookups passed

Persistent collection reopened: w6-domain-24d6ecea44e19447

Probe: Show profit per order

Top match: What is profit per distinct order?

One row is an order line. Multiple lines can share order_id.

Revenue means sales. Order-level averages divide the sum of the metric by distinct orders. AVG(sales) is the mean line value.

Count distinct customer_id for buyers. Quantity represents units.

## Question-level results

01  Correct  |  How many order item rows are there?  |  6995.36 ms

02  Correct  |  What is total sales revenue?  |  285.84 ms

03  Correct  |  What is total profit?  |  260.04 ms

04  Correct  |  How many distinct orders were placed?  |  338.67 ms

05  Correct  |  How many distinct customers placed orders?  |  307.34 ms

06  Correct  |  How many units were sold in total?  |  249.3 ms

07  Improved  |  What is average order value, defined as total sales per distinct order?  |  580.18 ms

08  Correct  |  How many order item rows had negative profit?  |  390.54 ms

09  Correct  |  What was the highest sales amount on one order item row?  |  352.73 ms

10  Correct  |  What was the largest quantity on a single order item row?  |  304.55 ms

## Average order value analysis

The Day 1 baseline used AVG(sales). The reference calculation divides total sales by distinct orders.

Day 2 generated SQL: SELECT SUM(sales) / NULLIF(COUNT(DISTINCT order_id), 0) FROM order_items

Q7 actual 458.6146656618087 / expected 458.6147

## Limitations

Day 1 exposed the order-grain error. The new domain notes explicitly address it. This is a targeted regression comparison. Independent generalization requires additional unseen business questions.

The retrieval implementation uses lexical similarity. Response latency includes generation and SQL execution. Model warm-up may affect timing.

## Reproduction

Run python week-06/scripts/evaluate_day02.py from the internship repository root with the development environment active. Completed evaluation results are preserved and reused.

## Technology stack

Model: qwen2.5-coder:3b

Vanna: 0.7.9

ChromaDB: 0.6.3

SQLGlot: 30.38.0

## Evaluation evidence

[baseline_20261223T185825622877Z.jsonl](../reports/evaluation/baseline_20261223T185825622877Z.jsonl)

[retrieval_24d6ecea44e19447.json](../reports/evaluation/retrieval_24d6ecea44e19447.json)

[trained_24d6ecea44e19447.jsonl](../reports/evaluation/trained_24d6ecea44e19447.jsonl)

## Screenshots

![W6D2_01_training_validation](../screenshots/day_02/W6D2_01_training_validation.png)

![W6D2_02_accuracy_comparison](../screenshots/day_02/W6D2_02_accuracy_comparison.png)
