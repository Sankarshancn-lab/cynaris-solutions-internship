# Week 9 | MLflow for Data Analysts
Sankarshan C N · Data Analyst Intern · Cynaris Solutions Pvt Ltd · P74

## What I Learned This Week

I learned to track four classification models in MLflow, compare them on later
orders and register the two strongest candidates. Logistic regression ranked
losses best by average precision, while random forest had a higher F1-score.
I loaded the selected registry version and checked its predictions. I also
tracked a simulated checkout A/B test and learned why a higher observed
conversion rate alone does not establish an improvement.

## Challenges Faced

I resolved import-order errors and an MLflow 403 error by correcting the local
host allow-list to include port 5009. I kept orders together across chronological
partitions and evaluated only the selected model on the holdout. I verified that
a repeat run reused the four training runs, both model versions and the simulation.
The simulated result was inconclusive, so I reported its confidence interval and
p-value without claiming a business gain.
