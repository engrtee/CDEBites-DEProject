# One image containing Airflow + all pipeline code, DAGs and the dbt project.
# Docs: https://airflow.apache.org/docs/docker-stack/build.html
FROM apache/airflow:3.4.1-python3.12

# Separate virtualenv for the pipeline, so its libraries can't clash with Airflow's.
USER root
RUN python -m venv /opt/pipeline && chown -R airflow:root /opt/pipeline
USER airflow

WORKDIR /opt/project
COPY --chown=airflow:root requirements.txt pyproject.toml ./
RUN /opt/pipeline/bin/pip install --no-cache-dir -r requirements.txt
COPY --chown=airflow:root src ./src
RUN /opt/pipeline/bin/pip install --no-cache-dir .
COPY --chown=airflow:root dbt ./dbt
COPY --chown=airflow:root dags /opt/airflow/dags

ENV PIPELINE_PYTHON=/opt/pipeline/bin/python \
    DBT_PROJECT_DIR=/opt/project/dbt \
    ENVIRONMENT=docker

WORKDIR /opt/airflow
