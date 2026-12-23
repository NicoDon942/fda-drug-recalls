"""Download all drug recall records from the openFDA drug enforcement API.

Output: data/raw/drug_enforcement_raw.json
(raw records + source metadata: last_updated, total)
"""

import json
import time
from pathlib import Path

import requests

from src.gcp import upload_file

URL = "https://api.fda.gov/drug/enforcement.json"
LIMIT = 1000  # maximum number of records per request
PAUSE_SECONDS = 0.5  # pause between requests, to be gentle with the API
TIMEOUT_SECONDS = 30
OUTPUT_PATH = Path("data/raw/drug_enforcement_raw.json")


def get_metadata():
    """Return the total number of records and the source update date."""
    response = requests.get(URL, params={"limit": 1}, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    meta = response.json()["meta"]
    return {
        "total": meta["results"]["total"],
        "last_updated": meta["last_updated"],
    }


def fetch_page(skip):
    """Download one page of records, starting at position `skip`."""
    params = {"limit": LIMIT, "skip": skip}
    response = requests.get(URL, params=params, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()["results"]


def fetch_all(total):
    """Download all records page by page and return them as one list."""
    all_results = []
    for skip in range(0, total, LIMIT):
        page = fetch_page(skip)
        all_results.extend(page)
        print(
            f"skip={skip}: {len(page)} rows (cumulative: {len(all_results)})"
        )
        time.sleep(PAUSE_SECONDS)
    return all_results


def save_raw(results, meta, path):
    """Save the raw records and the source metadata to a JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "last_updated": meta["last_updated"],
                "total": meta["total"],
                "results": results,
            },
            f,
            ensure_ascii=False,
        )


def main():
    meta = get_metadata()
    print(
        f"Total rows to download: {meta['total']} "
        f"(last_updated: {meta['last_updated']})"
    )

    results = fetch_all(meta["total"])

    if len(results) != meta["total"]:
        print(
            f"WARNING: {len(results)} rows downloaded, {meta['total']} expected"
        )

    save_raw(results, meta, OUTPUT_PATH)
    print(f"Saved to {OUTPUT_PATH}")
    # Archive the raw extract in the bucket, named after the source update date
    upload_file(
        OUTPUT_PATH, f"raw/drug_enforcement_raw_{meta['last_updated']}.json"
    )


if __name__ == "__main__":
    main()
