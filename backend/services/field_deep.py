"""A closer look at one field: patches weak season after season, and leaves paler than equally green farmland nearby.

Tested in pipeline/check_field.py. Leaf water and radar wetness were tested too and left out: they did not
follow soil moisture well enough to tell a farmer where to water.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, timedelta

from backend.services.field import (AROUND_M, CLEAR, DAYS_BACK, MAX_ACRES, OFFSET_FROM, STAC, FieldError, _busy, acres)

PIXEL = 20  # metres: the size of the red-edge pixels, and what the test used
MIN_CELLS = 8
WINDOWS = (("09-25", "11-10"), ("12-10", "02-10"))  # when monsoon and winter crops usually stand green
FIRST_YEAR = 2018
PER_SEASON = 3
GREEN = 0.35  # below this there is too little crop to compare patches
WEAK = 0.05  # this much less green than the middle of the field counts as weak
SEASONS_NEEDED, WEAK_SHARE = 6, 0.7
PALE_PCT = 10  # paler than 9 in 10 equally green patches of farmland nearby
TIME_LIMIT = 70  # seconds for all images together; what has arrived by then is used
BANDS = ("B04", "B05", "B08", "B8A")


def ratio(a, b):
    return (a - b) / (a + b)


def season_of(d: date) -> tuple[int, str] | None:
    md = f"{d:%m-%d}"
    if WINDOWS[0][0] <= md <= WINDOWS[0][1]:
        return d.year, "monsoon"
    if md >= WINDOWS[1][0] or md <= WINDOWS[1][1]:
        return d.year - (d.month < 3), "winter"
    return None


def every_year(seasons: dict, inside):
    """seasons: one greenness picture per season, NaN where cloudy. Returns the weak share per pixel and the seasons used."""
    import numpy as np

    used = []
    for key in sorted(seasons):
        v = np.where(inside, seasons[key], np.nan)
        have = np.isfinite(v).sum()
        if have < 0.9 * inside.sum():
            continue
        mid = np.nanmedian(v)
        if mid >= GREEN:
            used.append((key, np.where(np.isfinite(v), v < mid - WEAK, np.nan)))
    if len(used) < SEASONS_NEEDED:
        return None, len(used)
    seen = np.array([w for _, w in used], dtype=float)
    count = np.isfinite(seen).sum(0)
    return np.where(inside & (count > 0), np.nansum(seen, 0) / np.maximum(count, 1), np.nan), len(used)


def paleness(ndvi, edge, farmland, bins: int = 20):
    """Red-edge reading minus what farmland just as green usually shows. Low means pale for its greenness."""
    import numpy as np

    cuts = np.quantile(ndvi[farmland], np.linspace(0, 1, bins + 1))
    x, y = [], []
    for a, b in zip(cuts[:-1], cuts[1:]):
        s = farmland & (ndvi >= a) & (ndvi <= b)
        x.append(np.median(ndvi[s]))
        y.append(np.median(edge[s]))
    return edge - np.interp(ndvi, x, y)


def deep(corners: list[tuple[float, float]], today: date | None = None) -> dict:
    import numpy as np
    import planetary_computer as pc
    import pystac_client
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import geometry_mask
    from rasterio.transform import from_origin
    from rasterio.vrt import WarpedVRT
    from rasterio.warp import transform as warp_xy
    from rasterio.warp import transform_geom
    from rasterio.windows import from_bounds
    from shapely.geometry import Polygon, mapping, shape

    poly = Polygon([(lon, lat) for lat, lon in corners])
    if not poly.is_valid:
        raise FieldError("crossed")
    if not 0.25 <= acres(corners) <= MAX_ACRES:
        raise FieldError("size")
    today = today or date.today()
    geom = mapping(poly)
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="12", GDAL_HTTP_MAX_RETRY="1")

    with _busy:
        started = time.monotonic()
        cat = pystac_client.Client.open(STAC, timeout=20)

        def find(a: date, b: date, cloud: int):
            return list(cat.search(collections=["sentinel-2-l2a"], intersects=geom, query={"eo:cloud_cover": {"lt": cloud}},
                                   datetime=f"{a.isoformat()}/{b.isoformat()}", limit=200).items())

        with ThreadPoolExecutor(6) as ex:
            spans = []
            for y in range(FIRST_YEAR, today.year + 1):
                for a, b in WINDOWS:
                    lo, hi = date.fromisoformat(f"{y}-{a}"), date.fromisoformat(f"{y + (b < a)}-{b}")
                    if lo < today:
                        spans.append((lo, min(hi, today), 30))
            past = list(ex.map(lambda s: find(*s), spans))
            recent = find(today - timedelta(DAYS_BACK), today, 60)
        tiles = [i.properties["s2:mgrs_tile"] for items in past for i in items] or [i.properties["s2:mgrs_tile"] for i in recent]
        if not tiles:
            raise FieldError("cloud")
        tile = max(sorted(set(tiles)), key=tiles.count)  # one tile, so every picture has the same grid

        def own(items):
            days = {}
            for i in sorted(items, key=lambda i: i.properties["eo:cloud_cover"]):
                if i.properties["s2:mgrs_tile"] == tile:
                    days.setdefault(i.datetime.date(), i)
            return days

        jobs = [(d, i, False) for items in past for d, i in list(own(items).items())[:PER_SEASON]]
        jobs += [(d, i, True) for d, i in sorted(own(recent).items(), reverse=True)[:5]]
        if not jobs:
            raise FieldError("cloud")
        with rasterio.Env(**env), rasterio.open(pc.sign(jobs[0][1].assets["B05"].href)) as src:
            crs = src.crs
        g = shape(transform_geom("EPSG:4326", crs, geom))

        def grid(margin):
            x0, y0, x1, y1 = g.bounds
            x0, y0 = (np.floor((v - margin) / PIXEL) * PIXEL for v in (x0, y0))
            x1, y1 = (np.ceil((v + margin) / PIXEL) * PIXEL for v in (x1, y1))
            return (x0, y0, x1, y1), (int((y1 - y0) / PIXEL), int((x1 - x0) / PIXEL)), from_origin(x0, y1, PIXEL, PIXEL)

        small, wide = grid(0), grid(AROUND_M)
        inside = ~geometry_mask([mapping(g)], small[1], small[2])
        if inside.sum() < MIN_CELLS:
            raise FieldError("small")

        def read(job):
            day, it, around = job
            box, size, _ = wide if around else small
            try:
                out = {}
                with rasterio.Env(**env):
                    for b in (*(BANDS if around else ("B04", "B08")), "SCL"):
                        with rasterio.open(pc.sign(it.assets[b].href)) as src:
                            out[b] = src.read(1, window=from_bounds(*box, src.transform), out_shape=size, boundless=True, fill_value=0,
                                              resampling=Resampling.nearest if b == "SCL" else Resampling.average).astype("float32")
                ok = np.isin(out.pop("SCL"), CLEAR) & np.all([v > 0 for v in out.values()], axis=0)
                if day.isoformat() >= OFFSET_FROM:
                    out = {k: np.clip(v - 1000, 1, None) for k, v in out.items()}
                return day, around, out, ok
            except rasterio.errors.RasterioError:
                return None

        ex = ThreadPoolExecutor(10)
        waiting = [ex.submit(read, j) for j in reversed(jobs)]  # the newest first: they matter most if time runs out
        done, _ = wait(waiting, timeout=max(10, TIME_LIMIT - (time.monotonic() - started)))
        ex.shutdown(wait=False, cancel_futures=True)
        got = [f.result() for f in done if not f.exception() and f.result()]

        cover = None
        item = next((i for i in cat.search(collections=["esa-worldcover"], intersects=geom).items() if "2021" in i.id), None)
        if item is not None:
            try:
                with rasterio.Env(**env), rasterio.open(pc.sign(item.assets["map"].href)) as src, WarpedVRT(
                        src, crs=crs, transform=wide[2], width=wide[1][1], height=wide[1][0], resampling=Resampling.nearest) as v:
                    cover = v.read(1)
            except rasterio.errors.RasterioError:
                pass

    def cells(mask, tr):
        rows, cols = np.nonzero(mask)
        if not len(rows):
            return []
        xs, ys = (np.asarray(v, dtype=float) for v in rasterio.transform.xy(tr, rows, cols))
        half = PIXEL / 2
        lon0, lat0 = warp_xy(crs, "EPSG:4326", list(xs - half), list(ys - half))
        lon1, lat1 = warp_xy(crs, "EPSG:4326", list(xs + half), list(ys + half))
        return [[round(v, 6) for v in c] for c in zip(lat0, lon0, lat1, lon1)]

    def centre(mask, tr):
        """A spot in the marked patch, not between two of them: the marked pixel nearest their middle."""
        rows, cols = np.nonzero(mask)
        if not len(rows):
            return None
        i = np.argmin((rows - rows.mean()) ** 2 + (cols - cols.mean()) ** 2)
        x, y = rasterio.transform.xy(tr, rows[i], cols[i])
        lon, lat = warp_xy(crs, "EPSG:4326", [x], [y])
        return [round(lat[0], 5), round(lon[0], 5)]

    pictures: dict = {}
    for day, around, b, ok in got:
        key = season_of(day)
        if not around and key:
            pictures.setdefault(key, []).append(np.where(ok, ratio(b["B08"], b["B04"]), np.nan))
    with np.errstate(all="ignore"):
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # a pixel cloudy in every picture is NaN, as meant
            seasons = {k: np.nanmedian(np.array(v), 0) for k, v in pictures.items()}
            share, n = every_year(seasons, inside)
    years = {"seasons": n, "from": min((k[0] for k in seasons), default=None), "enough": share is not None}
    if share is not None:
        weak = inside & (np.nan_to_num(share) >= WEAK_SHARE)
        good = inside & (np.nan_to_num(share, nan=1) <= 0.2)
        years |= {"weak_pct": round(100 * float(weak.sum() / inside.sum())), "weak": cells(weak, small[2]),
                  "rest": cells(inside & ~weak, small[2]),
                  "sample": [centre(weak, small[2]), centre(good, small[2])] if weak.any() and good.any() else None}

    pale = {"state": "cloud", "dates": []}
    here = ~geometry_mask([mapping(g)], wide[1], wide[2])
    clear = []
    for day, around, b, ok in sorted((x for x in got if x[1]), key=lambda x: x[0], reverse=True):
        if cover is None or (here & ok).sum() < 0.9 * here.sum():
            continue
        near = (cover == 40) & ok & ~here
        if near.sum() < 500:
            continue
        ndvi = ratio(b["B08"], b["B04"])
        p = paleness(ndvi, ratio(b["B8A"], b["B05"]), near)
        green = near & (ndvi >= GREEN)
        if green.sum() < 200:
            continue
        clear.append((day, float(np.median(ndvi[here & ok])), here & ok & (ndvi >= GREEN) & (p <= np.percentile(p[green], PALE_PCT))))
        if len(clear) == 2:
            break
    if len(clear) == 2:
        both = clear[0][2] & clear[1][2]  # one picture can be wrong: haze looks pale too
        pct = round(100 * float(both.sum() / here.sum()))
        pale = {"state": "bare" if clear[0][1] < GREEN else "pale" if pct >= 10 else "fine", "dates": [c[0].isoformat() for c in clear],
                "pct": pct, "cells": cells(both, wide[2]), "rest": cells(here & ~both, wide[2])}
    return {"years": years, "pale": pale}
