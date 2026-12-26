"""Dashboard aggregates, checked on a small hand-built gold schema."""
import duckdb
import pytest

from dvf_pipeline.dashboard import MIN_SALES, build_payload, render
from dvf_pipeline.export import export_gold


@pytest.fixture
def gold(tmp_path):
    db = tmp_path / "gold.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create table dim_date as select 20240115 date_key, 2024 as year, 1 as month, "
                "1 as quarter union all select 20240615, 2024, 6, 2")
    con.execute("create table dim_commune as select '34001' commune_code, 'Alpha' commune_name, "
                "'34' department_code union all select '34002', 'Beta', '34'")
    con.execute("create table fact_sale (commune_code varchar, date_key int, "
                "property_type_key varchar, sale_value_eur decimal(14,2), price_per_m2 double, "
                "is_mixed_use boolean, is_multi_commune boolean, is_price_outlier boolean)")
    # Alpha: 11 clean houses in January at 1000..2000 EUR/m2, plus one flagged outlier.
    for i in range(11):
        price = 1000 + 100 * i
        con.execute("insert into fact_sale values ('34001', 20240115, 'Maison', ?, ?, "
                    "false, false, false)", [price * 100, price])
    con.execute("insert into fact_sale values ('34001', 20240115, 'Maison', 1, 0.01, "
                "false, false, true)")
    # Beta: too few sales for any price figure.
    con.execute("insert into fact_sale values ('34002', 20240615, 'Appartement', 90000, 3000, "
                "false, false, false)")
    con.close()
    return db


def test_counts_keep_flagged_sales_and_prices_exclude_them(gold):
    cells = build_payload(gold)["scopes"]["34001"]["cells"]
    assert cells["house|year"] == [12, 150000, 11, 1250, 1500, 1750]


def test_no_price_figure_under_the_threshold(gold):
    scope = build_payload(gold)["scopes"]["34002"]
    assert scope["cells"]["apartment|year"] == [1, None, 1, None, None, None]
    assert MIN_SALES > 1
    assert scope["monthly"]["apartment"]["median"] == [None] * 12


def test_filters_add_up(gold):
    payload = build_payload(gold)
    cells = payload["scopes"][""]["cells"]
    assert cells["all|year"][0] == payload["totalSales"] == 13
    assert cells["all|Q1"][0] + cells["all|Q2"][0] == 13
    assert sum(payload["scopes"][""]["monthly"]["all"]["sales"]) == 13
    assert sum(payload["scopes"][""]["hist"]["all|year"]) == 12  # the outlier is left out


def test_render_embeds_data_and_cannot_be_broken_by_a_name(gold):
    payload = build_payload(gold)
    payload["communes"]["34001"] = "</script><b>"
    html = render(payload, synthetic=True)
    assert "__DATA__" not in html and "</script><b>" not in html
    assert '"synthetic":true' in html


def test_export_gold_drops_the_sale_identifier(tmp_path):
    db = tmp_path / "gold.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create table fact_sale as select 'S1' sale_id, 20240115 date_key, "
                "1::hugeint dwelling_units")
    for table in ("dim_date", "dim_commune", "dim_property_type"):
        con.execute(f"create table {table} as select 1 as k")
    con.close()
    paths = export_gold(db, tmp_path / "out")
    assert [p.stem for p in paths] == ["fact_sale", "dim_date", "dim_commune", "dim_property_type"]
    columns = duckdb.sql(f"describe select * from read_parquet('{paths[0]}')").fetchall()
    assert [(c[0], c[1]) for c in columns] == [("date_key", "INTEGER"),
                                               ("dwelling_units", "INTEGER")]
