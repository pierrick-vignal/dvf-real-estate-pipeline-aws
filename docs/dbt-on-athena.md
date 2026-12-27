# Running the dbt models on Athena

Status: the models run on both DuckDB (local, CI) and Athena. The DuckDB run is tested in
CI. The Athena run was done by hand from CloudShell on 2026-11-29 (5 models and 23 data tests pass,
`fact_sale` = 26,652 rows, same flag counts as local). It is not automated in CI.

## What changed to make the SQL portable

| DuckDB-only construct | Replacement | Where |
|---|---|---|
| `read_parquet(...)` | `bronze_relation()` macro: Parquet glob on DuckDB, Glue table `dvf_bronze` (dbt source) on Athena | `dbt/macros/portable.sql` |
| `strftime(d, '%Y%m%d')` | `date_key()` macro (`year*10000 + month*100 + day`) | `dim_date`, `fact_sale` |
| `group by all` | explicit column lists | `fact_sale` |
| `qualify row_number() ...` | subquery with `row_number()` and `where rn = 1` | `fact_sale` |

Athena engine v3 (Trino) supports the rest: `try_cast`, `bool_or`, `is distinct from`,
`values ... as t(...)`, window functions.

## Run (from AWS CloudShell, same account and region as Terraform)

CloudShell has no C compiler or Python headers by default; `pip install dbt-athena` fails
building `mmh3` until `sudo dnf install -y gcc python3.13-devel` is run.

```bash
git clone https://github.com/pierrick-vignal/dvf-real-estate-pipeline-aws && cd dvf-real-estate-pipeline-aws
python3 -m venv .venv && source .venv/bin/activate
pip install "dbt-athena>=1.9"
export AWS_REGION=eu-north-1
export DVF_LAKE_BUCKET=<lake-bucket>        # terraform output lake_bucket
cd dbt
dbt debug  --profiles-dir . --target athena
dbt build  --profiles-dir . --target athena
```

dbt creates the Glue database `dvf_gold` (override with `DVF_DBT_SCHEMA`) and writes the
four marts as Parquet tables under `s3://<lake-bucket>/gold/`. The staging view reads
`dvf_pipeline_db.dvf_bronze`. All queries run in the `dvf-pipeline-wg` workgroup, so the
1 GiB per-query scan cap applies.

## Checks after the first run

1. `dbt build` passes (5 models and 23 data tests locally, the same on Athena).
2. `select count(*) from dvf_gold.fact_sale` returns 26,652 (local DuckDB run, Herault 2024).
3. Flag counts match the local run: mixed use 361, multi-commune 105, price outlier 194.
4. Record the bytes scanned per query and the run time in [cost-report.md](cost-report.md).

If a count differs, the likely causes are a SQL dialect difference (for example integer
division or null ordering) or a different bronze file; compare `stg_dvf` first.

## Cleaning up

The gold tables are small. To remove them: drop the `dvf_gold` database in Athena and
delete the `gold/` prefix in the bucket. `terraform destroy` does not know about them.
