"""Pull the Maharashtra rows of the official tables this product is built on.

Source host : India Data Portal (Indian School of Business), CKAN API.
Originator  : Ministry of Agriculture & Farmers Welfare, Government of India.
Run         : python -m pipeline.fetch_official
Every file written is listed in data/official/manifest.json with its resource id,
row count, SHA-256 and retrieval time, so any number in the app can be traced back.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "official" / "raw"
API = "https://ckan.indiadataportal.com/api/3/action/datastore_search"
PAGE = "https://ckan.indiadataportal.com/dataset/"

TABLES = {
    "apy_des": {
        "resource": "a000ce51-a257-42e3-8ab7-3cd212966f88",
        "page": PAGE + "area-production-yield-apy",
        "title": "Crop Wise Area Production Yield",
        "publisher": "Directorate of Economics & Statistics (DES), Ministry of Agriculture & Farmers Welfare",
    },
    "apy_upag": {
        "resource": "9668b3f8-8e23-45a5-b290-4193cbacc670",
        "page": PAGE + "area-production-yield-apy",
        "title": "Crop-wise Area, Production & Yield (UPAG)",
        "publisher": "DES via Unified Portal for Agricultural Statistics (UPAg)",
    },
    "irrigated_area": {
        "resource": "9b7efbbe-95cb-4ce9-81a1-aa91a62cdad7",
        "page": PAGE + "land-use-statistics",
        "title": "Land Use Statistics: Crop Wise Irrigated Area",
        "publisher": "DES, Ministry of Agriculture & Farmers Welfare",
    },
    "horticulture_state": {
        "resource": "896cee79-d037-42fd-ab7e-e04653f29a4d",
        "page": PAGE + "horticulture-area-and-production",
        "title": "Horticulture Area and Production Statistics (state level)",
        "publisher": "Department of Agriculture & Farmers Welfare",
    },
    "cost_of_cultivation": {
        "resource": "cf3a725f-fb81-4ae8-b7ec-23443cd05d4c",
        "page": PAGE + "cost-of-cultivation",
        "title": "Cost of Cultivation",
        "publisher": "DES, Ministry of Agriculture & Farmers Welfare",
    },
}


def fetch(resource: str) -> pd.DataFrame:
    rows, offset, size = [], 0, 5000
    while True:
        params = {
            "resource_id": resource,
            "filters": json.dumps({"state_name": "Maharashtra"}),
            "limit": size,
            "offset": offset,
            "sort": "_id",
        }
        for attempt in range(5):
            try:
                r = requests.get(API, params=params, timeout=120)
                r.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 4:
                    raise
                time.sleep(3 * (attempt + 1))
        res = r.json()["result"]
        rows += res["records"]
        offset += size
        if offset >= res["total"]:
            break
    df = pd.DataFrame(rows)
    if len(df) != res["total"]:
        raise RuntimeError(f"{resource}: got {len(df)} of {res['total']} rows")
    return df


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, info in TABLES.items():
        df = fetch(info["resource"])
        path = RAW / f"{name}_maharashtra.csv"
        df.to_csv(path, index=False, lineterminator="\n")
        years = sorted(df["year"].dropna().astype(str).unique())
        manifest[name] = {
            **info,
            "host": "India Data Portal, Indian School of Business",
            "file": path.relative_to(ROOT).as_posix(),
            "filter": "state_name = Maharashtra",
            "rows": len(df),
            "years": [years[0], years[-1]],
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        print(name, len(df), years[0], years[-1], path.stat().st_size // 1024, "KB")
    (RAW.parent / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
