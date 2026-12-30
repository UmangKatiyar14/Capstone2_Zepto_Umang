# D2: Audit of AI-Generated Draft Query

## 1\. Draft Output on Raw Tables

Running the assistant's draft verbatim against `raw_daily_sales`, `sku_master`, and `calendar` produces:

| category | diwali\_week\_units | base\_units | uplift |
| :---- | ----: | ----: | ----: |
| Beverages | 3,415 | 3,036 | 1.12 |
| Diyas & Decor | 1,905 | 1,280 | 1.49 |
| Dry Fruits | 1,953 | 1,192 | 1.64 |
| Snacks | 4,829 | 3,545 | 1.36 |
| Staples | 4,112 | 4,034 | 1.02 |
| Sweets | 2,362 | 1,600 | 1.48 |

## 2\. Defects Found and Proven (6 Defects)

### Defect 1: Wrong Diwali week (`week_no = 95` instead of `96`) and shifted baseline window

- **Proof query:**

```sql
SELECT DISTINCT week_no, week_start, is_festive_week, festival_label
FROM calendar
WHERE week_no BETWEEN 94 AND 97
ORDER BY week_no;
```

- **Proof result:**  
  - `week_no = 95` (`2024-10-21`) has `festival_label = 'Diwali run-up'`.  
  - `week_no = 96` (`2024-10-28`) has `festival_label = 'Diwali'`.  
  - Using week 95 also shifts the trailing 12-week baseline window to `83–94` instead of `84–95`.  
- **Fix:** Filter the target week with `week_no = 96 AND festival_label = 'Diwali'` and set the baseline window to `week_no BETWEEN 84 AND 95`.

### Defect 2: Festive weeks are NOT excluded from the baseline

- **Proof query:**

```sql
SELECT DISTINCT week_no, week_start, festival_label
FROM calendar
WHERE week_no BETWEEN 83 AND 94 AND is_festive_week = 1
ORDER BY week_no;
```

- **Proof result:** **4 festive weeks** leaked into the draft's baseline window `83–94`: week 86 (`Raksha Bandhan`), week 88 (`Ganesh Chaturthi`), week 92 (`Navratri`), and week 93 (`Navratri`). In the true window `84–95`, **5 festive weeks** must be excluded (the same 4 plus week 95 `Diwali run-up`), leaving 7 non-festive weeks.  
- **Fix:** Add `AND is_festive_week = 0` inside the `base` CTE (never `festival_label = ''`, because blank CSV labels load as `NULL` in SQLite).

### Defect 3: Reads uncleaned `raw_daily_sales`, silently dropping 7.08% of rows on `INNER JOIN`

- **Proof query:**

```sql
SELECT COUNT(*) AS raw_rows,
       SUM(CASE WHEN s.sku_id IS NULL THEN 1 ELSE 0 END) AS dropped_rows,
       ROUND(100.0 * SUM(CASE WHEN s.sku_id IS NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS dropped_pct
FROM raw_daily_sales d
LEFT JOIN sku_master s ON d.sku_id = s.sku_id;
```

- **Proof result:** **2,149 of 30,374 rows (7.08%)** fail to join to `sku_master` because `sku_id` in `raw_daily_sales` contains lowercase IDs (1,196 rows after dedup) and trailing spaces (947 rows after dedup).  
- **Fix:** Query the cleaned table `weekly_demand` (built from `clean_daily_sales`, where `sku_id` is stripped and uppercased so 0 rows are dropped).

### Defect 4: Entry-error outliers (`units_sold > 1000`) inflate baseline demand

- **Proof query:**

```sql
SELECT c.week_no, d.sale_date, d.sku_id, s.category, d.units_sold
FROM raw_daily_sales d
INNER JOIN sku_master s ON d.sku_id = s.sku_id
INNER JOIN calendar c ON d.sale_date = c.date
WHERE c.week_no BETWEEN 83 AND 96 AND d.units_sold > 1000;
```

- **Proof result:** Week 91 (`2024-09-28`) contains **1 extreme entry error** in the joined draft window: `SKU012` (`Diyas & Decor`) with **4,347 units** on a single day (across the full raw table there are 12 rows between 2,015 and 8,294 units, whereas the cleaned maximum is 384 units). This single row lifts `Diyas & Decor`'s draft baseline to 1,280 units versus 942 units after cleaning.  
- **Fix:** Use `weekly_demand`, built after blanking all daily `units_sold > 1000` (A1 rule 4).

### Defect 5: Exact duplicate rows are not removed

- **Proof:** In pandas on `data/raw_daily_sales.csv`, `raw.duplicated().sum()` equals **50 exact duplicate rows**. Within the joined draft window (`week_no BETWEEN 83 AND 96`), SQL check confirms **1 matched duplicate row in week 92**:

```sql
SELECT c.week_no, COUNT(*) AS raw_rows,
       COUNT(*) - COUNT(DISTINCT d.sale_date || '|' || d.sku_id) AS dup_rows_same_key
FROM raw_daily_sales d
INNER JOIN calendar c ON d.sale_date = c.date
WHERE c.week_no BETWEEN 83 AND 96
GROUP BY c.week_no
HAVING dup_rows_same_key > 0;
```

- **Fix:** Deduplicate upstream in `clean_data.py` (A1 rule 1\) and query `weekly_demand`.

### Defect 6: Raw `SUM(d.units_sold)` treats blank daily values as zero instead of applying R1 (`7 * AVG`)

- **Proof query:**

```sql
SELECT c.week_no, COUNT(*) AS total_rows,
       SUM(CASE WHEN d.units_sold IS NULL THEN 1 ELSE 0 END) AS null_rows
FROM raw_daily_sales d
INNER JOIN sku_master s ON d.sku_id = s.sku_id
INNER JOIN calendar c ON d.sale_date = c.date
WHERE c.week_no BETWEEN 83 AND 96
GROUP BY c.week_no
HAVING null_rows > 0
ORDER BY c.week_no;
```

- **Proof result:** Across matched rows in weeks 83–96 there are **24 blank `units_sold` entries** across 11 weeks (including 6 in week 83, 4 in week 91, 2 in week 95, and 2 in week 96). `SUM` ignores those days and silently treats them as zero sales rather than scaling the observed daily average to 7 days.  
- **Fix:** Use `weekly_demand.weekly_units`, which implements R1 (`ROUND(7.0 * AVG(units_sold), 4)` over non-blank days).

*(Additional note: the corrected query also writes `1.0 * w.units / b.base_units` to guarantee floating-point division across SQL dialects.)*

## 3\. Corrected Query (Run on Cleaned `weekly_demand`)

```sql
WITH wk AS (
    SELECT s.category, w.week_no, w.is_festive_week, w.festival_label,
           SUM(w.weekly_units) AS units
    FROM weekly_demand w
    INNER JOIN sku_master s ON w.sku_id = s.sku_id
    WHERE w.week_no BETWEEN 84 AND 96
    GROUP BY s.category, w.week_no, w.is_festive_week, w.festival_label
),
base AS (
    SELECT category, AVG(units) AS base_units, COUNT(*) AS n_base_weeks
    FROM wk
    WHERE week_no BETWEEN 84 AND 95
      AND is_festive_week = 0
    GROUP BY category
)
SELECT w.category,
       ROUND(w.units, 0) AS diwali_week_units,
       ROUND(b.base_units, 0) AS base_units,
       b.n_base_weeks,
       ROUND(1.0 * w.units / b.base_units, 2) AS uplift
FROM wk w
INNER JOIN base b ON w.category = b.category
WHERE w.week_no = 96
  AND w.festival_label = 'Diwali'
ORDER BY w.category;
```

### Corrected Output

| category | diwali\_week\_units | base\_units | n\_base\_weeks | uplift |
| :---- | ----: | ----: | ----: | ----: |
| Beverages | 3,970 | 3,383 | 7 | 1.17 |
| Diyas & Decor | 3,033 | 942 | 7 | 3.22 |
| Dry Fruits | 2,689 | 1,184 | 7 | 2.27 |
| Snacks | 6,813 | 3,683 | 7 | 1.85 |
| Staples | 5,162 | 4,060 | 7 | 1.27 |
| Sweets | 3,670 | 1,493 | 7 | 2.46 |

## 4\. Before-and-After Comparison of 2024 Diwali Uplift

| category | draft\_uplift | corrected\_uplift | difference (corrected \- draft) |
| :---- | ----: | ----: | ----: |
| Beverages | 1.12 | 1.17 | \+0.05 |
| Diyas & Decor | 1.49 | 3.22 | \+1.73 |
| Dry Fruits | 1.64 | 2.27 | \+0.63 |
| Snacks | 1.36 | 1.85 | \+0.49 |
| Staples | 1.02 | 1.27 | \+0.25 |
| Sweets | 1.48 | 2.46 | \+0.98 |

### Why the corrected values differ

The draft severely understates every category's Diwali uplift—most starkly Diyas & Decor (1.49 vs 3.22) and Sweets (1.48 vs 2.46)—because it divides the smaller `Diwali run-up` week (week 95\) instead of actual `Diwali` (week 96\) by an inflated baseline that includes four festive weeks and a 4,347-unit entry error on SKU012. Cleaning `sku_id` casing/spaces, removing duplicates, and scaling missing daily entries with R1 (`7 * AVG`) also restores the 7.08% of rows dropped by the draft's raw `INNER JOIN` and prevents blank days from depressing weekly totals.