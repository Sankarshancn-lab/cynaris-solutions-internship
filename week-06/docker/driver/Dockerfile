FROM apache/superset:6.1.0
USER root
RUN if command -v uv >/dev/null 2>&1; then \
      uv pip install --no-cache --python /app/.venv/bin/python --only-binary :all: psycopg2-binary==2.9.11; \
    else \
      python -m pip --python /app/.venv/bin/python install --no-cache-dir --only-binary=:all: psycopg2-binary==2.9.11; \
    fi
USER superset
RUN /app/.venv/bin/python -c "import psycopg2; print(psycopg2.__version__)"
