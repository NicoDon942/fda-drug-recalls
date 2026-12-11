"""Helper functions to exchange files with Google Cloud Storage and BigQuery."""

import os

from dotenv import load_dotenv
from google.cloud import storage

load_dotenv()

PROJECT_ID = os.getenv("GCP_PROJECT_ID")
BUCKET_NAME = os.getenv("GCS_BUCKET")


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