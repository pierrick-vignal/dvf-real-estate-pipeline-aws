# AWS deployment (Hérault, 2024)

What was deployed, in which order, and how the results compare with the local run.

## Bronze layer

Deployed manually from AWS CloudShell in `eu-north-1`. The Terraform default region is
`eu-west-3`, but the AWS free plan used here restricted the project to `eu-north-1`, so the
region is passed as a variable: `-var region=eu-north-1`.

1. `terraform apply` created 7 resources: the S3 bucket with its public access block,
   encryption and expiry rule for query results, the Glue database, the Athena workgroup and
   the monthly budget.
2. The bronze Parquet file for Herault 2024 was built in CloudShell with the same
   `dvf download` and `dvf bronze` code, then copied to
   `s3://<lake-bucket>/bronze/year=2024/department=34/`.
3. The table was declared with [`sql/athena/01_create_bronze_table.sql`](../sql/athena/01_create_bronze_table.sql)
   (no Glue crawler; the table is not managed by Terraform).
4. [`sql/athena/02_check_volumes.sql`](../sql/athena/02_check_volumes.sql) reconciles Athena
   with the local DuckDB run:

| Check | Local | Athena | Data scanned by the query |
|---|---|---|---|
| Raw lines / distinct mutations | 69,651 / 29,565 | 69,651 / 29,565 | 49,167 bytes |
| Eligible lines / sales | 60,775 / 26,652 | 60,775 / 26,652 | 178,403 bytes |

## Gold layer: dbt on Athena

`dbt build --target athena`, run from CloudShell in `eu-north-1`: 4 tables and 1 view built,
5 models and 23 data tests pass. Results match the local DuckDB run:

| Check | Local | Athena |
|---|---|---|
| `fact_sale` rows | 26,652 | 26,652 |
| Mixed use / multi-commune / price outlier | 361 / 105 / 194 | 361 / 105 / 194 |

A count over `fact_sale` scans 1,364 bytes (small Parquet table). The first run needed a C
compiler in CloudShell to install `dbt-athena` (`mmh3` dependency). Models are full refresh;
incremental models and a multi-year load are not done.

How to run it: [dbt-on-athena.md](dbt-on-athena.md).

## Where the gold tables live

The dbt tables of `dvf_gold` are written under `gold/dvf_gold/<table>` in the lake bucket. The
Athena workgroup does not enforce its configuration (`enforce_workgroup_configuration = false`),
so the dbt profile's `s3_data_dir` applies. Query results go to `athena-results/queries/` and
expire after 7 days; the gold tables are not subject to that rule.

The reason is recorded in [decision 0004](decisions/0004-athena-workgroup-no-enforced-location.md).
