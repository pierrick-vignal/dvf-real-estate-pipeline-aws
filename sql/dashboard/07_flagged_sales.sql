-- Data quality: sales kept in the counts but left out of the price figures, by rule.
-- A sale can break several rules, so the three columns do not add up to flagged_sales.
SELECT
    p.property_type_label,
    count(*)                                              AS sales,
    sum(CASE WHEN f.is_mixed_use     THEN 1 ELSE 0 END)   AS mixed_use,
    sum(CASE WHEN f.is_multi_commune THEN 1 ELSE 0 END)   AS multi_commune,
    sum(CASE WHEN f.is_price_outlier THEN 1 ELSE 0 END)   AS price_outlier,
    sum(CASE WHEN f.is_mixed_use OR f.is_multi_commune OR f.is_price_outlier
             THEN 1 ELSE 0 END)                           AS flagged_sales
FROM fact_sale f
JOIN dim_property_type p ON p.property_type_key = f.property_type_key
GROUP BY p.property_type_label
ORDER BY sales DESC;
