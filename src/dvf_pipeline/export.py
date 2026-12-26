"""Export the gold star schema and the data-quality results to Parquet for Power BI."""
from __future__ import annotations

from pathlib import Path

import duckdb

# The sale identifier is left out: the report only aggregates.
TABLES = {
    "fact_sale": "select * exclude (sale_id) replace (dwelling_units::int as dwelling_units) "
                 "from fact_sale",
    "dim_date": "select * from dim_date",
    "dim_commune": "select * from dim_commune",
    "dim_property_type": "select * from dim_property_type",
}
# Output file -> query of sql/dashboard.
QUALITY_QUERIES = {
    "quality_load_steps": "05_load_steps.sql",
    "quality_missing_values": "06_missing_values.sql",
}


def export_gold(db: Path, out_dir: Path, sql_dir: Path = Path("sql/dashboard"),
                dbt_dir: Path = Path("dbt")) -> list[Path]:
    queries = dict(TABLES)
    for name, file in QUALITY_QUERIES.items():
        queries[name] = (sql_dir / file).read_text(encoding="utf-8").strip().rstrip(";")
    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db), read_only=True)
    try:
        # stg_dvf is a view on the bronze files, with a path relative to the dbt folder.
        con.execute(f"SET file_search_path = '{dbt_dir.resolve().as_posix()}'")
        paths = []
        for name, query in queries.items():
            target = out_dir / f"{name}.parquet"
            con.execute(f"COPY ({query}) TO ? (FORMAT PARQUET, COMPRESSION SNAPPY)", [str(target)])
            paths.append(target)
    finally:
        con.close()
    return paths
