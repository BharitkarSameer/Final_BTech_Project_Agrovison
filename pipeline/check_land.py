"""How far to trust what the page says about a piece of land (backend/services/land.py).

1. Past seasons: do green winters follow the winter area in the official crop statistics, year by year?
2. Slope: does the height map agree with two other height maps, and from what steepness does the direction agree?
   Low spots inside a field were tested the same way and left out.
3. Water: is water recorded all year also water on ESA's land cover map?
4. Rain: does each monsoon agree with NASA's record for the district?
5. Soil: SoilGrids against soil pits that were really dug (WoSIS). Left out: no better than one guess for every place.

Run: python -m pipeline.check_land   (small cut-outs, kept in field_images/. Needs the pictures of pipeline.check_field)
"""
from __future__ import annotations

import csv
import io
import json
import math
import pickle
import time
import warnings
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import requests

from backend.config import ROOT
from backend.services import land, roadmap
from backend.services.field import STAC
from pipeline.check_field import KEEP, PLACES, bands, ratio, season_of

OUT = ROOT / "data" / "product" / "land_check.json"
RAW = ROOT / "data" / "official" / "raw"
DISTRICT = {"latur": "Latur", "akola": "Akola", "baramati": "Pune", "kolhapur": "Kolhapur", "jalna": "Jalna", "nashik": "Nashik", "solapur": "Solapur",
            "nandurbar": "Nandurbar", "wardha": "Wardha", "parbhani": "Parbhani", "bhandara": "Bhandara"}
MORE = {"ratnagiri": (17.05, 73.45), "gadchiroli": (20.15, 80.05), "pune hills": (18.45, 73.55), "ahilyanagar": (19.10, 74.60)}
SOIL_PITS = "https://maps.isric.org/mapserv?map=/map/wosis_latest.map&SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=ms:wosis_latest_clay&OUTPUTFORMAT=csv&BBOX=15.6,72.6,22.1,80.9,urn:ogc:def:crs:EPSG::4326"
SOIL_MAP = "/vsicurl/https://files.isric.org/soilgrids/latest/data/clay/clay_15-30cm_mean.vrt"


def winters() -> dict:
    """Share of farmland green in winter against the district's rabi area, each year against that place's own usual."""
    area = defaultdict(lambda: defaultdict(float))
    for r in csv.DictReader((RAW / "apy_des_maharashtra.csv").open(encoding="utf-8")):
        if r["season"] == "Rabi":
            area[r["district_name"]][int(r["year"][:4])] += float(r["area"] or 0)
    x, y, lowest, places = [], [], 0, 0
    for name, d in DISTRICT.items():
        farm = pickle.load((KEEP / f"recent_{name}.pkl").open("rb"))["wc"] == 40
        pics = defaultdict(list)
        for r in pickle.load((KEEP / f"years_{name}.pkl").open("rb")):
            key = season_of(date.fromisoformat(r["date"]))
            if key and key[1] == "winter":
                b, ok = bands(r, r["date"])
                pics[key[0]].append(np.where(ok, ratio(b["B08"], b["B04"]), np.nan))
        share = {}
        for yr, v in pics.items():
            m = np.nanmax(np.array(v), 0)[farm]
            m = m[np.isfinite(m)]
            if len(m) > 0.5 * farm.sum():
                share[yr] = float((m >= land.GREEN).mean())
        both = sorted(set(share) & set(area[d]))
        if len(both) < 4:
            continue
        places += 1
        lowest += min(share, key=share.get) == 2018
        s, a = np.array([share[k] for k in both]), np.array([area[d][k] for k in both])
        x += list(s - s.mean())
        y += list(a / a.mean() - 1)
    return {"places": places, "years": len(x), "match": round(float(np.corrcoef(x, y)[0, 1]), 2), "drought_2018_lowest": lowest}


def _grid(lat, lon, n, res):
    from rasterio.transform import from_origin
    from rasterio.warp import transform

    crs = f"EPSG:{32600 + int((lon + 180) // 6) + 1}"
    x, y = transform("EPSG:4326", crs, [lon], [lat])
    return crs, from_origin(x[0] - n * res / 2, y[0] + n * res / 2, res, res)


def _layers(name, lat, lon, wanted, n, res=30):
    import planetary_computer as pc
    import pystac_client
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT

    path = KEEP / f"land_{name.replace(' ', '_')}.pkl"
    if path.exists():
        return pickle.load(path.open("rb"))
    crs, tr = _grid(lat, lon, n, res)
    m = n * res / 2 + 100
    cat = pystac_client.Client.open(STAC, timeout=20)
    out = {}
    for coll, asset in wanted:
        for it in cat.search(collections=[coll], bbox=land.box_around(lat, lon, m)).items():
            if coll == "esa-worldcover" and "2021" not in it.id:
                continue
            with rasterio.Env(**land.ENV), rasterio.open(pc.sign(it).assets[asset].href) as src, WarpedVRT(
                    src, crs=crs, transform=tr, width=n, height=n, resampling=Resampling.bilinear if "dem" in coll else Resampling.nearest) as v:
                z = v.read(1).astype("float32")
            out[coll] = z if coll not in out else np.where(out[coll] == 0, z, out[coll])
    pickle.dump(out, path.open("wb"))
    return out


def ground() -> tuple[dict, dict]:
    wanted = (("cop-dem-glo-30", "data"), ("alos-dem", "data"), ("nasadem", "elevation"), ("esa-worldcover", "map"), ("jrc-gsw", "seasonality"))
    rows, water = [], []
    with ThreadPoolExecutor(5) as ex:
        everything = list(ex.map(lambda kv: _layers(kv[0], *kv[1], wanted, 200), {**PLACES, **MORE}.items()))

    def plane(z):
        yy, xx = np.indices(z.shape) * 30.0
        (a, b, _), *_ = np.linalg.lstsq(np.c_[xx.ravel(), yy.ravel(), np.ones(z.size)], z.ravel(), rcond=None)
        return 100 * math.hypot(a, b), math.degrees(math.atan2(-a, b)), z - a * xx - b * yy

    for o in everything:
        maps = [o[k] for k in ("cop-dem-glo-30", "alos-dem", "nasadem")]
        for i in range(0, 200, 5):
            for j in range(0, 200, 5):
                s = np.s_[i:i + 5, j:j + 5]
                if (o["esa-worldcover"][s] == 40).mean() >= 0.9:
                    rows.append([plane(m[s]) for m in maps])
        held = o["jrc-gsw"]
        mask = (held >= 11) & (held <= 12)
        if mask.sum() >= 10:
            water.append(float((o["esa-worldcover"][mask] == 80).mean()))
    turn = lambda a, b: abs((a - b + 180) % 360 - 180) <= 45
    same = lambda rs, k: round(100 * float(np.mean([turn(r[0][1], r[k][1]) for r in rs])))
    steep = [r for r in rows if r[0][0] >= land.DIRECTION_FROM]
    flat = [r for r in rows if r[0][0] < 1]
    hollow = [np.corrcoef(r[0][2].ravel(), r[1][2].ravel())[0, 1] for r in rows]
    return ({"places": len(everything), "squares": len(rows), "error_pct_points": round(float(np.median([abs(r[0][0] - r[1][0]) for r in rows])), 1),
             "direction_from_pct": land.DIRECTION_FROM, "direction_agrees_pct": [same(steep, 1), same(steep, 2)], "direction_agrees_flat_pct": [same(flat, 1), same(flat, 2)],
             "low_spots_match": round(float(np.mean(hollow)), 2)},
            {"places": len(water), "also_on_land_cover_pct": round(100 * float(np.mean(water)))})


def monsoons() -> dict:
    nasa = defaultdict(lambda: defaultdict(float))
    for r in csv.DictReader((RAW / "nasa_power_monthly.csv").open(encoding="utf-8")):
        if 6 <= int(r["month"]) <= 9:
            nasa[r["district"]][int(r["year"])] += float(r["rain_mm"])
    match, off, places = [], [], 0
    for name, (lat, lon) in PLACES.items():
        for wait in (70, 70, 0):  # the weather service allows only so much a minute
            try:
                past, _ = roadmap._sky(lat, lon, date.today())
                break
            except requests.RequestException:
                if not wait:
                    raise
                time.sleep(wait)
        mine = {r["year"]: r["mm"] for r in land.rain(past, date.today())["rows"]}
        both = sorted(set(mine) & set(nasa[DISTRICT[name]]))
        if len(both) < 6:
            continue
        a, b = np.array([mine[k] for k in both], float), np.array([nasa[DISTRICT[name]][k] for k in both])
        places += 1
        match.append(float(np.corrcoef(a, b)[0, 1]))
        off.append(float(a.mean() / b.mean() - 1))
    return {"places": places, "match": round(float(np.median(match)), 2), "lowest_match": round(min(match), 2), "typical_difference_pct": round(100 * float(np.median(np.abs(off))))}


def soil() -> dict:
    import rasterio
    from rasterio.warp import transform
    from shapely.geometry import Point, shape
    from shapely.ops import unary_union

    path = KEEP / "soil_pits.zip"
    if not path.exists():
        r = requests.get(SOIL_PITS, timeout=90)
        r.raise_for_status()
        path.write_bytes(r.content)
    state = unary_union([shape(f["geometry"]).buffer(0) for f in json.loads((ROOT / "data/official/districts.geojson").read_text(encoding="utf-8"))["features"]])
    pits = defaultdict(list)
    with zipfile.ZipFile(path) as z:
        for r in csv.DictReader(io.TextIOWrapper(z.open("wosis_latest_clay.csv"), "utf-8")):
            at = (float(r["X"]), float(r["Y"]))
            if state.contains(Point(at)):
                top = min(float(r["lower_depth"]), 30) - min(float(r["upper_depth"]), 30)
                pits[at].append((top, float(r["value_avg"])))
    real = {at: sum(t * v for t, v in rows) / sum(t for t, _ in rows) for at, rows in pits.items() if sum(t for t, _ in rows) >= 10}
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30"), rasterio.open(SOIL_MAP) as d:
        x, y = transform("EPSG:4326", d.crs, [a[0] for a in real], [a[1] for a in real])
        said = [float(v[0]) / 10 for v in d.sample(zip(x, y))]
    pairs = np.array([(a, b) for a, b in zip(real.values(), said) if b > 0])
    return {"spots": len(pairs), "map_error": round(float(np.abs(pairs[:, 0] - pairs[:, 1]).mean()), 1),
            "one_guess_error": round(float(np.abs(pairs[:, 0] - np.median(pairs[:, 0])).mean()), 1), "used": False}


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = {"winters": winters()}
        result["slope"], result["water"] = ground()
        result["rain"] = monsoons()
        result["soil"] = soil()
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
