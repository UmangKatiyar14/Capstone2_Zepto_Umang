# AI Prompt Library

This file contains:

- **D1**: Structured prompt for the Part B festive multiplier step (R2, R3, R4).  
- **D3**: Reusable prompt library entry with a defect-prevention checklist tied to the D2 audit.

## D1

### Task

Write a single SQLite-compatible SQL query (using CTEs) that computes the festive uplift multiplier for every `(category, festival_label)` pair up to and including a specified origin week `O` (for example, `O = 144`), implementing rules R2, R3, and R4 exactly. Also return the number of SKU-week observations (`n_obs`) averaged into each multiplier.

### Context

You are working inside an in-memory SQLite database loaded from CSVs for a 33-SKU dark-store cluster (30 core SKUs plus 3 launched on 2025-09-08). Use only the cleaned weekly table `weekly_demand` and dimension table `sku_master` listed below:

1. `weekly_demand` (already cleaned and aggregated to SKU-week using R1 \= `7 * AVG(units_sold)` over non-blank daily rows):  
     
   - `sku_id` (`TEXT`): uppercase, trimmed SKU identifier (e.g., `SKU001`).  
   - `week_no` (`INTEGER`): week index starting at 1 (Monday 2023-01-02).  
   - `week_start` (`TEXT`): ISO date `YYYY-MM-DD` of the Monday starting the week.  
   - `is_festive_week` (`INTEGER`): `1` if the week has a festival label, `0` if non-festive.  
   - `festival_label` (`TEXT` or `NULL`): festival name for festive weeks; `NULL` (blank in CSV) for non-festive weeks.  
   - `weekly_units` (`REAL`): R1 weekly unit demand (already adjusted for missing daily values).  
   - `price_inr` (`INTEGER`): fixed unit selling price in INR.

   

2. `sku_master`:  
     
   - `sku_id` (`TEXT`): uppercase, trimmed SKU identifier matching `weekly_demand.sku_id`.  
   - `sku_name` (`TEXT`): human-readable SKU name.  
   - `category` (`TEXT`): product category (6 categories: `Beverages`, `Diyas & Decor`, `Dry Fruits`, `Snacks`, `Staples`, `Sweets`).  
   - `launch_date` (`TEXT`): ISO date `YYYY-MM-DD` when the SKU launched.

### Constraints

- **Use only the columns listed** above; do not reference `raw_daily_sales`, `clean_daily_sales`, or any unlisted columns.  
- **No future data leakage**: filter strictly to `week_no <= {origin}` before computing any baselines or ratios. Nothing after `{origin}` may be used.  
- **Filter non-festive weeks with `is_festive_week = 0`**, never with `festival_label = ''` (blank CSV labels load as `NULL` in SQLite).  
- **R2 Baseline**: for each `(sku_id, week_no)` festive row `W <= {origin}`, compute `baseline_units` as the mean `weekly_units` across that same SKU's non-festive weeks (`is_festive_week = 0`) in the inclusive window `[W - 12, W - 1]`. Include a `(sku_id, W)` pair **only** if it has at least 4 non-festive weeks in `[W - 12, W - 1]` (cold-start SKUs with fewer than 4 qualifying weeks must be excluded).  
- **R3 Festive ratio**: for each qualifying festive `(sku_id, W)` row, compute `ratio = 1.0 * weekly_units / baseline_units` (guard against `baseline_units <= 0` or `NULL`).  
- **R4 Multiplier**: group qualifying R3 ratios by `(category, festival_label)` and compute `AVG(ratio)` as `multiplier` and `COUNT(*)` as `n_obs`. Do **not** aggregate to category totals before computing SKU-level ratios; average the SKU-level ratios directly.  
- **SQLite dialect**: use standard SQLite syntax (`1.0 *` for float division, explicit CTEs, no unsupported window-range syntax if avoidable).  
- **Do not hardcode festival week numbers**; select festive weeks using `is_festive_week = 1` and `festival_label IS NOT NULL`.  
- **List assumptions instead of guessing**: if any rule or edge case is ambiguous (for example, ties, zero baselines, or missing festival labels before `{origin}`), state your assumption explicitly below the query rather than silently inventing logic.

### Format

1. One complete, runnable SQLite SQL code block returning these exact columns ordered by `category, festival_label`:  
   - `category` (`TEXT`)  
   - `festival_label` (`TEXT`)  
   - `multiplier` (`REAL`, rounded to 4 decimals)  
   - `n_obs` (`INTEGER`)  
2. A short bulleted **Assumptions** section (at most 5 bullets).  
3. A short **Self-check query** suggestion showing how to verify that no week `> {origin}` or cold-start SKU (`n_base_weeks < 4`) entered the multiplier calculation.

## D3

- **Name**: Festive Uplift Multiplier SQL Generator (SQLite, No-Leakage)  
- **Use When**: Generating or reviewing a SQL query that computes historical category-by-festival uplift multipliers (or year-over-year festival uplift tables) from cleaned weekly retail demand data before forecasting or inventory planning.  
- **Inputs**:  
  - `{origin_week}`: integer week number cutoff (no rows with `week_no > {origin_week}` may be read)  
  - `{weekly_table}`: cleaned SKU-week table name (default: `weekly_demand`)  
  - `{sku_table}`: SKU dimension table name (default: `sku_master`)  
  - `{lookback_weeks}`: trailing weeks for baseline window (default: `12`)  
  - `{min_base_weeks}`: minimum non-festive weeks required for a SKU to qualify (default: `4`)  
  - `{target_festivals}`: `"ALL"` or comma-separated `festival_label` values (e.g., `'Diwali'`)  
- **Prompt**:  
    
  > Using only `{weekly_table}` (`sku_id TEXT`, `week_no INTEGER`, `week_start TEXT`, `is_festive_week INTEGER`, `festival_label TEXT/NULL`, `weekly_units REAL`, `price_inr INTEGER`) and `{sku_table}` (`sku_id TEXT`, `sku_name TEXT`, `category TEXT`, `launch_date TEXT`), write a SQLite CTE query that computes festive uplift multipliers up to `week_no <= {origin_week}` for `{target_festivals}`.  
  >   
  > Rules:  
  >   
  1. Do not use any raw daily table or unlisted columns.  
  2. Filter strictly to `week_no <= {origin_week}` before computing baselines or ratios.  
  3. Identify festive weeks with `is_festive_week = 1` and non-festive weeks with `is_festive_week = 0` (never `festival_label = ''`).  
  4. For each festive SKU-week `W`, compute `baseline_units` as the mean `weekly_units` of that SKU's non-festive weeks in `[W - {lookback_weeks}, W - 1]`. Exclude any SKU-week with fewer than `{min_base_weeks}` non-festive weeks or `baseline_units <= 0`.  
  5. Compute `ratio = 1.0 * weekly_units / baseline_units` per qualifying SKU-week, then average `ratio` by `(category, festival_label)`.  
  6. Return `category`, `festival_label`, `ROUND(AVG(ratio), 4) AS multiplier`, `COUNT(*) AS n_obs`, ordered by `category, festival_label`.  
  7. List assumptions instead of guessing, and include one SQL check verifying row eligibility and the week cutoff.  
- **Check Before Sending** *(one check for each D2 defect)*:  
  1. **Correct festival week verified against calendar**: Have I confirmed the exact `week_no` from `calendar` using `festival_label` (e.g., 2024 `Diwali` \= week 96, not week 95 `Diwali run-up`) instead of guessing or hardcoding a week number?  
  2. **Festive weeks excluded with `is_festive_week = 0`**: Does the baseline CTE explicitly filter `is_festive_week = 0` (not `festival_label = ''`, and not omitting the filter entirely)?  
  3. **Cleaned table and join integrity**: Does the query read the cleaned table (`weekly_demand` / `clean_daily_sales`) rather than `raw_daily_sales`, and does a `LEFT JOIN` check confirm 0 unmatched `sku_id` rows?  
  4. **Entry-error outliers removed**: Have daily values above the outlier threshold (`units_sold > 1000`, e.g., SKU012's 4,347-unit entry in week 91\) already been blanked before aggregation?  
  5. **Exact duplicates removed**: Have duplicate `(sale_date, sku_id, units_sold, selling_price)` rows been dropped upstream (all 50 raw duplicates removed) so no week is double-counted?  
  6. **Missing daily sales handled via R1, not raw `SUM`**: If aggregating from daily data, does the query use `7.0 * AVG(units_sold)` over non-blank days rather than `SUM(units_sold)` (which treats NULL days as zero)?  
  7. **Safe floating-point division**: Does the uplift ratio multiply the numerator by `1.0` (`1.0 * numerator / denominator`) and guard against division by zero?

  