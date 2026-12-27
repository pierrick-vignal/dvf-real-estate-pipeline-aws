# ADR 0002: one SQL codebase for DuckDB and Athena

**Decision.** The dbt models are written once and run on DuckDB (local, CI) and on Athena (AWS).
Differences between the engines are isolated in macros (`dbt/macros/portable.sql`): the integer
date key, and the bronze relation (Parquet files on DuckDB, the Glue table `dvf_bronze` on
Athena). The profile is chosen with `--target` (`local` by default, `athena`).

**Why.** Every change can be tested in CI without an AWS account, and the same models were then
run on Athena (5 models and 23 data tests pass on both).

**Cost.** Engine-specific SQL cannot be used directly in the models; new features need a macro
or a check on both engines. Athena is not run in CI.
