FROM apache/airflow:2.9.1-python3.11

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl git \
    && rm -rf /var/lib/apt/lists/*

USER airflow
COPY --chown=airflow:root pyproject.toml /opt/airflow/pyproject.toml
COPY --chown=airflow:root src /opt/airflow/src
COPY --chown=airflow:root dbt /opt/dbt

RUN pip install --no-cache-dir --user "dbt-postgres>=1.8,<1.9" \
    && pip install --no-cache-dir -e /opt/airflow

ENV PYTHONPATH=/opt/airflow/src
