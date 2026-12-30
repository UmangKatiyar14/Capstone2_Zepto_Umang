# C1, C2, C3

import os
import numpy as np
import pandas as pd
from forecast import load_tables, make_forecast


def ape(actual, forecast):
    return abs(actual - forecast) / actual * 100


def run_backtest(
    origins: tuple[int, ...] = (94, 113, 134),
    output_path: str = "outputs/backtest.csv",
) -> pd.DataFrame:
    weekly, sku_master, calendar = load_tables()
    actuals = weekly[
        ["sku_id", "week_no", "is_festive_week", "weekly_units"]
    ].rename(columns={"weekly_units": "actual_units"})
    categories = sku_master[["sku_id", "category"]]

    frames = []
    for origin in origins:
        fc = make_forecast(origin, 4, weekly, sku_master, calendar)
        fc.insert(0, "origin", origin)
        merged = fc.merge(actuals, on=["sku_id", "week_no"], how="left")
        merged = merged.merge(categories, on="sku_id", how="left")
        merged["no_uplift_units"] = merged["baseline_units"]
        merged["ape_model"] = [
            ape(a, f) for a, f in zip(merged["actual_units"], merged["forecast_units"])
        ]
        merged["ape_no_uplift"] = [
            ape(a, b) for a, b in zip(merged["actual_units"], merged["no_uplift_units"])
        ]
        merged["rel_error"] = (
            merged["actual_units"] - merged["forecast_units"]
        ) / merged["forecast_units"]
        frames.append(merged)

    bt = pd.concat(frames, ignore_index=True)
    bt["ape_model"] = bt["ape_model"].round(4)
    bt["ape_no_uplift"] = bt["ape_no_uplift"].round(4)
    bt["rel_error"] = bt["rel_error"].round(6)

    os.makedirs("outputs", exist_ok=True)
    bt.to_csv(output_path, index=False)
    print(f"Saved {output_path} with {len(bt)} rows")
    return bt


def print_accuracy_tables(bt: pd.DataFrame) -> None:
    print("\nC2: Overall MAPE (%)")
    print(
        f"  Model:     {bt['ape_model'].mean():.2f}%  (n={len(bt)})"
    )
    print(
        f"  No-uplift: {bt['ape_no_uplift'].mean():.2f}%  (n={len(bt)})"
    )

    print("\nC2: MAPE by week type (%)")
    by_fest = (
        bt.groupby("is_festive_week", as_index=False)
        .agg(
            n_rows=("ape_model", "count"),
            mape_model=("ape_model", "mean"),
            mape_no_uplift=("ape_no_uplift", "mean"),
        )
    )
    by_fest["week_type"] = by_fest["is_festive_week"].map(
        {0: "Non-festive", 1: "Festive"}
    )
    print(
        by_fest[["week_type", "n_rows", "mape_model", "mape_no_uplift"]]
        .round(2)
        .to_string(index=False)
    )

    print("\nC2: MAPE by category (%)")
    by_cat = (
        bt.groupby("category", as_index=False)
        .agg(
            n_rows=("ape_model", "count"),
            mape_model=("ape_model", "mean"),
            mape_no_uplift=("ape_no_uplift", "mean"),
        )
        .sort_values("mape_model", ascending=False)
    )
    by_cat["diff_pp"] = by_cat["mape_no_uplift"] - by_cat["mape_model"]
    print(by_cat.round(2).to_string(index=False))

    print("\nC2: MAPE by origin (%)")
    by_origin = (
        bt.groupby("origin", as_index=False)
        .agg(
            n_rows=("ape_model", "count"),
            festive_weeks=("is_festive_week", lambda s: int(s.sum() / 30)),
            mape_model=("ape_model", "mean"),
            mape_no_uplift=("ape_no_uplift", "mean"),
        )
    )
    print(by_origin.round(2).to_string(index=False))


def compute_and_apply_band(
    bt: pd.DataFrame, forecast_path: str = "outputs/forecast_next4w.csv"
) -> tuple[float, float]:
    e = bt["rel_error"].to_numpy(dtype=float)
    mu = float(np.mean(e))
    s = float(np.std(e, ddof=1))

    within_1s = float(np.mean((e >= mu - s) & (e <= mu + s)) * 100)
    within_2s = float(np.mean((e >= mu - 2 * s) & (e <= mu + 2 * s)) * 100)

    low_factor = 1.0 + mu - 1.96 * s
    high_factor = 1.0 + mu + 1.96 * s

    bt_lower = bt["forecast_units"] * low_factor
    bt_upper = bt["forecast_units"] * high_factor
    inside_band = float(
        np.mean((bt["actual_units"] >= bt_lower) & (bt["actual_units"] <= bt_upper))
        * 100
    )

    print("\nC3: Relative error e = (actual - forecast) / forecast")
    print(f"  Mean (mu):       {mu:.4f} ({mu * 100:.2f}%)")
    print(f"  Sample SD (s):   {s:.4f} ({s * 100:.2f}%)")
    print(f"  Band factors:    low={low_factor:.4f}, high={high_factor:.4f}")
    print(f"  Within mu +- 1s: {within_1s:.2f}% (empirical rule: 68%)")
    print(f"  Within mu +- 2s: {within_2s:.2f}% (empirical rule: 95%)")
    print(f"  Backtest actuals inside band: {inside_band:.2f}% ({int(np.sum((bt['actual_units'] >= bt_lower) & (bt['actual_units'] <= bt_upper)))}/{len(bt)})")

    fc = pd.read_csv(forecast_path)
    fc["lower_units"] = (fc["forecast_units"] * low_factor).round(2)
    fc["upper_units"] = (fc["forecast_units"] * high_factor).round(2)
    fc.to_csv(forecast_path, index=False)

    lower_inr = (fc["lower_units"] * fc["price_inr"]).sum()
    upper_inr = (fc["upper_units"] * fc["price_inr"]).sum()
    point_inr = fc["value_inr"].sum()
    print(f"\nUpdated {forecast_path} with lower_units and upper_units")
    print(
        f"  4-week cluster units: {fc['forecast_units'].sum():,.2f} "
        f"(band: {fc['lower_units'].sum():,.2f} to {fc['upper_units'].sum():,.2f})"
    )
    print(
        f"  4-week cluster INR:   INR {point_inr:,.2f} "
        f"(band: INR {lower_inr:,.2f} to INR {upper_inr:,.2f})"
    )
    return mu, s


def main() -> None:
    bt = run_backtest()
    print_accuracy_tables(bt)
    compute_and_apply_band(bt)


if __name__ == "__main__":
    main()
