# Superstore loss-risk experiment

The target is a line item with recorded profit below zero. The intended decision occurs
at order quote time, after quantity, selling price and discount are known. Recorded sales
is used as a proxy for quoted sales, not proof that it is available before settlement.
Shipping mode is excluded until planned-vs-actual availability is established. No IDs,
names, profit, shipping dates, or profit-derived inputs enter the predictors.

The audited partitions are 4,970/2,231/2,793 rows, chronological, with zero shared orders.
Fit transformers and classifiers only on training. Compare validation average precision
(the non-interpolated PR summary), break ties by F1 then algorithm name. Use fixed default
classification thresholds; balanced weights for non-baseline estimators. The best two
non-baseline candidates are registered. Only the validation-selected model is scored on
the held-out test set; the baseline comparison is validation-only. Alias
`selected_candidate` does not imply production readiness. If selection does not beat
baseline, report that explicitly. No causal or realized business-impact claims.

Artifacts contain aggregate metrics and synthetic example inputs. Models serialize with
cloudpickle for the installed stack; only load artifacts created locally by this
pipeline, never external or untrusted versions. MLflow binds to localhost.
No model tuning based on the holdout; reruns with identical source fingerprints reuse
finished runs, existing registry versions and the recorded holdout score.
