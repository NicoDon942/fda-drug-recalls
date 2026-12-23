"""Build the gold layer: classify recall causes and load the result into BigQuery.

Input:  processed (silver) Parquet file in the bucket
Output: BigQuery table `recalls_classified` (one row per recalled product)
"""

from pathlib import Path

import pandas as pd

from src.classify import classify
from src.clean import DATE_COLUMNS
from src.gcp import download_file, load_parquet_to_bigquery, upload_file

SILVER_BLOB = "processed/drug_enforcement_clean.parquet"
SILVER_LOCAL = Path("data/processed/drug_enforcement_clean.parquet")
GOLD_BLOB = "gold/recalls_classified.parquet"
GOLD_LOCAL = Path("data/gold/recalls_classified.parquet")


def load_silver():
    """Download the processed (silver) file from the bucket and load it."""
    SILVER_LOCAL.parent.mkdir(parents=True, exist_ok=True)
    download_file(SILVER_BLOB, SILVER_LOCAL)
    return pd.read_parquet(SILVER_LOCAL)


def to_gold(df):
    """Classify recall causes, convert dates to DATE and add the load timestamp."""
    df = classify(df)
    for col in DATE_COLUMNS:
        df[col] = df[col].dt.date  # loaded as DATE (not TIMESTAMP) in BigQuery
    df["loaded_at"] = pd.Timestamp.now(tz="UTC")
    return df


def save_gold(df, path):
    """Save the gold DataFrame to a Parquet file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def main():
    df = load_silver()
    gold = to_gold(df)
    save_gold(gold, GOLD_LOCAL)
    upload_file(GOLD_LOCAL, GOLD_BLOB)
    load_parquet_to_bigquery(GOLD_BLOB, "recalls_classified")
    print(
        f"{len(gold)} rows classified into {gold['cause_family'].nunique()} cause families"
    )


if __name__ == "__main__":
    main()
