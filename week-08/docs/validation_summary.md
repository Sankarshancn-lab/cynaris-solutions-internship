<!-- MetricLoom M6 generated documentation -->
# Final validation summary

All listed commands completed successfully during M6.

| Check | Result | Actual output summary |
|---|---|---|
| App dependencies | PASS | Exit code 0 |
| PowerPoint dependencies | PASS | Exit code 0 |
| API dependencies | PASS | Exit code 0 |
| Week 8 Ruff | PASS | Exit code 0 |
| Week 8 app tests | PASS | 27 passed |
| API tests | PASS | 7 passed |
| Week 7 regression | PASS | 73 passed |
| Local API HTTP validation | PASS | Exit code 0 |

Regression totals: 27 app + 7 API + 73 prior-week tests.

M5 reviewed evidence: model openai/gpt-oss-120b; 9 evidence-linked recommendations,
13-slide Superstore deck with 3 native charts and 7-slide NSE deck with 1 native chart.
NSE scope: 500 records across 20 industries. Live M5 elapsed 6.72 seconds.
All five exact artifacts matched reviewed SHA-256 fingerprints. Upload cloud block
and source integrity were reported PASS in the live run. Both presentations were rendered
and visually inspected separately. M6 made no new Groq requests.
The original sample source hashes and protected Week 7 inputs were rechecked.
Known pandas/NumPy deprecation warnings may remain; no core dependency upgrades were made.

Public hosting: not attempted; local loopback validated. Git staging, commit and push:
not performed. A secret-pattern check is only a heuristic, not a security guarantee.
