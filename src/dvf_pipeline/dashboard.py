"""Static sales dashboard built from the gold star schema.

Every figure is computed here, in SQL, on the gold tables. The page only selects and draws
precomputed aggregates, so it contains no sale-level row. A median or quartile is published
only when at least MIN_SALES sales support it.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb

MIN_SALES = 10
BIN_WIDTH = 250  # EUR per m2
MAX_BIN = 32  # last bin gathers everything from MAX_BIN * BIN_WIDTH upwards
TEMPLATE = Path(__file__).with_name("dashboard_template.html")
TYPE_KEYS = {"Maison": "house", "Appartement": "apartment", "Terrain / autre": "other"}

# One row per sale and per (type, period) filter value it belongs to.
SALES_VIEW = """
create temp view sales as
with base as (
    select
        f.commune_code, f.property_type_key, f.sale_value_eur, f.price_per_m2,
        d.year, d.month, d.quarter,
        not (f.is_mixed_use or f.is_multi_commune or f.is_price_outlier) as is_clean
    from fact_sale f join dim_date d using (date_key)
),
by_type as (
    select *, unnest([property_type_key, 'all']) as type_filter from base
)
select *, unnest(['year', 'Q' || quarter]) as period_filter from by_type
"""

# Prices: flagged sales are excluded. Counts: every sale is kept.
STATS = """
    count(*) as sales,
    count(*) filter (where is_clean) as clean_sales,
    median(sale_value_eur) filter (where is_clean) as median_value,
    count(price_per_m2) filter (where is_clean) as priced_sales,
    quantile_cont(price_per_m2, [0.25, 0.5, 0.75]) filter (where is_clean) as quartiles
"""


def _cell(sales, clean_sales, median_value, priced_sales, quartiles) -> list:
    """[sales, median price, priced sales, p25, median, p75]; None when under MIN_SALES."""
    value = round(float(median_value)) if clean_sales >= MIN_SALES else None
    q = [round(float(x)) for x in quartiles] if priced_sales >= MIN_SALES else [None] * 3
    return [sales, value, priced_sales, *q]


def build_payload(db: Path) -> dict:
    con = duckdb.connect(str(db), read_only=True)
    try:
        years = [r[0] for r in con.execute(
            "select distinct d.year from fact_sale join dim_date d using (date_key)").fetchall()]
        if len(years) != 1:
            raise ValueError(f"the dashboard expects exactly one year of sales, found {years}")
        con.execute(SALES_VIEW)
        names = dict(con.execute("select commune_code, commune_name from dim_commune "
                                 "order by commune_code, commune_name").fetchall())
        scopes: dict[str, dict] = {}

        def scope(code: str) -> dict:
            return scopes.setdefault(code, {"cells": {}, "monthly": {}, "hist": {}})

        def key(type_filter: str) -> str:
            return TYPE_KEYS.get(type_filter, type_filter)

        groupings = [("''", ""), ("commune_code", ", commune_code")]
        for code_sql, group in groupings:
            for code, t, p, *stats in con.execute(
                f"select {code_sql}, type_filter, period_filter, {STATS} from sales "
                f"group by type_filter, period_filter{group}"
            ).fetchall():
                scope(code)["cells"][f"{key(t)}|{p}"] = _cell(*stats)
            for code, t, month, sales, priced, med in con.execute(
                f"""select {code_sql}, type_filter, month, count(*),
                           count(price_per_m2) filter (where is_clean),
                           median(price_per_m2) filter (where is_clean)
                    from sales where period_filter = 'year'
                    group by type_filter, month{group}"""
            ).fetchall():
                series = scope(code)["monthly"].setdefault(
                    key(t), {"sales": [0] * 12, "median": [None] * 12})
                series["sales"][month - 1] = sales
                if priced >= MIN_SALES:
                    series["median"][month - 1] = round(float(med))

        # Distribution of price per m2, department level only.
        for t, p, b, n in con.execute(
            f"""select type_filter, period_filter,
                       least(floor(price_per_m2 / {BIN_WIDTH}), {MAX_BIN})::int, count(*)
                from sales where is_clean and price_per_m2 is not null group by all"""
        ).fetchall():
            hist = scope("")["hist"].setdefault(f"{key(t)}|{p}", [0] * (MAX_BIN + 1))
            hist[b] = n

        total, flagged = con.execute(
            "select count(*), count(*) filter (where is_mixed_use or is_multi_commune "
            "or is_price_outlier) from fact_sale").fetchone()
        departments = [r[0] for r in con.execute(
            "select distinct department_code from dim_commune order by 1").fetchall()]
    finally:
        con.close()

    return {
        "year": years[0],
        "departments": departments,
        "minSales": MIN_SALES,
        "binWidth": BIN_WIDTH,
        "totalSales": total,
        "flaggedSales": flagged,
        "communes": {code: names.get(code, code) for code in sorted(scopes) if code},
        "scopes": scopes,
    }


def render(payload: dict, synthetic: bool = False) -> str:
    data = json.dumps({**payload, "synthetic": synthetic}, ensure_ascii=False,
                      separators=(",", ":"))
    # "</" would close the script element early.
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", data.replace("</", "<\\/"))


def build_dashboard(db: Path, out: Path, synthetic: bool = False) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(build_payload(db), synthetic), encoding="utf-8")
    return out
