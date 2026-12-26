-- Where can a EUR 200,000 budget buy a family house? Answer for the whole department.
-- Family house: a sale of exactly one house, 80 m2 or more, without any quality flag.
SELECT
    count(*)                                                 AS family_houses,
    sum(CASE WHEN sale_value_eur <= 200000 THEN 1 ELSE 0 END) AS within_budget,
    avg(CASE WHEN sale_value_eur <= 200000 THEN 1.0 ELSE 0 END) AS share_within_budget
FROM fact_sale
WHERE property_type_key = 'Maison'
  AND dwelling_units = 1
  AND built_area_m2 >= 80
  AND NOT is_mixed_use
  AND NOT is_multi_commune
  AND NOT is_price_outlier;
