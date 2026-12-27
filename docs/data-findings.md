# Findings on real data (Hérault, 2024)

What the source file contains, which sales are left out, and how its defects are handled.

Volumes of the downloaded file (they can change when the source is republished):

| Stage | Count |
|---|---|
| Raw lines | 69,651 |
| Distinct mutations | 29,565 |
| Eligible lines (`Vente`, positive price) | 60,775 |
| Sales in `fact_sale` | 26,652 |

**Exclusions.** Only `nature_mutation = 'Vente'` is kept. This leaves out, counted as
mutations before any price filter: off-plan sales (VEFA, 2,421), building land sales
(`Vente terrain à bâtir`, 182), exchanges (180) and auctions (89). Results therefore do not
describe the off-plan market.

**Defects found and how they are handled:**

| Finding | Handling |
|---|---|
| A dwelling can be repeated for each land use (`nature de culture`) of its parcel, which inflates built area | Dwelling units are deduplicated before summing |
| Land area is repeated across lines | Deduplicated separately, per parcel, disposition, land use and area |
| The price-total test compared floating-point sums with strict equality and failed | Prices are `decimal(14,2)` |
| Some sales mix dwellings and commercial premises, so the whole price lands on the dwelling area | Flagged `is_mixed_use` (361 sales) |
| Some sales span several communes | Flagged `is_multi_commune` (105); the commune with the largest dwelling area is kept (ties: lowest code) |
| Implausible prices per m² (such as 1 EUR sales or 1 m² dwellings) | Flagged `is_price_outlier` (194): below 300 or above 30,000 EUR/m², or built area under 9 m² |

636 sales carry at least one flag. They stay in `fact_sale`; price-per-m² analyses should
exclude them.

**Limits.** One department and one year only. Surface deduplication and outlier thresholds
are heuristics (DVF has no unique dwelling identifier): distinct units or sub-parcels with
identical attributes could still be merged, and repeated lines could still be counted twice.
Results have not been validated against an external reference. Sales that mix houses and
apartments are not flagged: their price per m² blends both.

## Sales per month and per commune

![Sales per month](img/sales_per_month.png)

- Monthly sales go from 1,845 in January to 2,820 in December. One year is not enough to read a trend.
- 52 communes have at least 10 usable apartment sales, and 177 have at least 10 usable house sales.
  Medians close to that threshold are fragile.
- La Grande-Motte has the highest median price per m² for apartments and houses. Graissessac has the
  lowest (about 500 and 1,031 EUR/m²).

The queries are in [03_analysis.sql](../sql/athena/03_analysis.sql) and the result tables in [data/](data/).
