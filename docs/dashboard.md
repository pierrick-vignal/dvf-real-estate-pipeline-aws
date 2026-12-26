# Sales dashboard (web page)

[dashboard/index.html](dashboard/index.html) is an interactive page on the gold star schema
(Herault, 2024). Download it and open it in a browser: GitHub shows the source, not the page.

![Web dashboard](img/dashboard.png)

## How it is built

```mermaid
flowchart LR
    A[(Gold tables<br/>DuckDB)] -->|SQL aggregates| B[dvf dashboard]
    C[HTML template] --> B
    B --> D[One HTML file]
```

`src/dvf_pipeline/dashboard.py` computes every figure in SQL for each combination of property
type, period and commune. The page selects and draws those results; it computes no statistic.
The command reads the local DuckDB file, not Athena.

## Why a static page and not Metabase or Superset

| Criterion | Static page | Metabase / Superset |
|---|---|---|
| Hosting | None, one file | A server and its database to run |
| Reader | Opens it in a browser | Needs access to a running instance |
| Review | SQL and template tested in Git | Mostly configured in the interface |
| Ad hoc questions, access rights, alerts | No | Yes |

One year of one department, updated by hand, does not justify a server. With several teams
asking their own questions, a BI tool on Athena would be the better choice. The same figures also
exist as a [Power BI report](../powerbi/README.md), which can be explored and changed without code.

## Definitions

| Figure | Rule |
|---|---|
| Sales | All rows of `fact_sale`, flagged sales included |
| Median sale price | Flagged sales excluded (mixed use, multi-commune, price outlier) |
| Median and quartiles of price per m2 | Same exclusions, dwellings only |
| Minimum sample | No median or quartile under 10 sales |

Medians cannot be added or averaged across filters, so each combination is computed from the
sales themselves. The page holds aggregates only, with no sale-level row, and asks search
engines not to index it. Sales counts are shown even when they are small.

## Checks

- `tests/test_dashboard.py`: exclusions, minimum sample, totals across filters, safe embedding.
- Monthly sales equal the 12 values of [data/sales_per_month.csv](data/sales_per_month.csv), computed on Athena.
- The number of priced sales matches for all 229 commune and type pairs of
  [data/median_price_per_m2_by_commune.csv](data/median_price_per_m2_by_commune.csv).
- Medians differ slightly from that file: Athena used `approx_percentile`, the dashboard uses an
  exact median. Half of the pairs differ by less than 0.3%. 35 pairs differ by more than 2%, and
  the largest gap is 20% (Riols, 12 sales): with an even, small sample the approximation can
  return one of the two central values instead of their midpoint.

The comparisons with the Athena results were made by hand, not in CI.

## Limits

- Deduplication and outlier rules are heuristics without external validation: prices are indicative.
- One department and one year: monthly changes are not a trend, and the mix of sales varies by month.
- The page is a snapshot. After a new `dbt build`, run `dvf dashboard` again.
- One year per page: the command stops if the gold tables hold several.
