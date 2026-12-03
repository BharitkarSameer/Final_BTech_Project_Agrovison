"""How far to trust the closer look at a field (backend/services/field_deep.py).

1. Weak every year: is a patch that was weak in most seasons up to 2024 weak again in 2025 and 2026?
2. Pale leaves: if two clear pictures agree that a patch is pale, does the next one?

Uses squares of farmland, not surveyed farms, at places spread over Maharashtra.
Run: python -m pipeline.check_field   (downloads about 100 small image cut-outs per place into field_images/, once)
"""
from __future__ import annotations

import json
import math
import pickle
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np

from backend.config import ROOT
from backend.services.field import CLEAR, OFFSET_FROM, STAC
from backend.services.field_deep import (BANDS, GREEN, PALE_PCT, PER_SEASON, SEASONS_NEEDED, WEAK_SHARE, WINDOWS, every_year, paleness, ratio, season_of)

KEEP = ROOT / "field_images"
OUT = ROOT / "data" / "product" / "field_check.json"
PLACES = {"latur": (18.35, 76.60), "akola": (20.75, 77.15), "baramati": (18.12, 74.60), "kolhapur": (16.75, 74.45), "jalna": (19.95, 75.80),
          "nashik": (20.15, 73.95), "solapur": (17.75, 75.75), "nandurbar": (21.45, 74.35), "wardha": (20.85, 78.50),
          "parbhani": (19.30, 76.85), "bhandara": (21.10, 79.75)}
SIZE = 110  # 20 m pixels: 2.2 km
BLOCK = 5  # 100 m, about 2.5 acres


def fetch(name: str) -> None:
    import planetary_computer as pc
    import pystac_client
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    from rasterio.vrt import WarpedVRT
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds

    lat, lon = PLACES[name]
    dy, dx = 1100 / 110574, 1100 / (111320 * math.cos(math.radians(lat)))
    box = (lon - dx, lat - dy, lon + dx, lat + dy)
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="15", GDAL_HTTP_MAX_RETRY="1")
    cat = pystac_client.Client.open(STAC, timeout=20)

    def find(span, cloud):
        days = {}
        for i in sorted(cat.search(collections=["sentinel-2-l2a"], bbox=box, datetime=span, query={"eo:cloud_cover": {"lt": cloud}}).items(),
                        key=lambda i: i.properties["eo:cloud_cover"]):
            days.setdefault(i.datetime.date().isoformat(), i)
        return list(days.values())

    def read(it):
        out = {"date": it.datetime.date().isoformat()}
        try:
            with rasterio.Env(**env):
                for k in (*BANDS, "SCL"):
                    with rasterio.open(pc.sign(it.assets[k].href)) as s:
                        x0, y0 = (math.floor(v / 20) * 20 for v in transform_bounds("EPSG:4326", s.crs, *box)[:2])
                        out[k] = s.read(1, window=from_bounds(x0, y0, x0 + SIZE * 20, y0 + SIZE * 20, s.transform), out_shape=(SIZE, SIZE),
                                        resampling=Resampling.nearest if k == "SCL" else Resampling.average)
                        out["key"] = (s.crs.to_string(), x0, y0)
            return out
        except rasterio.errors.RasterioError:
            return None

    def keep(path, items):
        with ThreadPoolExecutor(8) as ex:
            got = [g for g in ex.map(read, items) if g]
        key = Counter(g["key"] for g in got).most_common(1)[0][0]
        pickle.dump([g for g in got if g["key"] == key], path.open("wb"))
        return key

    if not (KEEP / f"recent_{name}.pkl").exists():
        path = KEEP / f"recent_{name}.pkl"
        key = keep(path, find("2026-09-01/2026-12-03", 50))
        cover = next(i for i in cat.search(collections=["esa-worldcover"], bbox=box).items() if "2021" in i.id)
        with rasterio.Env(**env), rasterio.open(pc.sign(cover.assets["map"].href)) as s, WarpedVRT(
                s, crs=key[0], transform=from_origin(key[1], key[2] + SIZE * 20, 20, 20), width=SIZE, height=SIZE) as v:
            pickle.dump({"s2": {g["date"]: g for g in pickle.load(path.open("rb"))}, "wc": v.read(1)}, path.open("wb"))
    if not (KEEP / f"years_{name}.pkl").exists():
        items = [i for y in range(2018, 2027) for a, b in WINDOWS if f"{y}-{a}" < "2026-12"
                 for i in find(f"{y}-{a}/{y + (b < a)}-{b}", 30)[:PER_SEASON]]
        keep(KEEP / f"years_{name}.pkl", items)
    print(name, "ready", flush=True)


def bands(r: dict, day: str) -> tuple[dict, np.ndarray]:
    off = 1000 if day >= OFFSET_FROM else 0
    return {k: np.clip(r[k].astype("float32") - off, 1, None) for k in BANDS if k in r}, np.isin(r["SCL"], CLEAR) & (r["B04"] > 0)


def blocks(farm):
    for i in range(0, SIZE - BLOCK + 1, BLOCK):
        for j in range(0, SIZE - BLOCK + 1, BLOCK):
            s = np.s_[i:i + BLOCK, j:j + BLOCK]
            if farm[s].all():
                yield s


def check() -> dict:
    marked, everyone, fields, with_patch = [], [], 0, 0
    again, chance, pairs = [], [], 0
    places = {"years": 0, "pale": 0}
    for name in PLACES:
        path = KEEP / f"recent_{name}.pkl"
        if not path.exists():
            continue
        recent = pickle.load(path.open("rb"))
        farm = recent["wc"] == 40
        older = KEEP / f"years_{name}.pkl"
        if older.exists():
            places["years"] += 1
            pics: dict = {}
            for r in pickle.load(older.open("rb")):
                b, ok = bands(r, r["date"])
                key = season_of(date.fromisoformat(r["date"]))
                if key:
                    pics.setdefault(key, []).append(np.where(ok, ratio(b["B08"], b["B04"]), np.nan))
            pics = {k: np.nanmedian(np.array(v), 0) for k, v in pics.items()}
            inside = np.ones((BLOCK, BLOCK), bool)
            for s in blocks(farm):
                old, n = every_year({k: v[s] for k, v in pics.items() if k[0] <= 2024}, inside)
                new = [v[s] - np.nanmedian(v[s]) for k, v in pics.items() if k[0] >= 2025 and np.isfinite(v[s]).mean() >= 0.9 and np.nanmedian(v[s]) >= GREEN]
                if old is None or not new:
                    continue
                weak_now = np.nanmean(new, 0) < -0.05
                patch = old >= WEAK_SHARE
                fields += 1
                with_patch += bool(patch.any())
                everyone += list(weak_now.ravel())
                marked += list(weak_now[patch])
        places["pale"] += 1
        flags = []
        for day, r in sorted(recent["s2"].items()):
            b, ok = bands(r, day)
            near = ok & farm
            if near.sum() < 0.8 * farm.sum():
                continue
            v = ratio(b["B08"], b["B04"])
            p = paleness(v, ratio(b["B8A"], b["B05"]), near)
            green = near & (v >= GREEN)
            if green.sum() >= 200:
                flags.append((green, green & (p <= np.percentile(p[green], PALE_PCT))))
        for (g1, a), (g2, b), (g3, c) in zip(flags, flags[1:], flags[2:]):
            two = a & b & g3
            again += list(c[two])
            chance += list(c[g3])
            pairs += 1
    pct = lambda v: round(100 * float(np.mean(v))) if len(v) else None
    return {"weak": {"places": places["years"], "fields": fields, "with_patch_pct": round(100 * with_patch / max(fields, 1)), "patches": len(marked),
                     "weak_again_pct": pct(marked), "any_patch_pct": pct(everyone), "seasons_needed": SEASONS_NEEDED},
            "pale": {"places": places["pale"], "triples": pairs, "patches": len(again), "pale_again_pct": pct(again), "any_patch_pct": pct(chance)}}


if __name__ == "__main__":
    KEEP.mkdir(exist_ok=True)
    for n in PLACES:
        try:
            fetch(n)
        except Exception as e:  # one place failing should not lose the others
            print(n, "skipped:", type(e).__name__, e, flush=True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        result = check()
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
