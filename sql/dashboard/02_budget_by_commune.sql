-- Same question by commune, for communes with at least 20 family houses sold.
WITH family_house AS (
    SELECT commune_code, sale_value_eur
    FROM fact_sale
    WHERE property_type_key = 'Maison'
      AND dwelling_units = 1
      AND built_area_m2 >= 80
      AND NOT is_mixed_use
      AND NOT is_multi_commune
      AND NOT is_price_outlier
)
SELECT
    c.commune_name,
    count(*)                                                      AS family_houses,
    sum(CASE WHEN h.sale_value_eur <= 200000 THEN 1 ELSE 0 END)   AS within_budget,
    avg(CASE WHEN h.sale_value_eur <= 200000 THEN 1.0 ELSE 0 END) AS share_within_budget
FROM family_house h
JOIN dim_commune c ON c.commune_code = h.commune_code
GROUP BY c.commune_name
HAVING count(*) >= 20
ORDER BY share_within_budget DESC, family_houses DESC;
