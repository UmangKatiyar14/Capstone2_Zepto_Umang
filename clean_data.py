# A1

import pandas as pd


def print_stage(label: str, df: pd.DataFrame) -> None:
    """Print row count and distinct sku_id count for a cleaning stage."""
    print(f"{label}: rows={len(df):,}, distinct_sku_id={df['sku_id'].nunique()}")


def clean_daily_sales(
    input_path: str = "data/raw_daily_sales.csv",
    output_path: str = "data/clean_daily_sales.csv",
) -> pd.DataFrame:
    """Apply A1 cleaning rules in order and save the cleaned daily CSV."""
    df = pd.read_csv(input_path)
    print_stage("Initial raw", df)

    # Drop exact duplicate rows
    before = len(df)
    df = df.drop_duplicates().copy()
    print(f"Rule 1 (drop exact duplicates): dropped {before - len(df)} rows")
    print_stage("After Rule 1", df)

    # Strip spaces from sku_id and make it uppercase
    sku_changed = int((df["sku_id"] != df["sku_id"].str.strip().str.upper()).sum())
    df["sku_id"] = df["sku_id"].str.strip().str.upper()
    print(f"Rule 2 (strip & uppercase sku_id): modified {sku_changed:,} rows")
    print_stage("After Rule 2", df)

    # Convert selling_price text to whole-number column price_inr
    cleaned_price = (
        df["selling_price"]
        .astype(str)
        .str.replace(r"[^0-9]", "", regex=True)
    )
    price_text_rows = int((df["selling_price"].astype(str) != cleaned_price).sum())
    df["price_inr"] = cleaned_price.astype(int)
    print(f"Rule 3 (parse selling_price -> price_inr): stripped non-digits from {price_text_rows:,} rows")
    print_stage("After Rule 3", df)

    # Set units_sold above 1,000 to blank (entry error)
    df["units_sold"] = pd.to_numeric(df["units_sold"], errors="coerce")
    over_1000_mask = df["units_sold"] > 1000
    over_1000_count = int(over_1000_mask.sum())
    blanks_before = int(df["units_sold"].isna().sum())
    df.loc[over_1000_mask, "units_sold"] = pd.NA
    print(f"Rule 4 (units_sold > 1000 -> blank): blanked {over_1000_count} rows")
    print_stage("After Rule 4", df)

    # Keep every other blank units_sold as blank (do not fill with 0)
    blanks_after = int(df["units_sold"].isna().sum())
    print(
        f"Rule 5 (preserve blanks): {blanks_before} pre-existing blanks + "
        f"{over_1000_count} rule-4 blanks = {blanks_after} total blank units_sold"
    )
    print_stage("After Rule 5", df)

    out = df[["sale_date", "sku_id", "units_sold", "price_inr"]].copy()
    out.to_csv(output_path, index=False)
    print(f"Saved {output_path} with {len(out):,} rows")
    return out


if __name__ == "__main__":
    clean_daily_sales()
