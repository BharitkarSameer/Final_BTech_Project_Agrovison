"""Boundaries, climate history, crop requirements and the 2015-16 Agriculture Census.

Run: python -m pipeline.fetch_context            (or name the parts to refresh, e.g. "ecocrop")
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd
import requests
from shapely.geometry import mapping, shape

from pipeline.fetch_official import ROOT, fetch
from pipeline.scope import ALIASES, CROPS, DISTRICTS

OUT = ROOT / "data" / "official"
RAW = OUT / "raw"


def get(url, **kw):
    for a in range(5):
        try:
            r = requests.get(url, timeout=180, **kw)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if a == 4:
                raise
            time.sleep(4 * (a + 1))


def boundaries() -> dict:
    meta = get("https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/").json()
    gj = get(meta["simplifiedGeometryGeoJSON"]).json()
    feats = {}
    for f in gj["features"]:
        name = ALIASES.get(f["properties"]["shapeName"].strip().lower())
        if not name:
            continue
        g = shape(f["geometry"]).buffer(0)
        c = g.centroid
        if 72.4 < c.x < 81.1 and 15.5 < c.y < 22.2:  # drops namesakes such as Aurangabad, Bihar
            feats[name] = g
    missing = set(DISTRICTS) - set(feats)
    if missing:
        raise RuntimeError(f"no boundary for {missing}")
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"district": n, "lat": round(g.representative_point().y, 4), "lon": round(g.representative_point().x, 4)},
                "geometry": mapping(g.simplify(0.004, preserve_topology=True)),
            }
            for n, g in sorted(feats.items())
        ],
    }
    (OUT / "districts.geojson").write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")
    return {
        "title": "geoBoundaries India ADM2 (2021), 34 Maharashtra districts, simplified",
        "publisher": "geoBoundaries (William & Mary); source: " + meta["boundarySource"],
        "page": "https://www.geoboundaries.org/",
        "licence": meta["boundaryLicense"],
        "file": "data/official/districts.geojson",
        "rows": len(feats),
    }


def climate() -> dict:
    fc = json.loads((OUT / "districts.geojson").read_text(encoding="utf-8"))

    def one(f):
        p = f["properties"]
        j = get(
            "https://power.larc.nasa.gov/api/temporal/monthly/point",
            params={
                "parameters": "PRECTOTCORR,T2M", "community": "AG", "longitude": p["lon"], "latitude": p["lat"],
                "start": 1997, "end": 2025, "format": "JSON",
            },
        ).json()["properties"]["parameter"]
        rows = []
        for ym, v in j["PRECTOTCORR"].items():
            y, m = int(ym[:4]), int(ym[4:])
            if m == 13:
                continue
            days = pd.Period(f"{y}-{m:02d}").days_in_month
            t = j["T2M"][ym]
            rows.append((p["district"], y, m, None if v < -900 else round(v * days, 1), None if t < -900 else t))
        return rows

    with ThreadPoolExecutor(4) as ex:
        rows = [r for x in ex.map(one, fc["features"]) for r in x]
    df = pd.DataFrame(rows, columns=["district", "year", "month", "rain_mm", "temp_c"])
    df.to_csv(RAW / "nasa_power_monthly.csv", index=False, lineterminator="\n")
    return {
        "title": "NASA POWER monthly rainfall (PRECTOTCORR) and air temperature (T2M), one interior point per district",
        "publisher": "NASA Langley Research Center, POWER Project",
        "page": "https://power.larc.nasa.gov/",
        "file": "data/official/raw/nasa_power_monthly.csv",
        "rows": len(df),
        "years": ["1997", "2025"],
    }


def ecocrop() -> dict:
    url = "https://raw.githubusercontent.com/OpenCLIM/ecocrop/main/EcoCrop_DB.csv"
    db = pd.read_csv(io.BytesIO(get(url).content), encoding="latin1")
    cols = ["EcoPortCode", "ScientificName", "TOPMN", "TOPMX", "TMIN", "TMAX", "ROPMN", "ROPMX", "RMIN", "RMAX",
            "PHOPMN", "PHOPMX", "PHMIN", "PHMAX", "GMIN", "GMAX", "TEXT", "DRA"]
    rows = []
    for c in CROPS.values():
        if not c["ecocrop"]:
            continue
        s = db.ScientificName.str.strip()
        hit = db[s == c["ecocrop"]]
        if hit.empty:
            hit = db[s.str.startswith(c["ecocrop"])]
        if hit.empty:
            print("ECOCROP: no match", c["id"], c["ecocrop"])
            continue
        rows.append({"crop": c["id"], **hit.iloc[0][cols].to_dict()})
    df = pd.DataFrame(rows)
    df.to_csv(RAW / "fao_ecocrop.csv", index=False, lineterminator="\n")
    return {
        "title": "FAO ECOCROP crop environmental requirements (rainfall, temperature, soil pH)",
        "publisher": "Food and Agriculture Organization of the UN; CSV copy maintained by the OpenCLIM project",
        "page": "https://gaez.fao.org/pages/ecocrop",
        "file": "data/official/raw/fao_ecocrop.csv",
        "rows": len(df),
    }


def census() -> dict:
    df = fetch("3ac73780-08c2-4e19-aa81-d8d68268fef8")
    for c in ("irr_ar", "unirr_ar", "total_ar", "hold_no"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    # Source rows split every crop by social group and farm size; the district figure is their sum.
    g = df.groupby(["year", "district_name", "crop_name", "crop_type"], as_index=False)[["hold_no", "irr_ar", "unirr_ar", "total_ar"]].sum()
    g.to_csv(RAW / "agcensus_district_crop_maharashtra.csv", index=False, lineterminator="\n")
    return {
        "title": "Agriculture Census: district crop area, irrigated and unirrigated (summed over social group and farm size)",
        "publisher": "Agriculture Census Division, Ministry of Agriculture & Farmers Welfare",
        "host": "India Data Portal, Indian School of Business",
        "resource": "3ac73780-08c2-4e19-aa81-d8d68268fef8",
        "page": "https://ckan.indiadataportal.com/dataset/agricultural-census-crop",
        "file": "data/official/raw/agcensus_district_crop_maharashtra.csv",
        "rows": len(g),
        "source_rows": len(df),
        "years": [str(df.year.min()), str(df.year.max())],
    }


def soil_health() -> dict:
    """Soil Health Card table collected by the project team for eight districts. Kept as supplied."""
    src = ROOT / "data" / "maharashtra_district_year_npk_features__FINAL.csv"
    dst = RAW / "soil_health_card_8_districts.csv"
    if src.exists():
        dst.write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
    df = pd.read_csv(dst)
    return {
        "title": "Soil Health Card nutrient status: share of tested samples that are low, medium or high (8 districts)",
        "publisher": "Soil Health Card scheme, Ministry of Agriculture & Farmers Welfare; table compiled by the project team",
        "page": "https://soilhealth.dac.gov.in/",
        "file": "data/official/raw/soil_health_card_8_districts.csv",
        "rows": len(df),
        "years": [df.cycle.min(), df.cycle.max()],
    }


def main() -> None:
    path = OUT / "manifest.json"
    man = json.loads(path.read_text(encoding="utf-8"))
    for name, fn in (("boundaries", boundaries), ("climate", climate), ("ecocrop", ecocrop), ("agcensus", census), ("soil_health", soil_health)):
        if sys.argv[1:] and name not in sys.argv[1:]:
            continue
        info = fn()
        f = ROOT / info["file"]
        info["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        info["retrieved_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        man[name] = info
        path.write_text(json.dumps(man, indent=2), encoding="utf-8")
        print(name, info["rows"], f.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
