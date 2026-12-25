# Validation evidence | 25 December 2026

The Week 9 environment passed dependency checks with 97 pinned packages.
Ruff passed. The recorded Week 9 test run passed 13 tests in 4.17 seconds.
Seven cover modeling and six cover the simulated experiment. The live full run
was a separate integration check using the private MLflow server.

| Run | Local MLflow run ID |
|---|---|
| Logistic regression v1 | 91c8da6b10f945d49246c492f4910686 |
| Random forest v2 | 6482f6a72ea34e62b13761b397c4c12e |
| Decision tree | a582057e7b5548499f3397529913329f |
| Prior baseline | 39a63b6703a846f48f13fdaa7315cb81 |
| SIMULATED checkout | 4d1baa9049e14690818916219b29f109 |

The first and full-run reports had the same four model run IDs and registry
versions. The simulation reported reuse on the second run. The full run passed
the API and protected-file checks. The dashboard screenshot field is a fixed
manual reminder in the runner. The comparison and registry were reviewed visually.

The private source reports are .runtime/evidence/1798201830979929400.json and
.runtime/m1_m2/1798201829120492800_status.json. Runtime files stay outside Git.
For current regression results use the latest local M6 report. Historical
Week 7 and Week 8 counts are not evidence of a fresh regression pass.
