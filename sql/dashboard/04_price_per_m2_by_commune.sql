-- Estimated median price per m2 by commune (at least 10 priced sales), ranked.
-- quantile_cont is the exact median on DuckDB; Athena offers approx_percentile instead.
SELECT
    c.commune_name,
    count(*)                                                     AS priced_sales,
    quantile_cont(f.price_per_m2, 0.5)                           AS median_price_per_m2,
    rank() OVER (ORDER BY quantile_cont(f.price_per_m2, 0.5) DESC) AS price_rank
FROM fact_sale f
JOIN dim_commune c ON c.commune_code = f.commune_code
WHERE f.price_per_m2 IS NOT NULL
  AND NOT f.is_mixed_use
  AND NOT f.is_multi_commune
  AND NOT f.is_price_outlier
GROUP BY c.commune_name
HAVING count(*) >= 10
ORDER BY price_rank;
