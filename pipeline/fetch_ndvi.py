"""District cropland NDVI, 2000-2026, from MODIS.

Product : MOD13A1 v061 (Terra, 500 m, 16-day vegetation index), NASA LP DAAC, read from
          Microsoft Planetary Computer. Read on a 2 km grid: enough for a district mean.
Mask    : ESA WorldCover 2021 (10 m). A 2 km cell counts if at least half of it is cropland.
Run     : python -m pipeline.fetch_ndvi            (about 1,200 small reads)

Output  : data/official/raw/modis_ndvi_district.csv, one row per district and composite.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import reproject, transform_geom

from pipeline.fetch_official import ROOT

OUT = ROOT / "data" / "official"
BBOX = [72.6, 15.6, 80.9, 22.1]
N = 600  # cells per 2400-pixel MODIS tile side, about 2 km
FIRST, LAST = 2000, 2026
# 16-day composites starting 28 July - 15 October (Kharif peak) and 1 January - 18 February (Rabi peak).
KHARIF = [209, 225, 241, 257, 273, 289]
RABI = [1, 17, 33, 49]


def catalog():
    return pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")


def read(href: str, n: int, resampling=Resampling.average):
    for a in range(5):
        try:
            with rasterio.open(pc.sign(href)) as s:
                arr = s.read(1, out_shape=(n, n), resampling=resampling, masked=True)
                return arr, s.transform * Affine.scale(s.width / n, s.height / n), s.crs
        except Exception:
            if a == 4:
                return None
            time.sleep(2 * (a + 1))


def main() -> None:
    cat = catalog()
    items = {}
    for y in range(FIRST, LAST + 1):
        for lo, hi in ((f"{y}-01-01", f"{y}-03-10"), (f"{y}-07-28", f"{y}-11-05")):
            for it in cat.search(collections=["modis-13A1-061"], bbox=BBOX, datetime=f"{lo}/{hi}").items():
                m = re.match(r"MOD13A1\.A(\d{4})(\d{3})\.(h\d\dv\d\d)", it.id)
                if m and int(m[1]) == y and int(m[2]) in KHARIF + RABI:
                    items[(y, int(m[2]), m[3])] = it.assets["500m_16_days_NDVI"].href
    print("composites", len(items), flush=True)

    tiles = sorted({k[2] for k in items})
    fc = json.loads((OUT / "districts.geojson").read_text(encoding="utf-8"))
    names = [f["properties"]["district"] for f in fc["features"]]
    wc = [i.assets["map"].href for i in cat.search(collections=["esa-worldcover"], bbox=BBOX).items() if "2021" in i.id]
    with ThreadPoolExecutor(6) as ex:
        wc_arr = [w for w in ex.map(lambda h: read(h, 1200, Resampling.nearest), wc) if w]
    grid = {}
    for t in tiles:
        href = next(h for k, h in items.items() if k[2] == t)
        _, tr, crs = read(href, N)
        zone = rasterize(
            [(transform_geom("EPSG:4326", crs, f["geometry"]), i + 1) for i, f in enumerate(fc["features"])],
            out_shape=(N, N), transform=tr, dtype="int16",
        )
        crop = np.zeros((N, N), "float32")
        for arr, wtr, wcrs in wc_arr:
            tmp = np.full((N, N), -1, "float32")
            src = (arr.filled(0) == 40).astype("float32")
            reproject(src, tmp, src_transform=wtr, src_crs=wcrs, dst_transform=tr, dst_crs=crs,
                      resampling=Resampling.average, init_dest_nodata=False)
            crop = np.maximum(crop, tmp)
        grid[t] = (zone, crop >= 0.5)
        print(t, "cropland cells", int(((zone > 0) & grid[t][1]).sum()), flush=True)

    def one(kv):
        (y, doy, t), href = kv
        got = read(href, N)
        if not got:
            return []
        arr = got[0].astype("float32").filled(np.nan)
        arr[(arr < -2000) | (arr > 10000)] = np.nan
        zone, mask = grid[t]
        ok = mask & (zone > 0) & np.isfinite(arr)
        s = np.bincount(zone[ok], arr[ok], len(names) + 1)
        n = np.bincount(zone[ok], minlength=len(names) + 1)
        return [(names[i - 1], y, doy, s[i], n[i]) for i in range(1, len(names) + 1) if n[i]]

    rows = []
    with ThreadPoolExecutor(16) as ex:
        for j, r in enumerate(ex.map(one, items.items())):
            rows += r
            if j % 100 == 0:
                print(j, flush=True)
    df = pd.DataFrame(rows, columns=["district", "year", "doy", "s", "n"]).groupby(["district", "year", "doy"], as_index=False).sum()
    df["ndvi"] = (df.s / df.n / 10000).round(4)
    df = df.rename(columns={"n": "cells"})[["district", "year", "doy", "ndvi", "cells"]]
    path = OUT / "raw" / "modis_ndvi_district.csv"
    df.to_csv(path, index=False, lineterminator="\n")
    mp = OUT / "manifest.json"
    man = json.loads(mp.read_text(encoding="utf-8"))
    man["modis_ndvi"] = {
        "title": "MODIS MOD13A1 v061 NDVI averaged over district cropland (2 km cells, ESA WorldCover 2021 mask)",
        "publisher": "NASA LP DAAC (MODIS); European Space Agency (WorldCover); served by Microsoft Planetary Computer",
        "page": "https://planetarycomputer.microsoft.com/dataset/modis-13A1-061",
        "file": "data/official/raw/modis_ndvi_district.csv",
        "rows": len(df),
        "years": [str(df.year.min()), str(df.year.max())],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    mp.write_text(json.dumps(man, indent=2), encoding="utf-8")
    print("done", len(df))


if __name__ == "__main__":
    sys.exit(main())
