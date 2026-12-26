"""Dashboard SQL queries and Power BI export, checked on a small hand-built gold schema."""
from pathlib import Path

import duckdb
import pytest

from dvf_pipeline.export import export_gold

SQL_DIR = Path(__file__).resolve().parents[1] / "sql/dashboard"
FLAGS = "false is_mixed_use, false is_multi_commune"


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "gold.duckdb"
    con = duckdb.connect(str(path))
    con.execute("create table dim_date as select 20240115 date_key, 1 as month")
    con.execute("create table dim_commune as select 'A' commune_code, 'Alpha' commune_name")
    con.execute("create table dim_property_type as select 'Maison' property_type_key, "
                "'House' property_type_label")
    # 20 houses of 100 m2 from 110,000 to 300,000 EUR, one small house and one flagged house.
    con.execute(f"""create table fact_sale as
        select 'S' || i sale_id, 20240115 date_key, 'A' commune_code, 'Maison' property_type_key,
               (100000 + 10000 * i)::decimal(14, 2) sale_value_eur, 100.0::double built_area_m2,
               1::hugeint dwelling_units, (1000 + 100 * i)::double price_per_m2,
               {FLAGS}, false is_price_outlier
        from range(1, 21) t(i)
        union all select 'small', 20240115, 'A', 'Maison', 90000, 40, 1, 2250, {FLAGS}, false
        union all select 'odd', 20240115, 'A', 'Maison', 100, 100, 1, 1, {FLAGS}, true""")
    # Raw lines: one per sale, plus one sale without price and one exchange.
    con.execute("""create table stg_dvf as
        select sale_id id_mutation, 'Vente' nature_mutation, sale_value_eur, 'Maison' local_type,
               built_area_m2, null::double land_area_m2, 'A' commune_code, date '2024-01-15' sale_date
        from fact_sale
        union all select 'no price', 'Vente', null, null, null, 10, 'A', date '2024-01-15'
        union all select 'exchange', 'Echange', 1, null, null, 10, 'A', date '2024-01-15'""")
    con.close()
    return path


def run(db, name):
    con = duckdb.connect(str(db), read_only=True)
    try:
        return con.execute((SQL_DIR / name).read_text(encoding="utf-8")).fetchall()
    finally:
        con.close()


def test_every_query_runs(db):
    files = sorted(SQL_DIR.glob("*.sql"))
    assert files
    for file in files:
        assert run(db, file.name), f"{file.name} returns no row"


def test_budget_counts_only_unflagged_family_houses(db):
    # 110,000 to 200,000 EUR: 10 of the 20 houses. The small and the flagged ones are out.
    assert [(n, k, float(s)) for n, k, s in run(db, "01_budget_answer.sql")] == [(20, 10, 0.5)]
    assert run(db, "02_budget_by_commune.sql")[0][:3] == ("Alpha", 20, 10)


def test_load_steps_only_go_down(db):
    assert [(r[0], r[3]) for r in run(db, "05_load_steps.sql")] == [
        (1, 24), (2, 23), (3, 22), (4, 21), (5, 21)]


def test_missing_prices_are_counted(db):
    assert run(db, "06_missing_values.sql")[0][1:4] == ("Sale price", 24, 1)


def test_export_writes_every_table_without_the_sale_identifier(db, tmp_path):
    paths = export_gold(db, tmp_path / "out", SQL_DIR, tmp_path)
    assert [p.stem for p in paths] == ["fact_sale", "dim_date", "dim_commune", "dim_property_type",
                                       "quality_load_steps", "quality_missing_values"]
    columns = [c[0] for c in duckdb.sql(
        f"describe select * from read_parquet('{paths[0]}')").fetchall()]
    assert "sale_id" not in columns and "dwelling_units" in columns
