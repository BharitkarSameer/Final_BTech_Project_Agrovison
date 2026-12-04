"""How green one field is against the farmland around it, from Sentinel-2 (10 m, about every 5 days).

A health check, not a yield estimate: in our own test satellite greenness did not improve yields reliably.
"""
from __future__ import annotations

import math
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
DAYS_BACK = 75
MAX_SCENES = 8
AROUND_M = 1000
MIN_ACRES, MAX_ACRES = 0.25, 50
CLEAR = (4, 5)  # scene classes: vegetation, bare soil. Cloud, shadow, haze and water are left out.
OFFSET_FROM = "2022-01-25"  # since this date 1000 must be taken off every reading
_busy = threading.Semaphore(2)
_signing = threading.Lock()
# These stay for as long as the server runs. A thread that has read image files can hang on Windows when it ends.
readers = ThreadPoolExecutor(24, "field-pictures")
whole = ThreadPoolExecutor(6, "field-reading")  # one for each request, which waits for the readers


def signed(href: str) -> str:
    """The address with its access token. Asked for one at a time: many at once makes the service hold everyone back for half a minute."""
    import planetary_computer as pc

    with _signing:
        return pc.sign(href)


class FieldError(ValueError):
    """The message is a translation key."""


def acres(corners: list[tuple[float, float]]) -> float:
    lat0 = math.radians(sum(c[0] for c in corners) / len(corners))
    xy = [(lon * 111320 * math.cos(lat0), lat * 110574) for lat, lon in corners]
    area = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:] + xy[:1]))) / 2
    return area / 4046.86


def classify(rank: float) -> str:
    return "weaker" if rank < 25 else "greener" if rank > 75 else "similar"


def land_class(cover) -> str | None:
    """Warns only when the marked area is clearly something else. Orchards count as trees, so that one is a question."""
    share = {k: float((cover == v).mean()) for k, v in {"built": 50, "water": 80, "trees": 10}.items()}
    return "built" if share["built"] >= 0.3 else "water" if share["water"] >= 0.3 else "trees" if share["trees"] >= 0.6 else None


def look(corners: list[tuple[float, float]], today: date | None = None) -> dict:
    import numpy as np
    import pystac_client
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import geometry_mask
    from rasterio.warp import transform as warp_xy
    from rasterio.warp import transform_geom
    from rasterio.windows import from_bounds
    from shapely.geometry import Polygon, mapping, shape

    size = acres(corners)
    poly = Polygon([(lon, lat) for lat, lon in corners])
    if not poly.is_valid:
        raise FieldError("crossed")
    if not MIN_ACRES <= size <= MAX_ACRES:
        raise FieldError("size")
    today = today or date.today()
    geom = mapping(poly)
    c = poly.centroid
    with _busy:
        cat = pystac_client.Client.open(STAC, timeout=20)
        found = cat.search(collections=["sentinel-2-l2a"], intersects=geom, query={"eo:cloud_cover": {"lt": 70}},
                           datetime=f"{(today - timedelta(DAYS_BACK)).isoformat()}/{today.isoformat()}").items()
        scenes = {}
        for it in sorted(found, key=lambda i: i.properties["eo:cloud_cover"]):
            scenes.setdefault(it.datetime.date(), it)  # neighbouring tiles repeat a date
        scenes = [scenes[d] for d in sorted(scenes, reverse=True)][:MAX_SCENES]
        cover = next((i for i in cat.search(collections=["esa-worldcover"], intersects=geom).items() if "2021" in i.id), None)

        def read(it):
            try:
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="20", GDAL_HTTP_MAX_RETRY="2"):
                    with rasterio.open(signed(it.assets["B04"].href)) as src:
                        crs, g = src.crs, shape(transform_geom("EPSG:4326", src.crs, geom))
                        x0, y0, x1, y1 = g.bounds
                        win = from_bounds(x0 - AROUND_M, y0 - AROUND_M, x1 + AROUND_M, y1 + AROUND_M, src.transform)
                        win = win.round_offsets().round_lengths().intersection(rasterio.windows.Window(0, 0, src.width, src.height))
                        tr, bounds = src.window_transform(win), src.window_bounds(win)
                        red = src.read(1, window=win).astype("float32")
                    with rasterio.open(signed(it.assets["B08"].href)) as src:
                        nir = src.read(1, window=win).astype("float32")
                    with rasterio.open(signed(it.assets["SCL"].href)) as src:
                        scl = src.read(1, window=from_bounds(*bounds, src.transform), out_shape=red.shape, resampling=Resampling.nearest)
                ok = np.isin(scl, CLEAR) & (red > 0) & (nir > 0)
                if it.datetime.date().isoformat() >= OFFSET_FROM:
                    red, nir = np.clip(red - 1000, 1, None), np.clip(nir - 1000, 1, None)
                ndvi = (nir - red) / (nir + red)
                inside = ~geometry_mask([mapping(g)], red.shape, tr)
                return {"date": it.datetime.date().isoformat(), "ndvi": ndvi, "ok": ok, "inside": inside, "tr": tr, "crs": crs, "bounds": bounds}
            except rasterio.errors.RasterioError:
                return None

        def land(s):
            """ESA land cover on the same grid. 40 is farmland, the only fair comparison: not trees, houses or water."""
            if cover is None:
                return None
            try:
                from rasterio.vrt import WarpedVRT
                with rasterio.open(signed(cover.assets["map"].href)) as src, WarpedVRT(
                    src, crs=s["crs"], transform=s["tr"], width=s["ok"].shape[1], height=s["ok"].shape[0], resampling=Resampling.nearest) as v:
                    return v.read(1)
            except rasterio.errors.RasterioError:
                return None

        got = [s for s in readers.map(read, scenes) if s]
        farmland = {}
        series = []
        for s in got:
            mine = s["inside"] & s["ok"]
            if mine.sum() < 10 or mine.sum() < 0.7 * s["inside"].sum():
                continue  # cloud over the field
            key = (str(s["crs"]), s["bounds"])
            if key not in farmland:
                farmland[key] = land(s)
            if farmland[key] is None:
                continue
            near = (farmland[key] == 40) & s["ok"] & ~s["inside"]
            if near.sum() < 500:
                continue
            m = float(np.median(s["ndvi"][mine]))
            around = s["ndvi"][near]
            series.append({"date": s["date"], "field": round(m, 2), "around": round(float(np.median(around)), 2),
                           "rank": round(100 * float((around < m).mean())), "_s": s, "_mine": mine})
    if not series:
        raise FieldError("cloud")
    series.sort(key=lambda r: r["date"])
    last = series[-1]
    s, mine = last["_s"], last["_mine"]
    rows, cols = np.nonzero(mine)
    half = 5  # metres: half a pixel
    xs, ys = rasterio.transform.xy(s["tr"], rows, cols)
    xs, ys = np.asarray(xs), np.asarray(ys)
    lon0, lat0 = warp_xy(s["crs"], "EPSG:4326", list(xs - half), list(ys - half))
    lon1, lat1 = warp_xy(s["crs"], "EPSG:4326", list(xs + half), list(ys + half))
    values = s["ndvi"][rows, cols]
    mid = float(np.median(values))
    cells = [[round(a, 6), round(b, 6), round(p, 6), round(q, 6), round(float(v), 2)] for a, b, p, q, v in zip(lat0, lon0, lat1, lon1, values)]
    return {
        "acres": round(size, 1), "lat": round(c.y, 1), "lon": round(c.x, 1),
        "latest": {k: last[k] for k in ("date", "field", "around", "rank")} | {"class": classify(last["rank"])},
        "age_days": (today - date.fromisoformat(last["date"])).days,
        "bare": last["field"] < 0.25,
        "land": land_class(farmland[(str(s["crs"]), s["bounds"])][s["inside"]]),
        "weak_pct": round(100 * float((values < mid - 0.1).mean())),
        "series": [{k: r[k] for k in ("date", "field", "around", "rank")} for r in series],
        "cells": cells,
    }
