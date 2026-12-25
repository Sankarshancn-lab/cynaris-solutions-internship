ARG BASE
FROM ${BASE}
USER root
RUN python -c "import psycopg2" || uv pip install --python /app/.venv/bin/python --no-cache psycopg2-binary==2.9.10
COPY studio_config.py /app/studio_config.py
USER superset
RUN python -c "import psycopg2"
