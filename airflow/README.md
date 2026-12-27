# Local Airflow

A single-container Airflow (SQLite metadata DB, development only) that orchestrates the pipeline:
`download` -> `bronze` (Parquet), then one of two branches chosen by the `target` parameter:

- `local` (default): `dbt_build_local` (DuckDB star schema).
- `athena`: `upload_bronze` (S3) -> `repair_table` (`MSCK REPAIR TABLE dvf_bronze`) -> `dbt_build_athena`. The repository is mounted
at `/opt/dvf`; data lands in `data/` (ignored by Git).

```bash
docker compose -f airflow/docker-compose.yml up --build
# UI: http://localhost:8080 (user admin, password printed in the container logs)
```

Trigger `dvf_pipeline` with a config such as `{"year": 2024, "department": "34", "target": "local"}`.

Tested without Airflow's scheduler, on the synthetic fixture (no real download):

```bash
docker compose -f airflow/docker-compose.yml run --rm --no-deps --entrypoint bash airflow -c \
  'airflow db migrate && airflow tasks test dvf_pipeline bronze 2026-01-01'
```

## AWS credentials

For `target=athena`, `~/.aws` is mounted read-only into the container and `AWS_PROFILE` is set to
`dvf-agent` in `docker-compose.yml`. No key is stored in the image or the repository. Names of the
bucket, workgroup and database are constants at the top of the DAG (single-account project).

## What was tested

- DAG import and `repair_table` and `dbt_build_athena` run as single tasks
  (`airflow tasks test`) against the existing bronze data on S3 for department 34, 2024:
  `dbt build` 28/28 PASS (5 models and 23 data tests), 26,652 rows in `dvf_gold.fact_sale`.
- `bronze` and `dbt_build_local` on the synthetic fixture.
- `download` run on its own for department 34, 2024: 69,651 rows, 29,565 sales.

Not tested: `upload_bronze`, the full DAG run by the scheduler, and a trigger from the UI.
