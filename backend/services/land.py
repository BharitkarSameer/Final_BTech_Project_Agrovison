"""What can be said about one piece of land before anything is sown: past seasons, rain, slope and water nearby.

Each part was tried on real places in pipeline/check_land.py. Two were left out because they did not hold up:
the kind of soil (SoilGrids was no better than one guess for every place) and low spots inside a field
(three height maps put them in different corners).
"""
from __future__ import annotations

import hashlib
import math
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, timedelta
from statistics import median

from backend.services.field import CLEAR, MAX_ACRES, MIN_ACRES, OFFSET_FROM, STAC, FieldError, _busy, acres, readers, signed

# When a crop of each season usually stands green. Nothing grows green on farmland in April and May without watering.
WINDOWS = {"monsoon": ("09-25", "11-10"), "winter": ("12-10", "02-10"), "summer": ("04-01", "05-20")}
FIRST_YEAR = 2018
PER_SEASON = 3
GREEN, BARE = 0.4, 0.3  # middle greenness of the field in the greenest picture of a season
TIME_LIMIT = 80  # seconds for all pictures; what has arrived by then is used
QUIET = 5  # seconds without a new picture
SLOPE_BOX = 150  # metres: the height map has 30 m pixels, so a small field is read with the land next to it
DIRECTION_FROM = 2.0  # percent; on flatter land the height maps disagree about which way it falls
WATER_M = 3000
WATER_PIXELS = 4  # 30 m pixels: smaller specks are often mistakes
RAINY = 2.5  # mm: what the India Meteorological Department counts as a rainy day
SPELL = 14  # days without a rainy day
MONSOON = ("06-01", "09-30")
SPELLS_FROM = "06-20"  # before this the monsoon may simply not have arrived
COMPASS = ("n", "ne", "e", "se", "s", "sw", "w", "nw")
SOURCES = {
    "land_dem": {"title": "Copernicus DEM GLO-30, height of the land every 30 m", "publisher": "European Space Agency, read through Microsoft Planetary Computer",
                 "url": "https://planetarycomputer.microsoft.com/dataset/cop-dem-glo-30"},
    "land_water": {"title": "Global Surface Water, months with water in 2021", "publisher": "European Commission Joint Research Centre, read through Microsoft Planetary Computer",
                   "url": "https://planetarycomputer.microsoft.com/dataset/jrc-gsw"},
    "land_rain": {"title": "Historical weather, daily rain and evaporation", "publisher": "Open-Meteo, from ECMWF weather records", "url": "https://open-meteo.com/en/docs/historical-weather-api"},
    "land_slope": {"title": "In situ moisture conservation in diverse rainfed agro-ecologies, Indian Farming 72 (08), 2022", "publisher": "Indian Council of Agricultural Research (ICAR)",
                   "url": "https://epubs.icar.org.in/index.php/IndFarm/article/download/131367/48714/344600"},
    "land_hand": {"title": "Texture: ribbon method, field exercise P01b", "publisher": "Global Soil Partnership, Food and Agriculture Organization of the UN (FAO)",
                  "url": "https://www.fao.org/fileadmin/user_upload/GSP/GSDP/Field_exercises/New_format_EN/P01b-Texture-Ribbon-EN.pdf"},
}
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_CONNECTTIMEOUT="6", GDAL_HTTP_TIMEOUT="12", GDAL_HTTP_LOW_SPEED_TIME="4", GDAL_HTTP_LOW_SPEED_LIMIT="1000",
           GDAL_HTTP_MAX_RETRY="2", GDAL_HTTP_RETRY_DELAY="0.5")  # a connection that stalls is dropped and asked again


_small = ThreadPoolExecutor(6, "land-small")  # slope and water, so that they do not queue behind the past seasons
_kept: dict[str, dict] = {}  # past seasons do not change within a day
_at: dict[str, dict] = {}  # how far a reading has come, for the progress bar


def _key(corners) -> str:
    """A fingerprint, so that the corners themselves are not kept."""
    return hashlib.sha256(f"{date.today()} {[(round(a, 6), round(b, 6)) for a, b in corners]}".encode()).hexdigest()


def progress(corners) -> dict:
    """Pictures read so far. 'of' stays 0 while the list of pictures is still being made."""
    return dict(_at.get(_key(corners)) or {"done": 0, "of": 0})


def past(corners: list[tuple[float, float]]) -> dict:
    key = _key(corners)
    if key not in _kept:
        _at[key] = {"done": 0, "of": 0}
        try:
            out = years(corners, at=_at[key])
        finally:
            _at.pop(key, None)
        if len(_kept) > 200:
            _kept.clear()
        _kept[key] = out
    return _kept[key]


def compass(east: float, north: float) -> str:
    return COMPASS[round(math.degrees(math.atan2(east, north)) / 45) % 8]


def season_of(d: date) -> tuple[int, str] | None:
    """A winter crop belongs to the year it was sown in, and the summer after it to its own year."""
    md = f"{d:%m-%d}"
    for name, (a, b) in WINDOWS.items():
        if a <= md <= b:
            return d.year, name
        if a > b and (md >= a or md <= b):
            return d.year - (md <= b), name
    return None


def state(v: float) -> str:
    return "green" if v >= GREEN else "thin" if v >= BARE else "bare"


def _check(corners):
    from shapely.geometry import Polygon

    poly = Polygon([(lon, lat) for lat, lon in corners])
    if not poly.is_valid:
        raise FieldError("crossed")
    if not MIN_ACRES <= acres(corners) <= MAX_ACRES:
        raise FieldError("size")
    return poly


# ---------- past seasons ----------

def history(values: dict[tuple[int, str], float]) -> dict:
    """values: greenness per season. Counts the green ones, and sets the newest season against the same season before."""
    rows = [{"year": y, "season": s, "green": round(v, 2), "state": state(v)} for (y, s), v in sorted(values.items(), key=lambda kv: (kv[0][0], list(WINDOWS).index(kv[0][1])))]
    count = {s: {"green": sum(r["state"] == "green" for r in rows if r["season"] == s), "of": sum(r["season"] == s for r in rows)} for s in WINDOWS}
    often = lambda s: count[s]["of"] >= 4 and count[s]["green"] / count[s]["of"] >= 0.6
    rare = lambda s: count[s]["of"] >= 4 and count[s]["green"] / count[s]["of"] <= 0.25
    found = None
    if often("summer") and often("winter") and often("monsoon"):
        found = "always"
    elif often("summer"):
        found = "summer"
    elif often("winter"):
        found = "winter" if rare("summer") else "winterSome"
    elif count["monsoon"]["green"] and not rare("monsoon") and rare("winter") and rare("summer"):
        found = "monsoon"
    elif rare("monsoon") and rare("winter") and rare("summer"):
        found = "never"
    elif any(count[s]["of"] >= 4 for s in WINDOWS):
        found = "mixed"
    latest = None
    if rows:
        last = max(rows, key=lambda r: (r["year"] + (r["season"] == "winter"), {"winter": 0, "summer": 1, "monsoon": 2}[r["season"]]))
        before = sorted(r["green"] for r in rows if r["season"] == last["season"] and r["year"] < last["year"])
        if len(before) >= 5:
            usual = median(before)
            low = sum(b < last["green"] for b in before) <= len(before) / 4
            high = sum(b > last["green"] for b in before) <= len(before) / 4
            latest = {"year": last["year"], "season": last["season"], "green": last["green"], "usual": round(usual, 2), "of": len(before),
                      "class": "weaker" if low and usual - last["green"] >= 0.1 else "greener" if high and last["green"] - usual >= 0.1 else "similar"}
    return {"rows": rows, "count": count, "finding": found, "latest": latest}


def spans(today: date) -> list[tuple[date, date]]:
    out = []
    for y in range(FIRST_YEAR, today.year + 1):
        for a, b in WINDOWS.values():
            lo, hi = date.fromisoformat(f"{y}-{a}"), date.fromisoformat(f"{y + (b < a)}-{b}")
            if lo < today:
                out.append((lo, min(hi, today)))
    return out


def years(corners: list[tuple[float, float]], today: date | None = None, at: dict | None = None) -> dict:
    import numpy as np
    import pystac_client
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import geometry_mask
    from rasterio.warp import transform_geom
    from rasterio.windows import from_bounds
    from shapely.geometry import mapping, shape

    poly = _check(corners)
    today = today or date.today()
    geom = mapping(poly)
    with _busy:
        started = time.monotonic()
        cat = pystac_client.Client.open(STAC, timeout=20)

        def find(span):
            days = {}
            for i in sorted(cat.search(collections=["sentinel-2-l2a"], intersects=geom, query={"eo:cloud_cover": {"lt": 40}}, limit=200,
                                       datetime=f"{span[0].isoformat()}/{span[1].isoformat()}").items(), key=lambda i: i.properties["eo:cloud_cover"]):
                days.setdefault(i.datetime.date(), i)
            return list(days.values())[:PER_SEASON]

        def read(it):
            try:
                with rasterio.Env(**ENV):
                    with rasterio.open(signed(it.assets["B04"].href)) as src:
                        g = shape(transform_geom("EPSG:4326", src.crs, geom))
                        win = from_bounds(*g.bounds, src.transform).round_offsets().round_lengths().intersection(rasterio.windows.Window(0, 0, src.width, src.height))
                        tr, box = src.window_transform(win), src.window_bounds(win)
                        red = src.read(1, window=win).astype("float32")
                    with rasterio.open(signed(it.assets["B08"].href)) as src:
                        nir = src.read(1, window=win).astype("float32")
                    with rasterio.open(signed(it.assets["SCL"].href)) as src:
                        scl = src.read(1, window=from_bounds(*box, src.transform), out_shape=red.shape, resampling=Resampling.nearest)
                inside = ~geometry_mask([mapping(g)], red.shape, tr)
                mine = inside & np.isin(scl, CLEAR) & (red > 0) & (nir > 0)
                if not inside.any() or mine.sum() < 0.7 * inside.sum():
                    return None
                day = it.datetime.date()
                if day.isoformat() >= OFFSET_FROM:
                    red, nir = np.clip(red - 1000, 1, None), np.clip(nir - 1000, 1, None)
                return day, float(np.median(((nir - red) / (nir + red))[mine]))
            except ValueError:  # the field lies on the edge of this picture
                return None

        with ThreadPoolExecutor(6) as ex:
            found = list(ex.map(find, spans(today)))
        jobs = [items[n] for n in range(PER_SEASON) for items in found if len(items) > n]  # one for every season first, in case time runs out
        at = at if at is not None else {}
        at.update(done=0, of=len(jobs))

        def one_more(_):
            at["done"] += 1

        waiting = [readers.submit(read, j) for j in jobs]
        for f in waiting:
            f.add_done_callback(one_more)
        season = lambda item: season_of(item.datetime.date())
        done, quiet = set(), time.monotonic()
        while time.monotonic() < started + TIME_LIMIT:
            now, rest = wait(waiting, timeout=1)
            if len(now) > len(done):
                done, quiet = now, time.monotonic()
            # Some requests hang. They are not worth waiting for once every season has been read at least once.
            whole = {season(j) for j, f in zip(jobs, waiting) if f in done and not f.exception() and f.result()} >= {season(j) for j in jobs}
            if not rest or time.monotonic() - quiet > (QUIET if whole else 3 * QUIET):
                break
        for f in waiting:
            f.cancel()
        got = [f.result() for f in done if not f.exception() and f.result()]
    if len(got) < len(jobs) / 2 and sum(f not in done or f.exception() is not None for f in waiting) > len(jobs) / 2:
        raise RuntimeError("most pictures did not arrive")
    if not got:
        raise FieldError("cloud")
    values: dict = {}
    for day, v in got:
        key = season_of(day)
        if key:
            values[key] = max(v, values.get(key, -1))
    return history(values) | {"pictures": len(got), "from": min(d for d, _ in got).isoformat(), "to": max(d for d, _ in got).isoformat()}


# ---------- slope and water ----------

def plane(z, dx: float, dy: float) -> dict:
    """The flat sheet that fits the heights best. Rows run from north to south."""
    import numpy as np

    # On a full grid east and north are independent, so each has its own simple fit.
    rows, cols = np.indices(z.shape)
    x, y = (cols - cols.mean()) * dx, (rows.mean() - rows) * dy
    east, north = float((x * z).sum() / (x * x).sum()), float((y * z).sum() / (y * y).sum())
    pct = 100 * math.hypot(east, north)
    return {"pct": round(pct, 1), "falls": compass(-east, -north) if pct >= DIRECTION_FROM else None, "height": round(float(z.mean())),
            "class": "flat" if pct < 1 else "gentle" if pct < 3 else "sloping" if pct < 8 else "steep"}


def nearest_water(months, dx: float, dy: float) -> dict:
    """months: how many months of the year each pixel held water, the field in the middle."""
    import numpy as np
    from rasterio.features import sieve

    h, w = months.shape
    rows, cols = np.indices(months.shape)
    east, north = (cols + 0.5 - w / 2) * dx, (h / 2 - rows - 0.5) * dy
    far = np.hypot(east, north)

    def pick(mask):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # it asks for a place on the map, which counting neighbours does not need
            mask = sieve(mask.astype("uint8"), WATER_PIXELS, connectivity=8) == 1
        mask &= far <= WATER_M
        if not mask.any():
            return None
        i = np.unravel_index(np.where(mask, far, np.inf).argmin(), far.shape)
        return {"m": int(round(far[i], -2)) or 100, "to": compass(east[i], north[i])}

    held = np.where((months >= 1) & (months <= 12), months, 0)
    return {"some": pick(held >= 3), "all_year": pick(held >= 11), "within_m": WATER_M}


def _window(item, asset: str, box):
    import rasterio
    from rasterio.windows import from_bounds

    with rasterio.Env(**ENV), rasterio.open(signed(item.assets[asset].href)) as src:
        return src.read(1, window=from_bounds(*box, src.transform).round_offsets().round_lengths(), boundless=True, fill_value=0).astype("float32")


def box_around(lat: float, lon: float, m: float):
    dy, dx = m / 110574, m / (111320 * math.cos(math.radians(lat)))
    return lon - dx, lat - dy, lon + dx, lat + dy


def terrain(corners: list[tuple[float, float]]) -> tuple[dict | None, dict | None]:
    """Slope from the Copernicus height map, water from the European Commission's record of surface water."""
    import pystac_client

    poly = _check(corners)
    c = poly.centroid
    x0, y0, x1, y1 = box_around(c.y, c.x, SLOPE_BOX / 2)
    a0, b0, a1, b1 = poly.bounds
    cat = pystac_client.Client.open(STAC, timeout=20)
    kx, ky = 111320 * math.cos(math.radians(c.y)), 110574

    def one(collection, asset, box, work):
        try:
            item = next(cat.search(collections=[collection], bbox=(c.x, c.y, c.x, c.y)).items())
            z = _window(item, asset, box)
            return work(z, (box[2] - box[0]) * kx / z.shape[1], (box[3] - box[1]) * ky / z.shape[0])
        except Exception:  # one source being away should not lose the other
            return None

    slope = _small.submit(one, "cop-dem-glo-30", "data", (min(x0, a0), min(y0, b0), max(x1, a1), max(y1, b1)), plane)
    water = _small.submit(one, "jrc-gsw", "seasonality", box_around(c.y, c.x, WATER_M + 200), nearest_water)
    return slope.result(), water.result()


# ---------- rain ----------

def rain(days: dict[str, tuple[float, float]], today: date) -> dict | None:
    """days: evaporation and rain per day. The monsoon of each full year, its longest dry spell, and the dry half of the year."""
    def span(a: str, b: str):
        d, end = date.fromisoformat(a), date.fromisoformat(b)
        out = []
        while d <= end:
            out.append((d, days.get(d.isoformat())))
            d += timedelta(1)
        return out

    rows = []
    for y in sorted({int(k[:4]) for k in days}):
        season = span(f"{y}-{MONSOON[0]}", f"{y}-{MONSOON[1]}")
        if any(v is None for _, v in season):
            continue
        longest, run, start = 0, 0, None
        for d, v in season:
            if f"{d:%m-%d}" < SPELLS_FROM:
                continue
            run = run + 1 if v[1] < RAINY else 0
            if run > longest:
                longest, start = run, d - timedelta(run - 1)
        rows.append({"year": y, "mm": round(sum(v[1] for _, v in season)), "spell": longest, "spell_from": start.isoformat() if start else None})
    rows = rows[-11:]
    if len(rows) < 8:
        return None
    past = [r for r in rows if r["year"] < today.year][-10:]
    usual = median(r["mm"] for r in past)
    this = next((r for r in rows if r["year"] == today.year), None)
    dry = []
    for y in range(past[0]["year"], past[-1]["year"]):
        s = [v for _, v in span(f"{y}-11-01", f"{y + 1}-05-31")]
        if all(v is not None for v in s):
            dry.append((sum(v[1] for v in s), sum(v[0] for v in s)))
    long = [r for r in past if r["spell"] >= SPELL]
    return {"rows": rows, "usual": round(usual), "years": len(past), "driest": min(past, key=lambda r: r["mm"]), "wettest": max(past, key=lambda r: r["mm"]),
            "this": this and {**this, "pct": round(100 * this["mm"] / usual - 100)}, "spell_days": SPELL, "spells": len(long),
            "longest": max(past, key=lambda r: r["spell"]),
            "dry_half": {"rain": round(median(a for a, _ in dry)), "takes": round(median(b for _, b in dry))} if dry else None}


def about(corners: list[tuple[float, float]], today: date | None = None) -> dict:
    from backend.services import roadmap

    poly = _check(corners)
    today = today or date.today()

    def weather_part():
        try:
            past, _ = roadmap._sky(poly.centroid.y, poly.centroid.x, today)
            return rain(past, today)
        except Exception:  # the rest of the page does not need it
            return None

    with ThreadPoolExecutor(1) as ex:
        r = ex.submit(weather_part)
        slope, water = terrain(corners)
        return {"slope": slope, "water": water, "rain": r.result(), "sources": SOURCES}


_about: dict[str, dict] = {}


def kept(corners: list[tuple[float, float]]) -> dict:
    """about(), remembered for the day, so that the report does not read the same land again."""
    key = _key(corners)
    if key not in _about:
        out = about(corners)
        if not (out["slope"] and out["water"] and out["rain"]):
            return out  # something did not answer; ask again next time
        if len(_about) > 200:
            _about.clear()
        _about[key] = out
    return _about[key]


def known(corners: list[tuple[float, float]]) -> dict | None:
    """The past seasons of this land, if they were read today."""
    return _kept.get(_key(corners))
