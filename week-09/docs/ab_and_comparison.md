# Simulated checkout experiment and model comparison

The audited Superstore schema has no randomized treatment assignment. Historical discounts
cannot establish causal uplift. This separate simulation uses seed 74, independent visitors,
fixed allocation of 4,000 per arm, and assumed completion probabilities of 12% and 13.5%.
The primary outcome is one binary checkout completion per visitor. Control uses standard
checkout and treatment uses simplified checkout. No interim stopping or multiple outcomes.

Test equal rates against unequal rates at 5% using a pooled two-sided z test. Report B minus A
in percentage points with a large-sample unpooled 95% Wald interval. The test and interval
use different standard errors. The results illustrate methodology only. Real rollout would
require real randomized data, a sample size plan and business guardrails.

From week-09 with the private server running, use
`.venv\Scripts\python.exe scripts\run_week9.py` for evidence checks or add
`--full` to include the existing model pipeline with reuse. The server starts separately
with `.venv\Scripts\python.exe scripts\start_mlflow.py`. Keep its console open.

## Screenshot checklist

1. In the Superstore experiment open Training runs. Show all four algorithms, run IDs,
   timestamps, validation average precision, F1, precision and recall.
2. Select the four runs and compare. Include model parameters and validation metrics.
   Only the selected model has held-out results. Keep the selection based on validation.
3. Under Model training open the registered loss-risk model and show both versions,
   the selected_candidate alias and the source run. Capture its signature and artifacts.
4. Open the SIMULATED checkout experiment. Capture the run's parameters and metrics,
   then the SIMULATED_checkout.png artifact. Keep the simulation label visible.
5. Close the assistant pane and crop private account information before sharing.
