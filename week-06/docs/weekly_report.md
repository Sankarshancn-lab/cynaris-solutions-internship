# Week 6 internship report

## What I learned

I used Vanna, Ollama and ChromaDB to answer sales questions and compared the results with independent SQL calculations. I built a Streamlit app and two Superset dashboards, then checked the figures across SQLite and PostgreSQL.

## Challenges faced

My first average order value query averaged line items. I corrected the business definition to divide sales by distinct orders. I also had to preserve missing close values for open CRM deals and verify the comparison CSV through a browser.

## Demo and work link

[Week 6 project and screenshots](https://github.com/Sankarshancn-lab/cynaris-solutions-internship/tree/main/week-06)

## Additional comments

The CRM assistant matched ten fixed test questions. I kept the generated SQL visible so a reviewer can check which metric the model selected. The dashboards run locally.

