-- B3

WITH sku_totals AS (
    SELECT
        s.category,
        f.sku_id,
        s.sku_name,
        ROUND(SUM(f.forecast_units), 2) AS units_4w,
        ROUND(SUM(f.value_inr), 2) AS value_inr_4w
    FROM forecast_next4w f
    INNER JOIN sku_master s
        ON f.sku_id = s.sku_id
    GROUP BY
        s.category,
        f.sku_id,
        s.sku_name
),
ranked AS (
    SELECT
        category,
        sku_id,
        sku_name,
        units_4w,
        value_inr_4w,
        ROUND(SUM(value_inr_4w) OVER (PARTITION BY category), 2) AS category_value_inr,
        ROUND(
            100.0 * value_inr_4w / SUM(value_inr_4w) OVER (PARTITION BY category),
            2
        ) AS share_of_category_pct,
        ROW_NUMBER() OVER (
            PARTITION BY category
            ORDER BY value_inr_4w DESC, sku_id ASC
        ) AS rank_in_category
    FROM sku_totals
)
SELECT
    category,
    rank_in_category,
    sku_id,
    sku_name,
    units_4w,
    value_inr_4w,
    category_value_inr,
    share_of_category_pct
FROM ranked
WHERE rank_in_category <= 3
ORDER BY
    category,
    rank_in_category;
