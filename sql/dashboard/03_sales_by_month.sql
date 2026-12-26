-- Number of sales per month, by property type.
SELECT
    d.month,
    p.property_type_label,
    count(*) AS sales
FROM fact_sale f
JOIN dim_date          d ON d.date_key          = f.date_key
JOIN dim_property_type p ON p.property_type_key = f.property_type_key
GROUP BY d.month, p.property_type_label
ORDER BY d.month, p.property_type_label;
