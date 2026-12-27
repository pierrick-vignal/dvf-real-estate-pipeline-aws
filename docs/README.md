# Documentation index

| Document | What it covers |
|---|---|
| [data-dictionary.md](data-dictionary.md) | Columns of `fact_sale` and the three dimensions: type, meaning, rule |
| [data-findings.md](data-findings.md) | Volumes, excluded sales, defects found in the source and rules applied |
| [aws-deployment.md](aws-deployment.md) | What was deployed on AWS and how it compares with the local run |
| [dbt-on-athena.md](dbt-on-athena.md) | How the dbt models run on Athena and what was verified |
| [terraform-state-backend.md](terraform-state-backend.md) | Bootstrap of the S3 state bucket and how to use the backend |
| [../sql/athena/03_analysis.sql](../sql/athena/03_analysis.sql), [data/](data/), [img/](img/) | Example analysis queries, their result tables and charts |
| [dashboard.md](dashboard.md) | Sales dashboard: design, figures, checks and limits |
| [../powerbi/README.md](../powerbi/README.md) | Power BI report on the gold tables: question, answer, model and limits |
| [cost-report.md](cost-report.md) | Measured Athena and S3 usage, projections (estimates), cost levers |
| [../airflow/README.md](../airflow/README.md) | Local Airflow DAG, targets, what was tested |
| [../terraform/README.md](../terraform/README.md) | Terraform resources and deployment steps |

## Architecture decision records

| ADR | Decision |
|---|---|
| [0001](decisions/0001-dataset-and-stack.md) | Dataset (DVF) and stack |
| [0002](decisions/0002-portable-sql-duckdb-athena.md) | One SQL codebase for DuckDB and Athena, via dbt macros |
| [0003](decisions/0003-terraform-state-in-s3.md) | Terraform state in S3 with native locking |
| [0004](decisions/0004-athena-workgroup-no-enforced-location.md) | Athena workgroup without enforced result location |
| [0005](decisions/0005-aws-region-eu-north-1.md) | Deployment in `eu-north-1` |
