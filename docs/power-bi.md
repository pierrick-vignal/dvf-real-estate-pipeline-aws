# Power BI report

A three-page report on the gold star schema (Herault, 2024), stored as a Power BI project
([../powerbi/RealEstateSales.pbip](../powerbi/RealEstateSales.pbip)): the model is in TMDL and the
pages are in JSON, so changes can be reviewed in Git.

| Page | Content |
|---|---|
| Overview | Key figures, sales and median price per month, highest-priced communes, price distribution |
| Communes | Price against volume, table of prices with the gap to the department median |
| Data quality | Sales left out of the price figures, by reason and property type |

![Communes page](img/powerbi-communes.png)

![Data quality page](img/powerbi-quality.png)

## Open it

Needs Windows and Power BI Desktop. The project holds no data: it reads Parquet files that you build.

1. Build the gold tables on real data ([README](../README.md#quick-start-local-no-aws-needed)), then run
   `dvf export-gold`. It writes four files to `data/powerbi/`.
2. Open `powerbi/RealEstateSales.pbip`.
3. In *Transform data > Edit parameters*, set `DataFolder` to the full path of `data/powerbi`,
   ending with a backslash.
4. Refresh. *Number of sales* must show 26,652 for the published dataset.

## Model

`Sale` is linked to `Date`, `Commune` and `Property type` by one-to-many relationships with
single-direction filters, as in the dbt star schema. The sale identifier is not exported, because the
report only aggregates.

| Measure | Rule |
|---|---|
| Number of sales | All sales, flagged ones included |
| Median sale price | `MEDIAN`, flagged sales excluded, blank under 10 sales |
| Lower quartile, median, upper quartile per m2 | `PERCENTILE.INC`, same exclusions, blank under 10 priced sales |
| Gap to department median | Commune median against the department median, for the same type and period |
| Flagged sales, flagged share | Sales with at least one flag (mixed use, multi-commune, price outlier) |

The gap uses `REMOVEFILTERS ( Commune )`: the commune selection is dropped, the other filters stay.

## Checks

Run by hand in Power BI Desktop 2.161, not in CI:

- Eight key measures match the values computed in SQL for the [web dashboard](dashboard.md): 26,652 sales,
  636 flagged, 18,602 priced, 340 communes, a median price of 141,000 EUR, and 2,174, 3,157 and
  4,154 EUR per m2 for the quartiles and the median.
- By type: 8,305 houses at 2,945 EUR per m2 and 10,857 apartments at 3,316 EUR per m2.
- Microsoft's report validator returns no error and no warning.
- Not checked on screen: the synchronisation of the three filters across pages.

## Limits

- Import mode from local Parquet files: no direct connection to Athena and no scheduled refresh.
- Not published to the Power BI service.
- The deduplication and outlier rules are heuristics without external validation: prices are indicative.
