# Cost report

Figures measured on 2026-12-08 with `scripts/cost_report.py` (read-only, no keys in the repo).
Scope: **one department-year** (Herault, 2024). Everything below about larger volumes is an
**estimate**, not a measurement.

## Method

- Athena: every query of the `dvf-pipeline-wg` workgroup is listed with
  `list_query_executions`; `DataScannedInBytes` is summed. Athena bills at least 10 MB per query,
  so the billed volume uses that floor. Price assumed: 5 USD per TB scanned (check the current
  price for `eu-north-1`).
- S3: objects are listed per bucket and top-level prefix (size and count).
- Budget: `dvf-pipeline-monthly` is read from AWS Budgets.
- Cost Explorer is **not** queried: it bills per request, and the account's real invoice is only
  visible in the console. The numbers below are therefore usage-based estimates, not billed amounts.

## Measured (2026-12-08)

| Item | Value |
|---|---|
| Athena queries in the workgroup | 120 |
| Data scanned | 13.0 MB |
| Billed volume (10 MB minimum per query) | 1,200 MB |
| Estimated Athena cost | ~0.006 USD |
| Lake bucket | 145 objects, 2.13 MB (`bronze/` 1.72 MB, `athena-results/` 0.41 MB) |
| State bucket | 1 object, 0.01 MB |
| Budget `dvf-pipeline-monthly` | limit 5 USD/month, actual spend 0.00 USD |

The 10 MB minimum dominates: most queries scan far less, so the cost is driven by the number of
queries (dbt runs many small ones), not by data volume.

## Projection (estimate)

Bronze for one department-year is 1.7 MB of Parquet for 69,651 lines. Scaling linearly by line
count (a rough assumption: department sizes vary a lot):

| Scope | Bronze size | One full scan | S3 storage per month |
|---|---|---|---|
| 1 department-year (measured) | 1.7 MB | negligible | < 0.001 USD |
| 1 year, all departments (~100, estimated ~3 million lines) | ~75 MB | ~75 MB, billed ~0.0004 USD | < 0.01 USD |
| France, 5 years (estimated) | ~400 MB | ~0.002 USD per full scan | < 0.01 USD |

Even with these rough numbers, storage and scans stay in cents. The real risks are many small
queries (10 MB floor each), accidental full scans of the bronze table without a partition
filter, and orchestration or compute services added later (Airflow on a server, Glue jobs), which
are not part of the current stack and are not estimated here.

## Levers already in place

- **Parquet, partitioned by year and department**: queries that filter on the partition read only
  the relevant files.
- **Workgroup cap of 1 GiB scanned per query** (enforced): a runaway query costs at most about
  0.005 USD.
- **Athena results expire after 7 days** (S3 lifecycle rule on `athena-results/queries/`).
- **Monthly budget of 5 USD** with an e-mail alert at 80% (an alert, not a block).

## Gold table location (resolved 2026-12-08)

The dbt gold tables used to live under the workgroup's enforced result location
(`athena-results/`), which is covered by the 7-day expiration rule. Moving the results to
`athena-results/queries/` did not help, because dbt derives the table location from that
location. The fix was to set `enforce_workgroup_configuration = false` on the workgroup
(Terraform, 1 in-place change): the `s3_data_dir` of the dbt profile is now honoured, and
`dvf_gold.fact_sale` is at `s3://<lake>/gold/dvf_gold/fact_sale` (checked in the Glue catalog;
`dbt build` 28/28 PASS: 5 models and 23 data tests, 26,652 rows). The per-query scan cap (1 GiB) is unchanged. Query
results still go to `athena-results/queries/` and expire after 7 days.

Trade-off: the workgroup no longer forces its result location on clients; a client that sets
its own location is not constrained.

Leftover files of the previous tables remain under `athena-results/queries/tables/` and expire on
their own within 7 days; no Glue table points to them any more.

## Regenerate

```bash
AWS_PROFILE=<profile> python scripts/cost_report.py
```
