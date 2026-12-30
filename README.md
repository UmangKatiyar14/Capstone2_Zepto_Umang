# Capstone2_Zepto_Umang
# Zepto Mumbai Dark-Store Cluster — Diwali Demand Forecast

## Repository Layout

- `generate_data.py`, `run_sql.py` — supplied scripts, unchanged  
- `clean_data.py` — A1 data cleaning pipeline  
- `forecast.py` — B1/B2 forecast functions (`baseline`, `festive_multipliers`, `make_forecast`) and E3 cold-start outputs  
- `backtest.py` — C1–C3 historical backtest and accuracy band  
- `sql/01_weekly_demand.sql` — A2 weekly aggregation (R1)  
- `sql/02_rank_forecast.sql` — B3 top-3 SKUs per category by 4-week INR value  
- `sql/03_cold_start.sql` — E3(a) cold-start SKU identification  
- `data/`, `outputs/` — generated and produced CSVs  
- `ai/prompt_library.md` — D1 structured prompt and D3 reusable library entry  
- `ai/draft_audit.md` — D2 audit of AI-generated SQL draft  
- `docs/decision_memo.md` — E1 category lead decision memo (max 300 words)  
- `AI_LOG.md` — E4 AI tool log and analysis limits

## E5

Run from the repository root in this exact order to reproduce every CSV and metric:

```sh
python generate_data.py
python clean_data.py
python run_sql.py sql/01_weekly_demand.sql data/weekly_demand.csv
python forecast.py
python backtest.py
python run_sql.py sql/02_rank_forecast.sql
python run_sql.py sql/03_cold_start.sql
```

## A3

Cleaning rules applied in order to `data/raw_daily_sales.csv` by `clean_data.py`:

| Step | Rule | Rows Affected | Before \-\> After | Proof Check |
| :---- | :---- | :---- | :---- | :---- |
| 1 | Drop exact duplicate rows | 50 dropped | 30,374 \-\> 30,324 rows (96 \-\> 96 SKUs) | `clean.duplicated().sum() == 0` |
| 2 | Strip spaces from `sku_id` and uppercase | 2,143 modified (1,196 lowercase, 947 trailing space) | 30,324 \-\> 30,324 rows (96 \-\> 33 SKUs) | `clean.sku_id.nunique() == 33`; exact set match to `sku_master` |
| 3 | Parse `selling_price` text to integer `price_inr` (`regex=True`) | 24,188 stripped (6,167 `"Rs. "`, 18,021 `"₹"`, 6,136 plain digits) | `object` \-\> `int64` (`INR 85` to `INR 1,070`) | 0 NULLs; max 1 distinct price per SKU |
| 4 | Set `units_sold > 1000` to blank (entry error) | 12 blanked (range 2,015 to 8,294) | max 8,294 \-\> 384 units; 242 \-\> 254 blanks | `(clean.units_sold > 1000).sum() == 0` |
| 5 | Preserve all remaining blank `units_sold` (do not fill with 0\) | 242 pre-existing \+ 12 rule-4 \= 254 blanks preserved | 254 blanks remain NULL | `clean.units_sold.isna().sum() == 254`; 0 weeks all-NULL |

## B2

Excluded cold-start SKUs (fewer than 4 non-festive weeks in weeks 133–144): **SKU031, SKU032, SKU033**. Saved `outputs/forecast_next4w.csv` (**120 rows**: 30 SKUs x 4 weeks).

| week\_no | week\_start | festival\_label | total\_units | total\_inr (INR) |
| ----: | :---- | :---- | ----: | ----: |
| 145 | 2025-10-06 | *(none)* | 17,603.72 | 6,908,890.53 |
| 146 | 2025-10-13 | Diwali run-up | 23,751.00 | 9,592,994.62 |
| 147 | 2025-10-20 | Diwali | 29,851.66 | 12,222,899.37 |
| 148 | 2025-10-27 | Post-Diwali | 16,500.83 | 6,245,978.75 |
| **Total** |  |  | **87,707.21** | **34,970,763.27** |

## B3

```
     category  rank_in_category sku_id             sku_name  units_4w  value_inr_4w  category_value_inr  share_of_category_pct
    Beverages                 1 SKU025   Rose Sharbat 750ml   3881.55    1009204.84          3307173.47                  30.52
    Beverages                 2 SKU024  Coconut Water 200ml   2607.24     860388.74          3307173.47                  26.02
    Beverages                 3 SKU022   Filter Coffee 250g   4907.62     760680.77          3307173.47                  23.00
Diyas & Decor                 1 SKU012   Rangoli Colour Set   2230.56    1070670.32          2884140.83                  37.12
Diyas & Decor                 2 SKU011 Clay Diya Pack of 12   1641.46     878182.87          2884140.83                  30.45
Diyas & Decor                 3 SKU015  Torana Door Hanging   1617.23     363876.34          2884140.83                  12.62
   Dry Fruits                 1 SKU006         Almonds 500g   1811.93    1938768.08          7915191.35                  24.49
   Dry Fruits                 2 SKU007         Cashews 500g   1830.24    1894293.34          7915191.35                  23.93
   Dry Fruits                 3 SKU008         Raisins 500g   1749.08    1609152.36          7915191.35                  20.33
       Snacks                 1 SKU016     Namkeen Mix 400g   6053.98    1119986.19          3056078.66                  36.65
       Snacks                 2 SKU020  Masala Peanuts 200g   3286.56     591581.14          3056078.66                  19.36
       Snacks                 3 SKU018          Chakli 250g   4530.72     475725.02          3056078.66                  15.57
      Staples                 1 SKU029            Sugar 1kg   5475.38    3449487.32         12136581.12                  28.42
      Staples                 2 SKU026     Sunflower Oil 1L   3447.43    2982037.91         12136581.12                  24.57
      Staples                 3 SKU030           Ghee 500ml   4818.30    2794611.32         12136581.12                  23.03
       Sweets                 1 SKU005     Rasgulla Tin 1kg   2344.56    1582578.83          5671597.84                  27.90
       Sweets                 2 SKU004 Motichoor Ladoo 500g   2830.26    1273620.09          5671597.84                  22.46
       Sweets                 3 SKU002      Soan Papdi 500g   1520.09    1254076.06          5671597.84                  22.11
```

## C2

### Overall MAPE

| Model | No-uplift Baseline | n |
| ----: | ----: | ----: |
| **8.81%** | **16.22%** | 360 |

*Overall, applying category festive multipliers nearly halves forecast error compared with the no-uplift baseline (8.81% vs 16.22%).*

### Festive vs Non-festive MAPE

| Week Type | n | Model MAPE | No-uplift MAPE |
| :---- | ----: | ----: | ----: |
| Non-festive | 210 | 7.69% | 7.69% |
| Festive | 150 | 10.39% | 28.17% |

*Non-festive errors are identical because the multiplier is 1.0, while on festive weeks the model cuts error by 17.78 percentage points relative to no-uplift.*

### MAPE by Category

| Category | n | Model MAPE | No-uplift MAPE | Reduction (pp) |
| :---- | ----: | ----: | ----: | ----: |
| Dry Fruits | 60 | 10.10% | 18.59% | 8.50 |
| Diyas & Decor | 60 | 10.07% | 20.11% | 10.04 |
| Snacks | 60 | 8.70% | 16.27% | 7.57 |
| Staples | 60 | 8.17% | 9.21% | 1.04 |
| Beverages | 60 | 7.93% | 11.05% | 3.13 |
| Sweets | 60 | 7.92% | 22.10% | 14.18 |

*Every category improves over its no-uplift benchmark, with the largest reductions in Sweets (14.18 pp) and Diyas & Decor (10.04 pp) where Diwali swings are sharpest.*

## C3

- **Mean (`mu`)**: `0.0192` (`+1.92%` — slight under-forecast bias)  
- **Sample SD (`s`, `ddof=1`)**: `0.1115` (`11.15%`)  
- **Band factors**: lower \= `1 + mu - 1.96 * s = 0.8007`, upper \= `1 + mu + 1.96 * s = 1.2377`  
- **Empirical rule check**:  
  - Within `mu +- 1s`: **66.94%** (expected \~68%)  
  - Within `mu +- 2s`: **96.94%** (expected \~95%)  
- **Backtest actuals inside band**: **96.67% (348/360)**  
- **4-week cluster band (`outputs/forecast_next4w.csv`)**: **70,224.73 to 108,557.99 units** (**INR 28,000,121.70 to INR 43,284,431.05**)

*Verdict:* The relative errors closely follow a bell curve around `+1.92%`, so the `0.8007x` to `1.2377x` band is well calibrated for 95% coverage on core SKUs, though it omits rare regime shifts.

## E2

**What and when:** Weekly unit and INR demand forecasts for 30 core SKUs in one Mumbai dark-store cluster over weeks 145 to 148 (6 Oct to 2 Nov 2025), including Diwali week 147\.

**Data and period:** Synthetic daily sales from `generate_data.py` spanning 144 whole weeks (Monday 2 Jan 2023 to Sunday 5 Oct 2025), cleaned in `clean_data.py` and aggregated via R1 (`7 * AVG(units_sold)`).

**Method:**

1. Clean raw sales: drop 50 duplicates, normalize `sku_id`, parse `price_inr`, blank 12 entries \>1,000, keep 242 other blanks NULL.  
2. Aggregate each SKU-week using `weekly_units = 7 * AVG(non-blank daily units_sold)`.  
3. Compute each SKU's baseline (R2) as the mean of non-festive weeks in `[W-12, W-1]`, requiring at least 4 weeks.  
4. For each festive week `<= origin`, compute ratio `weekly_units / baseline` (R3) and average by `(category, festival_label)` (R4).  
5. Multiply week `O+1` baseline by each forecast week's multiplier (or 1.0 if non-festive) to get units and INR (R5).

**Accuracy bounds (C2 and C3):** Across origins 94, 113, and 134 (360 rows), overall MAPE is 8.81% vs 16.22% no-uplift (7.69% non-festive; 10.39% vs 28.17% festive). Relative error has mean `+1.92%`, sample SD `11.15%`, 66.94% within 1 SD, 96.94% within 2 SD, and 96.67% (348/360) of actuals inside the `0.8007x`–`1.2377x` band.

**Drift risks and re-fit triggers:**

- *Error drift:* latest 4-week mean APE exceeds 1.5x backtest MAPE (`>13.2%`).  
- *Bias drift:* rolling 4-week mean relative error `|mu|` exceeds `8%` (e.g., demand trend shifts faster than the 12-week baseline).  
- *Festival mix shift:* realized festive ratio for any category diverges by more than `20%` from its stored R4 multiplier.

**Limitations:**

- All data is synthetic, not live Zepto transactions; promotions, stockouts, and weather are omitted.  
- Each festival has only 2 or 3 historical occurrences (Diwali has only 2 prior years before origin 144).  
- Baseline uses a flat trailing average and lags upward demand trend (visible in the `+1.92%` bias), and excludes 3 cold-start SKUs.

## E3

### E3(a): SQL Identification (`sql/03_cold_start.sql`)

```
sku_id                sku_name      category launch_date  non_festive_weeks
SKU031 Dark Chocolate Gift Box        Sweets  2025-09-08                  2
SKU032   Sugar-Free Mithai Box        Sweets  2025-09-08                  2
SKU033       Eco Clay Diya Set Diyas & Decor  2025-09-08                  2
```

### E3(b): Cold-Start Forecast (`outputs/forecast_cold_start.csv`, 12 rows)

4-week total across SKU031–SKU033: **8,747.68 units**, **INR 4,043,766.29** (kept separate from the 30 core SKUs).

- SKU031 (`Dark Chocolate Gift Box`, Sweets): 3,549.78 units, INR 2,218,610.73  
- SKU032 (`Sugar-Free Mithai Box`, Sweets): 2,927.26 units, INR 1,405,086.36  
- SKU033 (`Eco Clay Diya Set`, Diyas & Decor): 2,270.64 units, INR 420,069.20

### E3(c): Navratri Reality Check (Weeks 143 and 144\)

| sku\_id | category | week\_no | actual\_units | baseline\_units | multiplier | predicted\_units | ape\_pct |
| :---- | :---- | ----: | ----: | ----: | ----: | ----: | ----: |
| SKU031 | Sweets | 143 | 886.0 | 613.0 | 1.2476 | 764.78 | 13.68% |
| SKU031 | Sweets | 144 | 718.0 | 613.0 | 1.2476 | 764.78 | 6.51% |
| SKU032 | Sweets | 143 | 804.0 | 505.5 | 1.2476 | 630.66 | 21.56% |
| SKU032 | Sweets | 144 | 791.0 | 505.5 | 1.2476 | 630.66 | 20.27% |
| SKU033 | Diyas & Decor | 143 | 409.0 | 304.5 | 1.1080 | 337.40 | 17.51% |
| SKU033 | Diyas & Decor | 144 | 370.0 | 304.5 | 1.1080 | 337.40 | 8.81% |

Mean Navratri APE \= **14.72%**. *Note:* Although SKU031–SKU033 themselves were excluded from R4, the category Navratri multipliers already include weeks 143 and 144 for the 30 main SKUs, so this check is partially in-sample and therefore slightly optimistic rather than a pure out-of-time test.

### E3(d): Baseline Intervals (`baseline +- 1.96 * SD / sqrt(n)`, sample SD `n - 1`)

| sku\_id | n\_weeks | baseline\_units | sample\_sd | z=1.96 interval (low to high) | t=12.71 interval (low to high) |
| :---- | ----: | ----: | ----: | :---- | :---- |
| SKU031 | 2 | 613.0 | 59.40 | 530.68 to 695.32 | 79.18 to 1,146.82 |
| SKU032 | 2 | 505.5 | 84.15 | 388.88 to 622.12 | \-250.74 to 1,261.74 |
| SKU033 | 2 | 304.5 | 43.13 | 244.72 to 364.28 | \-83.15 to 692.16 |

**Trust note:** Treat these three cold-start forecasts as rough trial guides, far less reliable than the 30 core SKUs backed by 144 weeks of history and a 360-row backtest. Each baseline relies on a sample size of only n \= 2 non-festive weeks with no prior Diwali history, and the Navratri check already uses multipliers containing weeks 143–144. With n \= 2, a t-multiplier (12.71 rather than 1.96) makes each interval about 6.5 times wider, so these intervals are optimistic.

## Pasted Script Output (Verification Run)

```
30374 raw rows written
Initial raw: rows=30,374, distinct_sku_id=96
Rule 1 (drop exact duplicates): dropped 50 rows
After Rule 1: rows=30,324, distinct_sku_id=96
Rule 2 (strip & uppercase sku_id): modified 2,143 rows
After Rule 2: rows=30,324, distinct_sku_id=33
Rule 3 (parse selling_price -> price_inr): stripped non-digits from 24,188 rows
After Rule 3: rows=30,324, distinct_sku_id=33
Rule 4 (units_sold > 1000 -> blank): blanked 12 rows
After Rule 4: rows=30,324, distinct_sku_id=33
Rule 5 (preserve blanks): 242 pre-existing blanks + 12 rule-4 blanks = 254 total blank units_sold
After Rule 5: rows=30,324, distinct_sku_id=33
Saved data/clean_daily_sales.csv with 30,324 rows

Saved outputs/forecast_next4w.csv with 120 rows (30 SKUs x 4 weeks)
Cold-start SKUs excluded (3): SKU031, SKU032, SKU033
4-week cluster total: 87,707.21 units, INR 34,970,763.27
Saved outputs/forecast_cold_start.csv with 12 rows
Cold-start 4-week total: 8,747.68 units, INR 4,043,766.29
Mean Navratri APE (cold-start): 14.72%

Saved outputs/backtest.csv with 360 rows
Model MAPE: 8.81%  |  No-uplift MAPE: 16.22%
Non-festive (n=210): 7.69% vs 7.69%  |  Festive (n=150): 10.39% vs 28.17%
Relative error mu=0.0192 (1.92%), s=0.1115 (11.15%)
Band factors: low=0.8007, high=1.2377
Within mu +- 1s: 66.94% | Within mu +- 2s: 96.94%
Backtest actuals inside band: 96.67% (348/360)
4-week cluster units: 87,707.21 (band: 70,224.73 to 108,557.99)
4-week cluster INR:   INR 34,970,763.27 (band: INR 28,000,121.70 to INR 43,284,431.05)
```

