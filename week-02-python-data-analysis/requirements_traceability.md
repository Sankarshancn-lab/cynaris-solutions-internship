\# Week 2 - Requirements Traceability Matrix



\## Verification Status



\- Confirmed tasks: 9

\- Verified tasks: 9

\- Pending official confirmation: W2D5T2



\## Task-Level Traceability



| Task | Requirement | Implementation | Evidence | Verification | Status |

|---|---|---|---|---|---|

| W2D1T1 | Monthly revenue trend | initial\_visualizations.py | 01\_monthly\_revenue\_trend.png | Visual inspection and reconciliation | PASS |

| W2D1T1 | Regional revenue chart | initial\_visualizations.py | 02\_regional\_revenue.png | Visual inspection | PASS |

| W2D1T1 | Category distribution | initial\_visualizations.py | 03\_category\_distribution.png | Revenue share reconciliation | PASS |

| W2D1T1 | Fourth visualization | initial\_visualizations.py | 04\_subcategory\_revenue.png | Visual inspection | PASS |

| W2D1T1 | Executed notebook | execute\_w2d1t1.py | 01\_initial\_kpi\_visualizations.ipynb | Notebook validation | PASS |

| W2D1T2 | Regional monthly heatmap | advanced\_visualizations.py | 05\_region\_month\_heatmap.png | Revenue reconciliation | PASS |

| W2D1T2 | Hierarchical treemap | advanced\_visualizations.py | 06\_category\_treemap.png | Visual inspection | PASS |

| W2D1T2 | KPI bullet chart | advanced\_visualizations.py | 07\_revenue\_bullet.png | Historical benchmark validation | PASS |

| W2D1T2 | Executed notebook | execute\_w2d1t2.py | 02\_advanced\_visualizations.ipynb | Notebook validation | PASS |

| W2D2T1 | Pandas pivot table | advanced\_pandas.py | revenue\_pivot.csv | Revenue reconciliation | PASS |

| W2D2T1 | Seven-day rolling average | advanced\_pandas.py | daily\_rolling\_revenue.csv | Unit testing | PASS |

| W2D2T1 | Chronological date handling | advanced\_pandas.py | 03\_pandas\_advanced\_analysis.ipynb | Frequency validation | PASS |

| W2D2T2 | Monthly resampling | advanced\_pandas.py | seasonal\_components.csv | Revenue reconciliation | PASS |

| W2D2T2 | Seasonal decomposition | advanced\_pandas.py | 09\_seasonal\_decomposition.png | Component reconstruction | PASS |

| W2D2T2 | Peak-season identification | advanced\_pandas.py | 10\_monthly\_seasonal\_pattern.png | Report and visual review | PASS |

| W2D3T1 | Numerical histograms | customer\_analytics.py | 11\_numerical\_distributions.png | Visual inspection | PASS |

| W2D3T1 | Regional boxplots | customer\_analytics.py | 12\_regional\_boxplots.png | Visual inspection | PASS |

| W2D3T1 | Correlation heatmap | customer\_analytics.py | 13\_correlation\_heatmap.png | Matrix validation | PASS |

| W2D3T1 | IQR outlier detection | customer\_analytics.py | outlier\_analysis.csv | Unit testing | PASS |

| W2D3T1 | Three business insights | customer\_analytics.py | day03\_customer\_analytics\_report.md | Report inspection | PASS |

| W2D3T2 | First-purchase cohorts | customer\_analytics.py | cohort\_customer\_counts.csv | Customer count reconciliation | PASS |

| W2D3T2 | Retention matrix | customer\_analytics.py | cohort\_retention.csv | Retention validation | PASS |

| W2D3T2 | Retention heatmap | customer\_analytics.py | 14\_cohort\_retention\_heatmap.png | Visual inspection | PASS |

| W2D3T2 | Three customer tiers | customer\_analytics.py | customer\_segments.csv | Segmentation tests | PASS |

| W2D3T2 | Customer profiles and AOV | customer\_analytics.py | segment\_profiles.csv | Financial reconciliation | PASS |

| W2D3T2 | Regional distribution | customer\_analytics.py | segment\_regional\_distribution.csv | Distinct customer validation | PASS |

| W2D3T2 | Category preferences | customer\_analytics.py | segment\_category\_preferences.csv | Revenue reconciliation | PASS |

| W2D4T1 | Duplicate removal | data\_cleaning.py | cleaning\_audit.json | Synthetic unit tests | PASS |

| W2D4T1 | Median imputation | data\_cleaning.py | cleaning\_audit.json | Synthetic unit tests | PASS |

| W2D4T1 | Date conversion | data\_cleaning.py | clean\_data.csv | Data type validation | PASS |

| W2D4T1 | Column normalization | data\_cleaning.py | clean\_data.csv | Schema tests | PASS |

| W2D4T1 | Cleaned dataset export | data\_cleaning.py | clean\_data.csv | Dataset integrity validation | PASS |

| W2D4T2 | Missing-value analysis | data\_quality\_report.py | dq\_report.csv | Automated quality checks | PASS |

| W2D4T2 | Duplicate detection | data\_quality\_report.py | dq\_report.csv | Automated quality checks | PASS |

| W2D4T2 | Data type validation | data\_quality\_report.py | dq\_report.csv | Automated quality checks | PASS |

| W2D4T2 | Z-score outliers | data\_quality\_report.py | zscore\_outliers.csv | Statistical unit tests | PASS |

| W2D4T2 | PASS/FAIL report | data\_quality\_report.py | dq\_report.csv | 74 of 74 checks passed | PASS |

| W2D5T1 | NumPy monthly growth | numpy\_analytics.py | monthly\_revenue\_growth.csv | Growth calculation tests | PASS |

| W2D5T1 | Four-week moving average | numpy\_analytics.py | weekly\_moving\_average.csv | Window calculation tests | PASS |

| W2D5T1 | Maximum and minimum month | numpy\_analytics.py | day05\_numpy\_analysis\_report.md | Extreme value tests | PASS |

| W2D5T1 | Feature enrichment | numpy\_analytics.py | numpy\_enriched\_data.csv | Original field preservation | PASS |

| W2D5T1 | Executed notebook | execute\_day05.py | 09\_numpy\_time\_series.ipynb | Notebook validation | PASS |

| W2D5T2 | Official requirements | Not implemented | Not available | Awaiting confirmation | PENDING |



\## Quality Gates



| Gate | Evidence | Status |

|---|---|---|

| QG01 - Code quality | Ruff and 84 automated tests | PASS |

| QG02 - Repository structure | Organized task files | Final Git inspection pending |

| QG03 - Accuracy | Financial and customer reconciliation | PASS |

| QG04 - Presentation | 19 inspected visualizations | PASS |

| QG05 - Traceability | Requirements matrix and task reports | PASS |

| QG06 - Reproducibility | Seven executed notebooks | PASS |

| QG07 - Submission readiness | Final submission checklist | PENDING |



\## Outstanding Items



\- Official confirmation of W2D5T2.

\- Screenshot evidence collection.

\- Final repository and staged-file inspection.

\- Git commit and remote verification.



The historical revenue benchmark used in W2D1T2 is not an

official company KPI target.

