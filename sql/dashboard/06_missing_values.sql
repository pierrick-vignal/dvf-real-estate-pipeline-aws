-- Data quality: missing values in the raw lines, and what the model does with them.
SELECT 1 AS field_order, 'Sale price' AS field, count(*) AS lines_checked,
       count(*) - count(sale_value_eur) AS missing_lines,
       'Line left out' AS handling
FROM stg_dvf
UNION ALL
SELECT 2, 'Built area (houses and apartments)', count(*), count(*) - count(built_area_m2),
       'Ignored when areas are summed'
FROM stg_dvf
WHERE local_type IN ('Maison', 'Appartement')
UNION ALL
SELECT 3, 'Building type', count(*), count(*) - count(local_type),
       'Kept: a line without building is land'
FROM stg_dvf
UNION ALL
SELECT 4, 'Land area', count(*), count(*) - count(land_area_m2),
       'Kept: usual for apartments'
FROM stg_dvf
UNION ALL
SELECT 5, 'Commune', count(*), count(*) - count(commune_code), 'Required by the model'
FROM stg_dvf
UNION ALL
SELECT 6, 'Sale date', count(*), count(*) - count(sale_date), 'Required by the model'
FROM stg_dvf
ORDER BY field_order;
