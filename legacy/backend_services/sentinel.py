from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from backend.services.cache import sentinel_cache
from backend.services.ndvi_utils import classify_ndvi
from backend.services.weather import fetch_season_climate

BUFFER_DEG = 0.0015  # ~150–160 m each side → ~334 m × 317 m near 18.5°N

# Sentinel-2 L2A Scene Classification (SCL) labels.
# Keep cropland-relevant clear classes only.
SCL_KEEP = {
    4,  # vegetation
    5,  # bare / not vegetated
    7,  # unclassified (often edge pixels; still usable)
}
# Explicitly dropped when present: 3 cloud shadow, 8/9 cloud, 10 cirrus,
# plus 0 nodata, 1 saturated, 2 dark area, 6 water, 11 snow/ice.
MIN_CLEAR_PIXELS = 20
CACHE_VERSION = "scl1"


def _season_dates(season: str, year: int | None = None) -> tuple[date, date]:
    today = date.today()
    year = year or today.year
    s = (season or "Kharif").title()
    if s == "Rabi":
        # Rabi spans calendar years: Nov (year-1) – Mar (year)
        if today.month >= 11:
            return date(year, 11, 1), min(today, date(year + 1, 3, 31))
        return date(year - 1, 11, 1), min(today, date(year, 3, 31))
    if s == "Zaid":
        start = date(year, 3, 1)
        end = date(year, 6, 15)
        return start, min(today, end)
    # Kharif / default
    start = date(year, 6, 1)
    end = date(year, 10, 31)
    if today < start:
        start = date(year - 1, 6, 1)
        end = date(year - 1, 10, 31)
    return start, min(today - timedelta(days=2), end)


def _proxy_indices(lat: float, lon: float, start: date, end: date) -> dict:
    """Weather-based NDVI stand-in if Sentinel COGs cannot be read."""
    climate = fetch_season_climate(lat, lon, start, end) or {}
    rain = climate.get("rainfall_mm") or 400.0
    tmax = climate.get("avg_tmax_c") or 32.0
    ndvi = 0.18 + 0.00045 * rain - 0.008 * max(tmax - 33.0, 0)
    ndvi = float(np.clip(ndvi, 0.08, 0.82))
    evi = float(np.clip(ndvi * 0.85, 0.05, 0.7))
    ndwi = float(np.clip(0.05 + 0.0002 * rain - 0.01 * max(tmax - 30, 0), -0.2, 0.4))
    return {
        "ndvi_mean": round(ndvi, 4),
        "ndvi_max": round(min(ndvi + 0.08, 0.9), 4),
        "ndvi_p90": round(min(ndvi + 0.05, 0.88), 4),
        "evi_mean": round(evi, 4),
        "ndwi_mean": round(ndwi, 4),
        "scene_count": 0,
        "valid_pixel_count": 0,
        "valid_pixel_mean": 0,
        "clear_fraction": None,
        "latest_ndvi": round(ndvi, 4),
        "latest_date": None,
        "source": "proxy",
        "interpretation": classify_ndvi(ndvi),
        "series": [],
        "start": start.isoformat(),
        "end": end.isoformat(),
        "note": "Sentinel scenes unavailable; NDVI estimated from seasonal weather.",
        "cloud_mask": "none",
    }


def _window_bounds(lat: float, lon: float) -> tuple[float, float, float, float]:
    return lon - BUFFER_DEG, lat - BUFFER_DEG, lon + BUFFER_DEG, lat + BUFFER_DEG


def _read_aligned_band(
    asset,
    dst_crs,
    dst_transform,
    dst_shape: tuple[int, int],
    *,
    reflectance: bool,
    resampling,
) -> np.ndarray | None:
    """Read one COG window and reproject it onto the reference 10 m grid."""
    try:
        import rasterio
        from rasterio.warp import reproject, transform_bounds
        from rasterio.windows import from_bounds
    except ImportError:
        return None

    west, south, east, north = _window_bounds_holder["bounds"]
    try:
        with rasterio.open(asset.href) as src:
            minx, miny, maxx, maxy = transform_bounds(
                "EPSG:4326", src.crs, west, south, east, north, densify_pts=0
            )
            window = from_bounds(minx, miny, maxx, maxy, transform=src.transform)
            # Read a slightly padded source window, then warp exactly to dst grid.
            data = src.read(1, window=window, boundless=True, fill_value=0)
            src_transform = src.window_transform(window)

            if reflectance:
                scale = src.scales[0] if src.scales else 0.0001
                if scale in (0, 1):
                    scale = 0.0001
                data = data.astype("float32") * scale
                dst = np.zeros(dst_shape, dtype="float32")
            else:
                data = data.astype("float32")
                dst = np.zeros(dst_shape, dtype="float32")

            reproject(
                source=data,
                destination=dst,
                src_transform=src_transform,
                src_crs=src.crs,
                dst_transform=dst_transform,
                dst_crs=dst_crs,
                resampling=resampling,
            )
            return dst
    except Exception:
        return None


# Filled just before band reads so helper closures stay small.
_window_bounds_holder: dict = {}


def _read_indices_from_item(item, lat: float, lon: float) -> dict | None:
    try:
        import planetary_computer  # noqa: F401
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.warp import transform_bounds
        from rasterio.windows import from_bounds
    except ImportError:
        return None

    signed = item
    try:
        import planetary_computer as pc

        signed = pc.sign(item)
    except Exception:
        pass

    assets = signed.assets
    b04 = assets.get("B04")
    b08 = assets.get("B08") or assets.get("B8A")
    b03 = assets.get("B03")
    b11 = assets.get("B11")
    scl = assets.get("SCL")
    if not b04 or not b08:
        return None

    west, south, east, north = _window_bounds(lat, lon)
    _window_bounds_holder["bounds"] = (west, south, east, north)

    try:
        with rasterio.open(b04.href) as ref:
            minx, miny, maxx, maxy = transform_bounds(
                "EPSG:4326", ref.crs, west, south, east, north, densify_pts=0
            )
            window = from_bounds(minx, miny, maxx, maxy, transform=ref.transform)
            # Snap to whole pixels so shape is stable for warping.
            row_off = int(np.floor(window.row_off))
            col_off = int(np.floor(window.col_off))
            height = max(int(np.ceil(window.height)), 1)
            width = max(int(np.ceil(window.width)), 1)
            from rasterio.windows import Window

            snap = Window(col_off, row_off, width, height)
            dst_transform = ref.window_transform(snap)
            dst_crs = ref.crs
            dst_shape = (height, width)
            red = ref.read(1, window=snap, boundless=True, fill_value=0).astype("float32")
            scale = ref.scales[0] if ref.scales else 0.0001
            if scale in (0, 1):
                scale = 0.0001
            red = red * scale
    except Exception:
        return None

    nir = _read_aligned_band(
        b08, dst_crs, dst_transform, dst_shape, reflectance=True, resampling=Resampling.bilinear
    )
    if nir is None:
        return None

    green = (
        _read_aligned_band(
            b03, dst_crs, dst_transform, dst_shape, reflectance=True, resampling=Resampling.bilinear
        )
        if b03
        else None
    )
    swir = (
        _read_aligned_band(
            b11, dst_crs, dst_transform, dst_shape, reflectance=True, resampling=Resampling.bilinear
        )
        if b11
        else None
    )

    # Reflectance validity on the 10 m Red/NIR grid.
    valid = (red > 0) & (red < 1) & (nir > 0) & (nir < 1)

    total_pixels = int(red.size)
    scl_used = False
    if scl is not None:
        scl_arr = _read_aligned_band(
            scl, dst_crs, dst_transform, dst_shape, reflectance=False, resampling=Resampling.nearest
        )
        if scl_arr is not None:
            scl_int = np.rint(scl_arr).astype("int16")
            clear = np.isin(scl_int, list(SCL_KEEP))
            valid &= clear
            scl_used = True

    clear_count = int(np.count_nonzero(valid))
    if clear_count < MIN_CLEAR_PIXELS:
        return None

    red_c = red[valid]
    nir_c = nir[valid]
    ndvi_pix = (nir_c - red_c) / (nir_c + red_c + 1e-6)
    ndvi = float(np.nanmean(ndvi_pix))

    if green is not None:
        green_c = green[valid]
        # Prefer real green; if a pixel green is ~0, substitute red for that pixel.
        green_use = np.where(green_c > 1e-6, green_c, red_c)
    else:
        green_use = red_c
    evi_pix = 2.5 * (nir_c - red_c) / (nir_c + 6.0 * red_c - 7.5 * green_use + 1.0)
    evi = float(np.nanmean(evi_pix))

    ndwi = None
    if green is not None:
        green_c = green[valid]
        ok = green_c > 1e-6
        if np.count_nonzero(ok) >= MIN_CLEAR_PIXELS:
            g = green_c[ok]
            n = nir_c[ok]
            ndwi = float(np.nanmean((g - n) / (g + n + 1e-6)))

    ndmi = None
    if swir is not None:
        swir_c = swir[valid]
        ok = swir_c > 1e-6
        if np.count_nonzero(ok) >= MIN_CLEAR_PIXELS:
            n = nir_c[ok]
            s = swir_c[ok]
            ndmi = float(np.nanmean((n - s) / (n + s + 1e-6)))

    if ndvi != ndvi:  # NaN guard
        return None

    props = item.properties
    return {
        "date": props.get("datetime", "")[:10],
        "cloud": props.get("eo:cloud_cover"),
        "ndvi": float(ndvi),
        "evi": float(evi),
        "ndwi": float(ndwi) if ndwi is not None else None,
        "ndmi": float(ndmi) if ndmi is not None else None,
        "valid_pixels": clear_count,
        "total_pixels": total_pixels,
        "clear_fraction": round(clear_count / total_pixels, 4) if total_pixels else None,
        "cloud_mask": "scl" if scl_used else "reflectance-only",
    }


def fetch_sentinel_indices(
    lat: float,
    lon: float,
    season: str = "Kharif",
    year: int | None = None,
    date_start: date | None = None,
    date_end: date | None = None,
) -> dict:
    if date_start is None or date_end is None:
        date_start, date_end = _season_dates(season, year)

    # CACHE_VERSION busts older averages that ignored SCL.
    key = f"{CACHE_VERSION}:{round(lat, 4)}:{round(lon, 4)}:{date_start}:{date_end}"
    cached = sentinel_cache.get(key)
    if cached:
        return cached

    try:
        import planetary_computer
        import pystac_client
    except ImportError:
        result = _proxy_indices(lat, lon, date_start, date_end)
        sentinel_cache.set(key, result)
        return result

    try:
        catalog = pystac_client.Client.open(
            "https://planetarycomputer.microsoft.com/api/stac/v1",
            modifier=planetary_computer.sign_inplace,
        )
        search = catalog.search(
            collections=["sentinel-2-l2a"],
            bbox=[lon - BUFFER_DEG, lat - BUFFER_DEG, lon + BUFFER_DEG, lat + BUFFER_DEG],
            datetime=f"{date_start.isoformat()}/{date_end.isoformat()}",
            max_items=20,
        )
        items = [
            it
            for it in search.items()
            if (it.properties.get("eo:cloud_cover") or 100) < 45
        ]
        items.sort(key=lambda it: it.properties.get("eo:cloud_cover") or 100)
    except Exception:
        result = _proxy_indices(lat, lon, date_start, date_end)
        sentinel_cache.set(key, result)
        return result

    series = []
    for item in items[:8]:
        row = _read_indices_from_item(item, lat, lon)
        if row and row["ndvi"] == row["ndvi"]:
            series.append(row)

    if not series:
        result = _proxy_indices(lat, lon, date_start, date_end)
        sentinel_cache.set(key, result)
        return result

    ndvis = np.array([s["ndvi"] for s in series], dtype=float)
    evis = np.array([s["evi"] for s in series], dtype=float)
    ndwis = np.array([s["ndwi"] for s in series if s.get("ndwi") is not None], dtype=float)
    latest = sorted(series, key=lambda s: s["date"] or "")[-1]
    valid_counts = [int(s.get("valid_pixels") or 0) for s in series]
    total_counts = [int(s.get("total_pixels") or 0) for s in series]
    valid_sum = int(sum(valid_counts))
    total_sum = int(sum(total_counts))
    clear_fraction = round(valid_sum / total_sum, 4) if total_sum else None
    mask_modes = {s.get("cloud_mask") for s in series}
    cloud_mask = "scl" if "scl" in mask_modes else "reflectance-only"

    note = (
        f"NDVI uses clear 10 m pixels only (SCL keeps vegetation/bare/unclassified; "
        f"drops cloud, shadow, cirrus). "
        f"{valid_sum} clear pixels across {len(series)} scene(s)"
        + (f", clear fraction {clear_fraction}." if clear_fraction is not None else ".")
    )

    result = {
        "ndvi_mean": round(float(np.mean(ndvis)), 4),
        "ndvi_max": round(float(np.max(ndvis)), 4),
        "ndvi_p90": round(float(np.percentile(ndvis, 90)), 4),
        "evi_mean": round(float(np.mean(evis)), 4),
        "ndwi_mean": round(float(np.mean(ndwis)), 4) if ndwis.size else None,
        "scene_count": len(series),
        "valid_pixel_count": valid_sum,
        "valid_pixel_mean": round(float(np.mean(valid_counts)), 1) if valid_counts else 0,
        "clear_fraction": clear_fraction,
        "latest_ndvi": round(float(latest["ndvi"]), 4),
        "latest_date": latest["date"],
        "source": "sentinel-2-l2a",
        "interpretation": classify_ndvi(float(latest["ndvi"])),
        "series": series,
        "start": date_start.isoformat(),
        "end": date_end.isoformat(),
        "note": note,
        "cloud_mask": cloud_mask,
    }
    sentinel_cache.set(key, result)
    return result
