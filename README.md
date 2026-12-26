# Real-estate data pipeline on AWS

Data pipeline on French property sales from DVF (*Demandes de Valeurs Foncières*, the public register
of real-estate sales, published as [open data](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/)),
modelled as a star schema and built on an AWS lakehouse (S3, Glue Data Catalog, Athena),
with dbt, Terraform and GitHub Actions.

> **Scope.** One department and one year (Herault, 2024), on real data, not the full dataset.
> The star-schema models and the CI run on DuckDB, and the dbt models also run on Athena
> (`dbt build`, 28 of 28 tests pass; see [docs/dbt-on-athena.md](docs/dbt-on-athena.md)). The AWS base
> (S3, Glue database, Athena workgroup, budget) is deployed with its Terraform state in S3.
> An Airflow DAG (local Docker) runs the whole chain on DuckDB or on Athena; see
> [airflow/README.md](airflow/README.md). Measured costs are in [docs/cost-report.md](docs/cost-report.md).
> Out of scope: a multi-year or national load, incremental models, a scheduler-triggered run,
> and a Spark/Glue comparison.

## Results (Herault, 2024)

| Measure | Value |
|---|---|
| Raw lines / distinct mutations | 69,651 / 29,565 |
| Eligible sales in `fact_sale` | 26,652 |
| dbt tests on DuckDB and on Athena | 28 of 28 pass |
| Athena usage to date (120 queries) | about 13 MB scanned, about 0.006 USD billed |
| S3 lake size | about 2 MB |

Costs come from measured usage, not from the AWS invoice, and projections to the whole country are estimates (see the cost report).

## Goal

Turn the raw, messy French property transaction file (DVF) into a clean, tested, queryable
dataset, using the same building blocks as a production data platform on AWS. The questions
the final model is meant to answer with plain SQL:

- What is the median price per m² by commune, property type (house or apartment) and year?
- How many sales happen per commune and per month?
- Which sales are atypical (mixed use, several communes, implausible price) and should be
  excluded from price analyses?

Example queries and their results for 2024 are in [Example analysis](#example-analysis-herault-2024);
only 2024 has been processed, so comparing years is still to come.

The project is also a learning exercise: its purpose is to practise lakehouse layering,
data modelling, data-quality testing, infrastructure as code and CI on real, imperfect data.

### Pipeline steps

| # | Step | What it does | Local (today) | On AWS |
|---|---|---|---|---|
| 1 | Ingestion | Download the geolocated DVF CSV (derived from the official DVF data) from data.gouv.fr, one file per department and year | `dvf download` | Not uploaded: only the bronze Parquet goes to S3 |
| 2 | Storage | Convert to Parquet, partitioned by year and department (bronze layer) | `dvf bronze` to local Parquet | S3 `bronze/`, registered in the Glue Data Catalog |
| 3 | Transformation | With dbt: type the columns in staging (prices as `decimal(14,2)`), then, while building `fact_sale`, deduplicate dwellings and land and flag mixed-use, multi-commune and price-outlier sales, with data-quality tests | dbt on DuckDB | dbt on Athena |
| 4 | Modelling and querying | Star schema: `fact_sale` with `dim_date`, `dim_commune`, `dim_property_type`, queried in SQL | DuckDB | Athena over S3 `gold/` |
| 5 | Orchestration | Run the steps in order, on demand | Local Airflow DAG (no schedule, one department-year) | Airflow (local Docker, on demand) |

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

The DAG chooses DuckDB or Athena with its `target` parameter. Raw CSV is not uploaded to S3.

### Status of each component

| Component | Status |
|---|---|
| Download + CSV -> Parquet (bronze), local | Done (milestone 1) |
| dbt star schema on DuckDB | Done; run on real data for one department-year (milestone 2) |
| CI (lint, tests, dbt, terraform validate) | Done (milestone 1) |
| Terraform for S3 / Glue / Athena / budget | Applied in `eu-north-1` (milestone 3) |
| Bronze on S3, Glue catalog table, Athena queries | Done by hand for one department-year, no crawler (milestone 3) |
| S3 raw upload | Not written yet (the DAG uploads the bronze Parquet only) |
| dbt on Athena | Done for one department-year (milestone 4) |
| Airflow orchestration | Local Docker DAG, `local` and `athena` targets, one department-year, no schedule (milestone 5) |
| Cost report | [docs/cost-report.md](docs/cost-report.md) and `scripts/cost_report.py` (milestone 6) |

### Where the gold tables live

The dbt tables of `dvf_gold` are written under `gold/dvf_gold/<table>` in the lake bucket. The
Athena workgroup does not enforce its configuration (`enforce_workgroup_configuration = false`),
so the dbt profile's `s3_data_dir` applies. Query results go to `athena-results/queries/` and
expire after 7 days; the gold tables are not subject to that rule.

Design decisions: [docs/decisions/](docs/decisions/).

## Data model

`fact_sale` (grain: one sale, `id_mutation`) with `dim_date`, `dim_commune`, `dim_property_type`.
DVF repeats the total price on every line of a sale, so lines are aggregated first; a naive sum
over lines would multiply the price by the number of lines, and the dbt test
`assert_sale_total_not_duplicated` guards that.

Star schema (grain: one row per sale; the three flags mark sales to exclude from price analyses).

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

Business rules (only sales, positive price, price not duplicated across lines, built area
from houses and apartments only, surfaces deduplicated) are in
`dbt/models/marts/fact_sale.sql`, with dbt tests on the main ones. Column definitions: [docs/data-dictionary.md](docs/data-dictionary.md).

## Example analysis (Herault, 2024)

Two queries on the gold tables, run on Athena ([sql/athena/03_analysis.sql](sql/athena/03_analysis.sql)),
with the result tables in [docs/data/](docs/data/).

![Median price per m2 by commune](docs/img/median_price_per_m2.png)

![Sales per month](docs/img/sales_per_month.png)

What the data shows:

- Median price per m2 (communes with at least 10 sales, excluding mixed-use, multi-commune and
  outlier sales): 52 communes for apartments, 177 for houses.
- La Grande-Motte is the highest for both (apartments about 5,364 EUR/m2, houses about
  6,051 EUR/m2); Graissessac is the lowest for both (about 500 and 1,031 EUR/m2).
- Coastal and Montpellier-area communes are at the top; inland communes are at the bottom.
- 26,652 sales in total, from 1,845 in January to 2,820 in December.

Limits: deduplication and exclusion thresholds are heuristics that were not validated against an
external source; medians for communes near the 10-sale threshold are fragile; one department and
one year only, so no trend can be read from it.

## Sales dashboard

[![Sales dashboard](docs/img/dashboard.png)](docs/dashboard/index.html)

An interactive page on the gold tables: sales, median prices, distribution and commune ranking,
filtered by property type, quarter and commune. It is one HTML file with no server or external
library: download [docs/dashboard/index.html](docs/dashboard/index.html) and open it in a browser.
Design, checks and limits: [docs/dashboard.md](docs/dashboard.md).

```bash
dvf dashboard            # reads data/dvf.duckdb, writes docs/dashboard/index.html
make dashboard-sample    # same chain on the synthetic fixture, labelled as synthetic
```

## Power BI report

![Power BI report](docs/img/powerbi-overview.png)

The same gold tables feed a three-page Power BI report (overview, communes, data quality), kept in
[powerbi/](powerbi/) as a text project (`.pbip`): star-schema model, DAX measures and report pages.
How to open it, the measures and the checks: [docs/power-bi.md](docs/power-bi.md).

## Quick start (local, no AWS needed)

```bash
python -m venv .venv && source .venv/bin/activate
make install
make test        # unit tests
make dbt-build   # bronze from a tiny synthetic fixture, then dbt models + data tests
```

Run on real data (one department, one year):

```bash
dvf download --year 2024 --department 34
dvf bronze --input data/raw/dvf_2024_34.csv.gz --year 2024 --department 34
cd dbt && dbt build --profiles-dir .
```

Run the whole chain with Airflow in Docker (DuckDB or Athena target): see
[airflow/README.md](airflow/README.md). The Athena target needs an AWS profile and a deployed
stack ([terraform/README.md](terraform/README.md)).

The download is not exercised in CI (CI uses the synthetic fixture in `tests/fixtures/`,
which is not real data). It was run manually for Herault, 2024.

## Findings on real data (Herault, 2024)

Volumes of the downloaded file (they can change when the source is republished):

| Stage | Count |
|---|---|
| Raw lines | 69,651 |
| Distinct mutations | 29,565 |
| Eligible lines (`Vente`, positive price) | 60,775 |
| Sales in `fact_sale` | 26,652 |

**Exclusions.** Only `nature_mutation = 'Vente'` is kept. This leaves out, counted as
mutations before any price filter: off-plan sales (VEFA, 2,421), building land sales
(`Vente terrain à bâtir`, 182), exchanges (180) and auctions (89). Results therefore do not
describe the off-plan market.

**Defects found and how they are handled:**

| Finding | Handling |
|---|---|
| A dwelling can be repeated for each land use (`nature de culture`) of its parcel, which inflates built area | Dwelling units are deduplicated before summing |
| Land area is repeated across lines | Deduplicated separately, per parcel, disposition, land use and area |
| The price-total test compared floating-point sums with strict equality and failed | Prices are `decimal(14,2)` |
| Some sales mix dwellings and commercial premises, so the whole price lands on the dwelling area | Flagged `is_mixed_use` (361 sales) |
| Some sales span several communes | Flagged `is_multi_commune` (105); the commune with the largest dwelling area is kept (ties: lowest code) |
| Implausible prices per m² (such as 1 EUR sales or 1 m² dwellings) | Flagged `is_price_outlier` (194): below 300 or above 30,000 EUR/m², or built area under 9 m² |

636 sales carry at least one flag. They stay in `fact_sale`; price-per-m² analyses should
exclude them.

**Limits.** One department and one year only. Surface deduplication and outlier thresholds
are heuristics (DVF has no unique dwelling identifier): distinct units or sub-parcels with
identical attributes could still be merged, and repeated lines could still be counted twice.
Results have not been validated against an external reference. Sales that mix houses and
apartments are not flagged: their price per m² blends both.

## AWS deployment (bronze layer)

Deployed manually from AWS CloudShell in `eu-north-1`. The Terraform default region is
`eu-west-3`, but the AWS free plan used here restricted the project to `eu-north-1`, so the
region is passed as a variable: `-var region=eu-north-1`.

1. `terraform apply` created 7 resources: the S3 bucket with its public access block,
   encryption and expiry rule for query results, the Glue database, the Athena workgroup and
   the monthly budget.
2. The bronze Parquet file for Herault 2024 was built in CloudShell with the same
   `dvf download` and `dvf bronze` code, then copied to
   `s3://<lake-bucket>/bronze/year=2024/department=34/`.
3. The table was declared with [`sql/athena/01_create_bronze_table.sql`](sql/athena/01_create_bronze_table.sql)
   (no Glue crawler; the table is not managed by Terraform).
4. [`sql/athena/02_check_volumes.sql`](sql/athena/02_check_volumes.sql) reconciles Athena
   with the local DuckDB run:

| Check | Local | Athena | Data scanned by the query |
|---|---|---|---|
| Raw lines / distinct mutations | 69,651 / 29,565 | 69,651 / 29,565 | 49,167 bytes |
| Eligible lines / sales | 60,775 / 26,652 | 60,775 / 26,652 | 178,403 bytes |

## dbt on Athena (Herault 2024)

`dbt build --target athena`, run from CloudShell in `eu-north-1`: 4 tables and 1 view built,
28 of 28 tests pass. Results match the local DuckDB run:

| Check | Local | Athena |
|---|---|---|
| `fact_sale` rows | 26,652 | 26,652 |
| Mixed use / multi-commune / price outlier | 361 / 105 / 194 | 361 / 105 / 194 |

A count over `fact_sale` scans 1,364 bytes (small Parquet table). The first run needed a C
compiler in CloudShell to install `dbt-athena` (`mmh3` dependency). Models are full refresh;
incremental models and a multi-year load are not done.

## Milestones

| # | Milestone | State |
|---|---|---|
| 1 | Local ingestion, bronze Parquet, dbt star schema, tests, CI | Done (on fixture) |
| 2 | Run on real DVF for one department, data-quality profiling and fixes | Done on one department-year (heuristic dedup and outlier rules, no external validation) |
| 3 | AWS: apply Terraform, upload bronze to S3, Glue catalog, Athena queries | Done on one department-year, manual steps |
| 4 | dbt on Athena (`dbt-athena`), incremental models | Done for one department-year (full refresh, no incremental models yet) |
| 5 | Airflow orchestration (local Docker first) | Done locally: Airflow DAG with a `local` (DuckDB) and an `athena` target, full DAG tested with `airflow dags test` on both targets, not triggered through the scheduler, see [airflow/README.md](airflow/README.md) |
| 6 | Cost report, docs, optional Spark/Glue job comparison | Cost report done ([docs/cost-report.md](docs/cost-report.md)); Spark/Glue comparison not started |

## Tests and CI

GitHub Actions runs on every pull request and every push to `main` (continuous integration only:
nothing is deployed automatically).

| Check | Where it runs |
|---|---|
| `ruff check src tests`, `pytest` (13 tests, including documentation consistency and dashboard aggregates) | CI |
| `dbt build` on DuckDB with the synthetic fixture (5 models, 23 data tests) | CI |
| `terraform fmt -check`, `init -backend=false`, `validate` | CI |
| dbt on the real Herault 2024 data (DuckDB) and on Athena | By hand only |
| `dvf download`, `terraform apply`, the Airflow DAG | By hand only |

Why the CI is limited to the fixture and DuckDB: it needs no AWS account, no credentials and no
cost, and it does not depend on an external website being available. The consequence is that the
28 of 28 dbt results in CI cover the synthetic fixture, not real data. Real-data and Athena runs
were done manually and are described above. Not done yet: SQL linting (for example sqlfluff),
pre-commit hooks, and `ruff` on `airflow/` and `scripts/`.

## Known limitations

- One department and one year (Herault, 2024) only: no multi-year or national load yet.
- Costs are computed from measured usage, not from the AWS invoice; national figures are estimates.
- The Airflow DAG runs locally and on demand; it was tested with `airflow dags test`, not
  triggered by the scheduler, and `download` is not covered by CI.
- Deduplication and outlier rules are heuristics, with no external validation.
- dbt models are rebuilt in full (no incremental models).
- The Terraform stack is applied by hand; there is no automated deployment.

## Documentation

| Document | Content |
|---|---|
| [docs/README.md](docs/README.md) | Index of all documents |
| [docs/decisions/](docs/decisions/) | Architecture decision records |
| [docs/data-dictionary.md](docs/data-dictionary.md) | Columns of the gold tables |
| [docs/dbt-on-athena.md](docs/dbt-on-athena.md) | Running dbt on Athena |
| [docs/terraform-state-backend.md](docs/terraform-state-backend.md) | Terraform state in S3 |
| [docs/cost-report.md](docs/cost-report.md) | Measured costs and projections |
| [docs/dashboard.md](docs/dashboard.md) | Sales dashboard (web page): design, checks, limits |
| [docs/power-bi.md](docs/power-bi.md) | Power BI report: setup, model, measures, checks |
| [airflow/README.md](airflow/README.md) | Local orchestration |

## Cost control

Terraform sets an Athena per-query scan cap (1 GiB) and a monthly budget alert. The alert
does not block spending. Deploying is a manual step (see [terraform/README.md](terraform/README.md)).

## Layout

```
src/dvf_pipeline/   download, CSV -> Parquet, dashboard export
dbt/                staging + marts (DuckDB and Athena profiles)
terraform/          S3, Glue database, Athena workgroup, budget
powerbi/            Power BI project (model and report)
airflow/            local Airflow (Docker) DAG
scripts/            cost report script
docs/               decisions, data dictionary, reports
tests/              pytest + synthetic fixture
sql/athena/         Athena table definition and checks
.github/workflows/  CI
```

## License

MIT. DVF data: open licence (Etalab), see the dataset page.
