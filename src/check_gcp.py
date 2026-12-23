"""Check that Python can access the project's Cloud Storage bucket and BigQuery dataset."""

import os

from dotenv import load_dotenv
from google.cloud import bigquery, storage

load_dotenv()

project_id = os.getenv("GCP_PROJECT_ID")
bucket_name = os.getenv("GCS_BUCKET")
dataset_id = os.getenv("BQ_DATASET")

storage_client = storage.Client(project=project_id)
# Least privilege: the pipeline only needs object access, not bucket metadata
blobs = list(storage_client.list_blobs(bucket_name, max_results=1))
print(
    f"Bucket OK: {bucket_name} ({len(blobs)} object found, bucket is empty for now)"
)

bq_client = bigquery.Client(project=project_id)
dataset = bq_client.get_dataset(dataset_id)
print(f"Dataset OK: {dataset.dataset_id} ({dataset.location})")
