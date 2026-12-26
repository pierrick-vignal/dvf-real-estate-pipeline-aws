"""Export the gold star schema to Parquet files for the Power BI model."""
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


def export_gold(db: Path, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db), read_only=True)
    try:
        paths = []
        for table, query in TABLES.items():
            target = out_dir / f"{table}.parquet"
            con.execute(f"COPY ({query}) TO ? (FORMAT PARQUET, COMPRESSION SNAPPY)", [str(target)])
            paths.append(target)
    finally:
        con.close()
    return paths
