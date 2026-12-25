# M4 local deployment runbook

This configuration is for a laptop/private internship demo, not public hosting.
Week 7 app, EDA and Vanna environments remain unchanged; additional isolated
environments serve PowerPoint and API. Python packages are pinned/snapshotted.

Start Ollama only for local AI questions and Vanna SQL. From week-08:

1. Launch Streamlit using ../week-07/.venv/Scripts/python.exe -m streamlit run app/app.py --server.address 127.0.0.1 --server.port 8508
2. Launch API using .venv-api/Scripts/python.exe scripts/start_api.py.
3. Open http://127.0.0.1:8510/docs and authorize with the session token locally.
4. Run .venv-api/Scripts/python.exe scripts/validate_m4_live.py for a temporary
   local HTTP benchmark. It starts and stops its own loopback server.
5. Ctrl+C stops each service. No tokens or Groq keys are stored in files.

Costs: local deployment uses existing laptop hardware and no hosting fee;
any Groq usage depends on account limits. Ollama already uses the local GPU.
SQLite remains on disk and read only. No Docker requirement or public access.
External hosting may need persistent storage, an SSL reverse proxy, identity
management, separate worker lifecycles, audit logging, distributed rate limits,
resource/timeout limits, key rotation, backups, monitoring and appropriate
Ollama hardware. Review lesson requirements before selecting a host; separate
user authorization is required before publishing or using paid services.
