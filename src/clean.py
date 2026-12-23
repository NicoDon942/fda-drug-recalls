"""Cleaning functions for the openFDA drug enforcement data."""

import json
from pathlib import Path

import pandas as pd

from src.gcp import load_parquet_to_bigquery, upload_file

MISSING_VALUES = ["", "N/A"]

UNUSED_COLUMNS = ["more_code_info", "address_1", "address_2", "postal_code"]

DATE_COLUMNS = [
    "recall_initiation_date",
    "center_classification_date",
    "termination_date",
    "report_date",
]

LEGAL_SUFFIXES = [
    "inc",
    "incorporated",
    "llc",
    "ltd",
    "limited",
    "corp",
    "corporation",
    "co",
    "company",
    "plc",
    "lp",
    "llp",
    "gmbh",
    "ag",
    "sa",
]

PROCESSED_PATH = Path("data/processed/drug_enforcement_clean.parquet")


def load_raw(path):
    """Load the raw JSON file and return the records as a DataFrame and the source update date."""
    with Path(path).open(encoding="utf-8") as f:
        raw = json.load(f)
    return pd.DataFrame(raw["results"]), raw["last_updated"]


def standardise_missing(df):
    """Replace disguised missing values ("" and "N/A") with real missing values."""
    df = df.copy()
    text_columns = df.columns.drop("openfda")
    df[text_columns] = df[text_columns].replace(MISSING_VALUES, pd.NA)
    return df


def drop_unused_columns(df):
    """Drop columns that are not used in the analysis."""
    return df.drop(columns=UNUSED_COLUMNS)


def convert_dates(df):
    """Convert date columns from text (YYYYMMDD) to datetime."""
    df = df.copy()
    for col in DATE_COLUMNS:
        df[col] = pd.to_datetime(df[col], format="%Y%m%d", errors="coerce")
    return df


def normalise_reason(reasons):
    """Normalise reason_for_recall text: lowercase, single spaces, no trailing period."""
    return (
        reasons.str.lower()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.rstrip(".")
    )


def normalise_firm(names):
    """Normalise firm names: lowercase, no punctuation, no legal suffix at the end."""
    suffix_pattern = r"(?:\s+(?:" + "|".join(LEGAL_SUFFIXES) + r"))+$"
    return (
        names.str.lower()
        .str.replace(
            r"[^\w\s&]", " ", regex=True
        )  # punctuation -> space (keep &)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.replace(
            suffix_pattern, "", regex=True
        )  # remove legal suffixes at the end
    )


def normalise_text(df):
    """Add normalised versions of reason_for_recall and recalling_firm."""
    df = df.copy()
    df["reason_norm"] = normalise_reason(df["reason_for_recall"])
    df["firm_norm"] = normalise_firm(df["recalling_firm"])
    return df


def clean(df):
    """Apply all cleaning steps in order."""
    df = standardise_missing(df)
    df = drop_unused_columns(df)
    df = convert_dates(df)
    df = normalise_text(df)
    return df


def save_processed(df, path):
    """Save the cleaned DataFrame to a Parquet file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.drop(columns="openfda").to_parquet(path, index=False)


def main():
    df_raw, last_updated = load_raw("data/raw/drug_enforcement_raw.json")
    df = clean(df_raw)
    df["source_last_updated"] = pd.to_datetime(last_updated).date()
    save_processed(df, PROCESSED_PATH)
    print(
        f"{len(df)} rows saved to {PROCESSED_PATH} (source last_updated: {last_updated})"
    )
    # Upload the processed file to the bucket and load it into BigQuery (silver layer)
    blob_name = "processed/drug_enforcement_clean.parquet"
    upload_file(PROCESSED_PATH, blob_name)
    load_parquet_to_bigquery(blob_name, "recalls")


if __name__ == "__main__":
    main()
