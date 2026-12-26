-- Data quality: how many lines and sales remain after each step, from raw file to price figures.
-- Lines are not counted after step 3: from there the grain is the sale.
SELECT 1 AS step_order, 'Raw file' AS step, count(*) AS lines, count(DISTINCT id_mutation) AS sales
FROM stg_dvf
UNION ALL
SELECT 2, 'Ordinary sales only', count(*), count(DISTINCT id_mutation)
FROM stg_dvf
WHERE nature_mutation = 'Vente'
UNION ALL
SELECT 3, 'Price present', count(*), count(DISTINCT id_mutation)
FROM stg_dvf
WHERE nature_mutation = 'Vente' AND sale_value_eur > 0
UNION ALL
SELECT 4, 'No quality flag', NULL, count(*)
FROM fact_sale
WHERE NOT is_mixed_use AND NOT is_multi_commune AND NOT is_price_outlier
UNION ALL
SELECT 5, 'Dwelling with a price per m2', NULL, count(*)
FROM fact_sale
WHERE NOT is_mixed_use AND NOT is_multi_commune AND NOT is_price_outlier
  AND price_per_m2 IS NOT NULL
ORDER BY step_order;
