# Power BI report: can EUR 200,000 buy a family house in the Hérault?

**Answer.** In 2024, 19% of the family houses sold in the department went for EUR 200,000 or less
(972 of 5,100). The best odds are inland, around Béziers and Bédarieux (69% in Bédarieux). In Sète and
La Grande-Motte, none did. A family house is a sale of exactly one house of 80 m² or more.

![Budget question page](../docs/img/powerbi-budget.png)

| Page | Question it answers |
|---|---|
| Budget question | Where does the chosen budget buy a family house? |
| Market | How many sales, when, and at what price? |
| Communes | How does each commune compare with the department? |
| Data quality | What is left out, what is missing, which rules apply? |

## How it is built

- **Star schema** from the dbt pipeline: `fact_sale` with `dim_date`, `dim_commune`, `dim_property_type`,
  exported to Parquet by `dvf export-gold`.
- **SQL**: one readable query per question in [../sql/dashboard/](../sql/dashboard/), tested on a small
  dataset. Queries 05 and 06 feed the data-quality page. The others recompute the report's figures.
- **DAX**: measures with a one-line description each, mostly in
  [Sale.tmdl](RealEstateSales.SemanticModel/definition/tables/Sale.tmdl).

```dax
Share within budget =
IF ( [Family houses] >= 20, DIVIDE ( [Family houses within budget], [Family houses] ) )
```

## Open it

Power BI Desktop (Windows) is needed. Export the data, open `RealEstateSales.pbip`, set the `DataFolder`
parameter (*Transform data > Edit parameters*) to the folder of the Parquet files, ending with a
backslash, then refresh. The first page must show 5,100 family houses.

## Limits

- **Prices per m² are estimates**: sale price divided by built area. Land and condition are not separated,
  and the cleaning rules are heuristics without external validation.
- One department, one year (2024): no trend, no forecast.
- Local files in import mode: no scheduled refresh, not published to the Power BI service.
