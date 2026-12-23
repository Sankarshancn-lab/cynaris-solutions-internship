# Week 5 Day 1 - PandasAI

## Objective

Evaluate local natural-language business analytics against independently calculated reference answers.

- Model: `qwen2.5-coder:3b`
- Source records: 9,994
- Queries attempted: 10/10
- Correct answers: 9/10
- Pass rate: 90.0%
- Source unchanged: True
- Notebook execution: PASS
- Analytical validation: FAIL

## Methodology

PandasAI generated the analytical responses. Independent Pandas calculations provided reference values. Customer and order identifiers were pseudonymized, and unnecessary personal fields were excluded from AI input.

## Limitations

Accuracy applies only to the evaluated question set. Unsupported questions are rejected by an application-level scope validator, not by a demonstrated LLM capability. Docker isolation is an additional security control, not a production security certification.
