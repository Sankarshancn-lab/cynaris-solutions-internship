# M5 integrated demonstration checklist

1. Start Ollama separately (existing local model) and launch Streamlit on port 8508.
2. Start the authenticated API on port 8510 using scripts/start_api.py.
   Keep its ephemeral access token private.
3. Data Workspace: verify 9,994 rows, 21 columns, no missing cells or duplicates.
4. Executive Overview: compare revenue, profit and margin.
5. AI Data Analyst: ask "What is the total revenue?" and inspect the validated plan.
6. SQL Analyst: ask "How many listed company records are in the NSE 500?" and inspect
   the validated SQL. Existing Week 7 live benchmarks are historical evidence;
   repeat sample questions during the final demonstration.
7. Automated EDA and Visualization Studio: inspect a generated report and chart.
8. Executive Reports: choose Superstore, approve aggregates if comfortable,
   generate a Groq summary, then Groq-ranked business recommendations.
9. Select PowerPoint report and export. Check source labels reflect the same
   dataset and report session.
10. Switch reporting scope to NSE 500; generate a local summary/report; no private
    uploaded dataset is ever sent to Groq.
11. System Status: inspect local API availability, PowerPoint worker and Groq
    credential configuration (presence only).
12. Swagger at http://127.0.0.1:8510/docs: authorize privately, run metrics and
    inspect the schema. Never screenshot the authorization dialog or access token.
13. Run scripts/validate_m5_demo.py for actual Groq-backed Superstore PPTX, NSE
    local report, privacy block and source integrity checks.
14. Review actual generated slides and archive selected evidence.
15. Final Git review, documentation and commits require user approval.
