# B1, B2, E3

import os
import numpy as np
import pandas as pd


def load_tables(
    weekly_path: str = "data/weekly_demand.csv",
    sku_path: str = "data/sku_master.csv",
    calendar_path: str = "data/calendar.csv",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    weekly = pd.read_csv(weekly_path)
    weekly["festival_label"] = weekly["festival_label"].fillna("").astype(str)
    sku_master = pd.read_csv(sku_path)
    calendar = pd.read_csv(calendar_path)
    calendar["festival_label"] = calendar["festival_label"].fillna("").astype(str)
    return weekly, sku_master, calendar


def baseline(
    sku_id: str,
    week_no: int,
    weekly_df: pd.DataFrame,
    min_weeks: int = 4,
    lookback: int = 12,
) -> float | None:
    window = weekly_df[
        (weekly_df["sku_id"] == sku_id)
        & (weekly_df["week_no"] >= week_no - lookback)
        & (weekly_df["week_no"] <= week_no - 1)
        & (weekly_df["is_festive_week"] == 0)
    ]["weekly_units"].dropna()
    if len(window) < min_weeks:
        return None
    return float(window.mean())


def festive_multipliers(
    origin: int,
    weekly_df: pd.DataFrame | None = None,
    sku_master_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    if weekly_df is None or sku_master_df is None:
        weekly_df, sku_master_df, _ = load_tables()

    hist = weekly_df[weekly_df["week_no"] <= origin].merge(
        sku_master_df[["sku_id", "category"]], on="sku_id", how="inner"
    )
    festive_rows = hist[hist["is_festive_week"] == 1].copy()

    ratios = []
    for row in festive_rows.itertuples(index=False):
        b = baseline(row.sku_id, int(row.week_no), hist)
        if b is None or b <= 0:
            continue
        ratios.append(
            {
                "category": row.category,
                "festival_label": row.festival_label,
                "sku_id": row.sku_id,
                "week_no": int(row.week_no),
                "ratio": float(row.weekly_units) / b,
            }
        )

    ratios_df = pd.DataFrame(ratios)
    if ratios_df.empty:
        return pd.DataFrame(
            columns=["category", "festival_label", "multiplier", "n_obs"]
        )

    mult_df = (
        ratios_df.groupby(["category", "festival_label"], as_index=False)
        .agg(multiplier=("ratio", "mean"), n_obs=("ratio", "count"))
        .sort_values(["category", "festival_label"])
        .reset_index(drop=True)
    )
    return mult_df


def make_forecast(
    origin: int,
    horizon: int = 4,
    weekly_df: pd.DataFrame | None = None,
    sku_master_df: pd.DataFrame | None = None,
    calendar_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    
    if weekly_df is None or sku_master_df is None or calendar_df is None:
        weekly_df, sku_master_df, calendar_df = load_tables()

    hist = weekly_df[weekly_df["week_no"] <= origin].copy()
    mult_df = festive_multipliers(origin, hist, sku_master_df)
    mult_lookup = {
        (r.category, r.festival_label): float(r.multiplier)
        for r in mult_df.itertuples(index=False)
    }

    cal_weeks = (
        calendar_df[
            (calendar_df["week_no"] >= origin + 1)
            & (calendar_df["week_no"] <= origin + horizon)
        ][["week_no", "week_start", "is_festive_week", "festival_label"]]
        .drop_duplicates()
        .sort_values("week_no")
    )

    latest_price = (
        hist.sort_values("week_no").groupby("sku_id")["price_inr"].last().to_dict()
    )

    records = []
    for sku in sku_master_df.sort_values("sku_id").itertuples(index=False):
        b = baseline(sku.sku_id, origin + 1, hist)
        if b is None:
            continue
        price = int(latest_price[sku.sku_id])
        for wk in cal_weeks.itertuples(index=False):
            label = wk.festival_label if wk.is_festive_week == 1 else ""
            m = mult_lookup.get((sku.category, label), 1.0) if label else 1.0
            f_units = b * m
            val_inr = f_units * price
            records.append(
                {
                    "sku_id": sku.sku_id,
                    "week_no": int(wk.week_no),
                    "week_start": wk.week_start,
                    "festival_label": label,
                    "baseline_units": round(b, 2),
                    "multiplier": round(m, 4),
                    "forecast_units": round(f_units, 2),
                    "price_inr": price,
                    "value_inr": round(val_inr, 2),
                }
            )

    return pd.DataFrame(records)


def make_cold_start_forecast(
    origin: int = 144,
    horizon: int = 4,
    weekly_df: pd.DataFrame | None = None,
    sku_master_df: pd.DataFrame | None = None,
    calendar_df: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
  
    if weekly_df is None or sku_master_df is None or calendar_df is None:
        weekly_df, sku_master_df, calendar_df = load_tables()

    hist = weekly_df[weekly_df["week_no"] <= origin].copy()
    mult_df = festive_multipliers(origin, hist, sku_master_df)
    mult_lookup = {
        (r.category, r.festival_label): float(r.multiplier)
        for r in mult_df.itertuples(index=False)
    }

    cal_weeks = (
        calendar_df[
            (calendar_df["week_no"] >= origin + 1)
            & (calendar_df["week_no"] <= origin + horizon)
        ][["week_no", "week_start", "is_festive_week", "festival_label"]]
        .drop_duplicates()
        .sort_values("week_no")
    )

    cold_skus = []
    for sku in sku_master_df.sort_values("sku_id").itertuples(index=False):
        if baseline(sku.sku_id, origin + 1, hist) is None:
            cold_skus.append(sku)

    fc_rows = []
    check_rows = []
    ci_rows = []
    for sku in cold_skus:
        nf_vals = hist[
            (hist["sku_id"] == sku.sku_id)
            & (hist["week_no"] >= origin - 11)
            & (hist["week_no"] <= origin)
            & (hist["is_festive_week"] == 0)
        ]["weekly_units"].dropna()
        n_w = int(len(nf_vals))
        b = float(nf_vals.mean())
        sd = float(nf_vals.std(ddof=1)) if n_w > 1 else 0.0
        half_w_z = 1.96 * (sd / np.sqrt(n_w)) if n_w > 0 else 0.0
        half_w_t = 12.71 * (sd / np.sqrt(n_w)) if n_w == 2 else np.nan
        price = int(hist[hist["sku_id"] == sku.sku_id]["price_inr"].iloc[-1])

        ci_rows.append(
            {
                "sku_id": sku.sku_id,
                "sku_name": sku.sku_name,
                "category": sku.category,
                "n_weeks": n_w,
                "baseline_units": round(b, 2),
                "sample_sd": round(sd, 2),
                "z_lower": round(b - half_w_z, 2),
                "z_upper": round(b + half_w_z, 2),
                "z_half_width": round(half_w_z, 2),
                "t_lower": round(b - half_w_t, 2) if n_w == 2 else np.nan,
                "t_upper": round(b + half_w_t, 2) if n_w == 2 else np.nan,
                "t_half_width": round(half_w_t, 2) if n_w == 2 else np.nan,
            }
        )

        for wk in cal_weeks.itertuples(index=False):
            label = wk.festival_label if wk.is_festive_week == 1 else ""
            m = mult_lookup.get((sku.category, label), 1.0) if label else 1.0
            f_units = b * m
            fc_rows.append(
                {
                    "sku_id": sku.sku_id,
                    "week_no": int(wk.week_no),
                    "festival_label": label,
                    "n_weeks": n_w,
                    "baseline_units": round(b, 2),
                    "multiplier": round(m, 4),
                    "forecast_units": round(f_units, 2),
                    "price_inr": price,
                    "value_inr": round(f_units * price, 2),
                }
            )

       
        nav_rows = hist[
            (hist["sku_id"] == sku.sku_id) & (hist["week_no"].isin([143, 144]))
        ].sort_values("week_no")
        for nr in nav_rows.itertuples(index=False):
            m_nav = mult_lookup.get((sku.category, nr.festival_label), 1.0)
            pred = b * m_nav
            actual = float(nr.weekly_units)
            ape_val = abs(actual - pred) / actual * 100
            check_rows.append(
                {
                    "sku_id": sku.sku_id,
                    "category": sku.category,
                    "week_no": int(nr.week_no),
                    "festival_label": nr.festival_label,
                    "actual_units": round(actual, 2),
                    "baseline_units": round(b, 2),
                    "multiplier": round(m_nav, 4),
                    "predicted_units": round(pred, 2),
                    "ape_pct": round(ape_val, 2),
                }
            )

    return pd.DataFrame(fc_rows), pd.DataFrame(check_rows), pd.DataFrame(ci_rows)


def main() -> None:
    os.makedirs("outputs", exist_ok=True)
    weekly, sku_master, calendar = load_tables()

    origin = 144
    fc = make_forecast(origin, 4, weekly, sku_master, calendar)
    fc_path = "outputs/forecast_next4w.csv"
    fc.to_csv(fc_path, index=False)

    qualifying = set(fc["sku_id"].unique())
    excluded = sorted(set(sku_master["sku_id"].unique()) - qualifying)

    print(f"Saved {fc_path} with {len(fc)} rows ({len(qualifying)} SKUs x 4 weeks)")
    print(f"Cold-start SKUs excluded ({len(excluded)}): {', '.join(excluded)}")

    print("\nB2: Cluster forecast by week (30 qualifying SKUs)")
    weekly_summary = (
        fc.groupby(["week_no", "week_start", "festival_label"], as_index=False)
        .agg(total_units=("forecast_units", "sum"), total_inr=("value_inr", "sum"))
        .sort_values("week_no")
    )
    print(weekly_summary.to_string(index=False))
    print(
        f"4-week cluster total: {weekly_summary['total_units'].sum():,.2f} units, "
        f"INR {weekly_summary['total_inr'].sum():,.2f}"
    )

    print("\nR4: Festive multipliers at origin 144 (Diwali run-up, Diwali, Post-Diwali, Navratri)")
    mults = festive_multipliers(origin, weekly, sku_master)
    print(
        mults[
            mults["festival_label"].isin(
                ["Diwali run-up", "Diwali", "Post-Diwali", "Navratri"]
            )
        ].to_string(index=False)
    )

    cold_fc, cold_check, cold_ci = make_cold_start_forecast(
        origin, 4, weekly, sku_master, calendar
    )
    cold_path = "outputs/forecast_cold_start.csv"
    cold_fc.to_csv(cold_path, index=False)
    print(f"\nSaved {cold_path} with {len(cold_fc)} rows")
    print(
        f"Cold-start 4-week total: {cold_fc['forecast_units'].sum():,.2f} units, "
        f"INR {cold_fc['value_inr'].sum():,.2f}"
    )
    print("\nE3(c): Cold-start Navratri reality check (weeks 143-144)")
    print(cold_check.to_string(index=False))
    print(f"Mean Navratri APE (cold-start): {cold_check['ape_pct'].mean():.2f}%")
    print("\nE3(d): Cold-start baseline intervals (z=1.96 vs t=12.71 for n=2)")
    print(cold_ci.to_string(index=False))


if __name__ == "__main__":
    main()
