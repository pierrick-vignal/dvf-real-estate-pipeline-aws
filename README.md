# Real-estate data pipeline on AWS

[![CI](https://github.com/pierrick-vignal/dvf-real-estate-pipeline-aws/actions/workflows/ci.yml/badge.svg)](https://github.com/pierrick-vignal/dvf-real-estate-pipeline-aws/actions/workflows/ci.yml)

From a raw public file of French property sales to a tested star schema and a Power BI report that
answers a business question.

**Stack:** Python, SQL, dbt, DuckDB, AWS (S3, Glue Data Catalog, Athena), Terraform, Airflow (local),
GitHub Actions, Power BI (DAX).

**Data:** [DVF open data](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/)
(*Demandes de Valeurs Foncières*), one department and one year: Hérault, 2024.

[Power BI report](#power-bi-report) · [Results](#results) · [Architecture](#architecture) ·
[Data model](#data-model) · [Quick start](#quick-start) · [Tests](#tests-and-ci) ·
[Limits](#limits) · [Documentation](#documentation)

## Power BI report

**Can EUR 200,000 buy a family house in the Hérault?** In 2024, 19% of the family houses sold
(972 of 5,100) went for that price or less. The best odds are inland, around Béziers and Bédarieux.

![Budget question: the first page of the Power BI report](docs/img/powerbi-budget.png)

A family house is a sale of exactly one house of 80 m² or more. The report has four pages: budget
question, market, communes and data quality. Details:

- [powerbi/](powerbi/README.md): pages, model, DAX measures and how to open the report
- [sql/dashboard/](sql/dashboard/): one SQL query per question
- [docs/dashboard.md](docs/dashboard.md): a web version of the market figures

## Results

| Measure | Value |
|---|---|
| Raw lines, distinct transactions | 69,651 lines, 29,565 transactions |
| Sales kept in `fact_sale` | 26,652 |
| Sales flagged as atypical and left out of price figures | 636 |
| dbt models and tests, on DuckDB and on Athena | 28 of 28 pass |
| Athena usage (120 queries, measured on 2026-12-08) | about 13 MB scanned, about 0.006 USD |

The main trap in this file: the total price is repeated on every line of a sale. Lines are therefore
aggregated to one row per sale before any calculation, and a dbt test guards that rule. Other defects
and their handling are in [docs/data-findings.md](docs/data-findings.md).

Median price per m² by commune, computed on Athena
([query](sql/athena/03_analysis.sql), [result tables](docs/data/)):

![Median price per m2 by commune](docs/img/median_price_per_m2.png)

La Grande-Motte is the most expensive commune for apartments (about 5,364 EUR/m²) and houses (about
6,051 EUR/m²). Coastal and Montpellier-area communes are at the top, inland communes at the bottom.
These prices per m² are estimates: sale price divided by built area.

## Architecture

```mermaid
flowchart LR
    A[data.gouv.fr<br/>DVF CSV] -->|dvf download| B[Raw CSV.gz<br/>local]
    B -->|dvf bronze| C[Bronze Parquet<br/>year / department]
    C -->|upload_bronze| D[(S3 lake<br/>bronze/)]
    D -->|Glue table + MSCK REPAIR| E[Athena]
    E -->|dbt build| F[(Gold star schema<br/>S3 gold/)]
    C -->|dbt build, DuckDB| G[(Local DuckDB)]
    H[Airflow DAG<br/>local Docker] -.->|orchestrates| B
    I[Terraform<br/>S3, Glue, Athena, budget] -.->|provisions| D
    J[GitHub Actions<br/>lint, tests, dbt, terraform validate] -.-> C
```

| Step | What it does | Local | On AWS |
|---|---|---|---|
| Ingestion | Downloads one CSV per department and year | `dvf download` | Not uploaded |
| Bronze | Converts to Parquet, partitioned by year and department | `dvf bronze` | S3, Glue Data Catalog |
| Transformation | Types, deduplicates, flags atypical sales | dbt on DuckDB | dbt on Athena |
| Gold | Star schema queried in SQL | DuckDB | Athena over S3 |
| Orchestration | Runs the chain on demand, on either target | Airflow in Docker | Same local DAG, Athena target |

The AWS resources (S3, Glue database, Athena workgroup, budget) are managed by Terraform, with its state
in S3. The deployment steps and the checks against the local run are in
[docs/aws-deployment.md](docs/aws-deployment.md). The reasons behind the main choices are in
[docs/decisions/](docs/decisions/).

## Data model

One row of `fact_sale` is one sale. The three flags mark sales to exclude from price analyses.

```mermaid
erDiagram
    dim_date ||--o{ fact_sale : "date_key"
    dim_commune ||--o{ fact_sale : "commune_code"
    dim_property_type ||--o{ fact_sale : "property_type_key"
    fact_sale {
        string sale_id PK
        int date_key FK
        string commune_code FK
        string property_type_key FK
        number sale_value_eur
        number built_area_m2
        int dwelling_units
        number land_area_m2
        number price_per_m2
        boolean is_mixed_use
        boolean is_multi_commune
        boolean is_price_outlier
    }
    dim_date {
        int date_key PK
        date date_day
        int year
        int quarter
        int month
    }
    dim_commune {
        string commune_code PK
        string commune_name
        string department_code
    }
    dim_property_type {
        string property_type_key PK
        string property_type_label
    }
```

The business rules are in [fact_sale.sql](dbt/models/marts/fact_sale.sql). Every column is defined in the
[data dictionary](docs/data-dictionary.md).

## Quick start

No AWS account is needed. This builds the models on a small synthetic file:

```bash
python -m venv .venv && source .venv/bin/activate
make install
make test        # unit tests
make dbt-build   # bronze Parquet, dbt models and data tests
```

On real data (one department, one year):

```bash
dvf download --year 2024 --department 34
dvf bronze --input data/raw/dvf_2024_34.csv.gz --year 2024 --department 34
cd dbt && dbt build --profiles-dir .
```

To go further:

- **Power BI:** export the tables with `dvf export-gold`, then follow [powerbi/README.md](powerbi/README.md).
- **Airflow:** see [airflow/README.md](airflow/README.md).
- **AWS:** see [terraform/README.md](terraform/README.md). This project runs in `eu-north-1`
  (`-var region=eu-north-1`). Terraform sets a 1 GiB scan cap per Athena query and a monthly budget
  alert, which does not block spending.

## Tests and CI

GitHub Actions runs on every pull request and every push to `main`. Nothing is deployed automatically.

| Check | Where it runs |
|---|---|
| `ruff` and `pytest` (17 tests: ingestion, dashboard SQL, documentation) | CI |
| `dbt build` on the synthetic file (5 models, 23 data tests) | CI |
| Terraform format and validation | CI |
| dbt on the real 2024 data (DuckDB and Athena), download, `terraform apply`, Airflow DAG | By hand |

The CI needs no AWS account, credentials or external website. In return, its results cover synthetic
data only.

## Limits

- One department and one year: no trend can be read from it.
- Deduplication and outlier rules are heuristics, without external validation.
- dbt models are rebuilt in full; there are no incremental models.
- The Airflow DAG runs locally and on demand. It was tested with `airflow dags test`, not by the scheduler.
- Terraform is applied by hand. Costs come from measured usage, not from the AWS invoice.
- The Power BI report reads local files and is not published to the Power BI service.

## Documentation

| Document | Content |
|---|---|
| [powerbi/README.md](powerbi/README.md) | Power BI report: question, pages, model, limits |
| [docs/data-findings.md](docs/data-findings.md) | Volumes, exclusions, defects found and rules applied |
| [docs/data-dictionary.md](docs/data-dictionary.md) | Columns of the gold tables |
| [docs/aws-deployment.md](docs/aws-deployment.md) | AWS deployment and comparison with the local run |
| [docs/cost-report.md](docs/cost-report.md) | Measured costs and projections |
| [docs/README.md](docs/README.md) | Full index, with the decision records |

```
src/dvf_pipeline/   download, CSV -> Parquet, dashboard export
dbt/                staging + marts (DuckDB and Athena profiles)
terraform/          S3, Glue database, Athena workgroup, budget
powerbi/            Power BI project (model and report)
airflow/            local Airflow (Docker) DAG
scripts/            cost report script
docs/               decisions, data dictionary, findings, reports
tests/              pytest + synthetic fixture
sql/athena/         Athena table definition and checks
sql/dashboard/      one query per dashboard question
.github/workflows/  CI
```

## License

MIT for the code. DVF data: open licence (Etalab), see the dataset page.
