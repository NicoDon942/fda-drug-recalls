"""Helper functions to exchange files with Google Cloud Storage and BigQuery."""

import os

from dotenv import load_dotenv
from google.cloud import storage, bigquery

load_dotenv()

PROJECT_ID = os.getenv("GCP_PROJECT_ID")
BUCKET_NAME = os.getenv("GCS_BUCKET")
DATASET_ID = os.getenv("BQ_DATASET")


def upload_file(local_path, blob_name):
    """Upload a local file to the project bucket."""
    client = storage.Client(project=PROJECT_ID)
    blob = client.bucket(BUCKET_NAME).blob(blob_name)
    blob.upload_from_filename(str(local_path))
    print(f"Uploaded {local_path} to gs://{BUCKET_NAME}/{blob_name}")


def download_file(blob_name, local_path):
    """Download a file from the project bucket to a local path."""
    client = storage.Client(project=PROJECT_ID)
    blob = client.bucket(BUCKET_NAME).blob(blob_name)
    blob.download_to_filename(str(local_path))
    print(f"Downloaded gs://{BUCKET_NAME}/{blob_name} to {local_path}")


def load_parquet_to_bigquery(blob_name, table_name):
    """Load a Parquet file from the bucket into a BigQuery table (replaced at each run)."""
    client = bigquery.Client(project=PROJECT_ID)
    table_id = f"{PROJECT_ID}.{DATASET_ID}.{table_name}"
    uri = f"gs://{BUCKET_NAME}/{blob_name}"

    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    job = client.load_table_from_uri(uri, table_id, job_config=job_config)
    job.result()  # wait for the load job to finish

    table = client.get_table(table_id)
    print(f"Loaded {table.num_rows} rows into {table_id}")