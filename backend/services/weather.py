"""Seven-day forecast and rain compared with the last ten years, from Open-Meteo (no key)."""
from __future__ import annotations

import time
from datetime import date, timedelta

import requests

FORECAST = "https://api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
YEARS = 10
HEAVY_MM = 64.5  # India Meteorological Department: "heavy rainfall" in 24 hours
HOT_C, COLD_C = 40, 10  # IMD starting points for heat wave and cold wave in the plains
SPRAY_WIND = 15  # km/h, a common upper limit for spraying
_kept: dict[tuple, tuple[float, dict]] = {}


def _get(url: str, params: dict, keep_s: int) -> dict:
    key = (url, *sorted(params.items()))
    hit = _kept.get(key)
    if hit and time.time() - hit[0] < keep_s:
        return hit[1]
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    if len(_kept) > 500:
        _kept.clear()
    _kept[key] = (time.time(), r.json())
    return _kept[key][1]


def alerts(days: list[dict]) -> list[dict]:
    """Plain rules on the forecast. Each returns a key the page translates."""
    out = []
    heavy = next((d for d in days if d["rain"] >= HEAVY_MM), None)
    if heavy:
        out.append({"key": "heavy", "date": heavy["date"], "value": round(heavy["rain"])})
    wet = next((d for d in days[:3] if d["rain"] >= 5), None)
    if wet:
        out.append({"key": "hold", "date": wet["date"], "value": round(wet["rain"])})
    elif sum(d["rain"] for d in days) < 5:
        out.append({"key": "dry", "date": days[-1]["date"], "value": round(sum(d["rain"] for d in days))})
    hot = max(days, key=lambda d: d["max"])
    cold = min(days, key=lambda d: d["min"])
    if hot["max"] >= HOT_C:
        out.append({"key": "heat", "date": hot["date"], "value": round(hot["max"])})
    if cold["min"] <= COLD_C:
        out.append({"key": "cold", "date": cold["date"], "value": round(cold["min"])})
    return out


def _same_day(d: date, year: int) -> date:
    return d.replace(year=year, day=28) if (d.month, d.day) == (2, 29) else d.replace(year=year)


def rain_total(series: dict[str, float], a: date, b: date) -> float | None:
    vals = [series.get((a + timedelta(i)).isoformat()) for i in range((b - a).days + 1)]
    known = [v for v in vals if v is not None]
    return sum(known) if vals and len(known) >= 0.95 * len(vals) else None


def wetness(top: dict, root: dict) -> dict | None:
    """The newest day against the same days in earlier years. From a weather model: it describes the area, not one field."""
    last = max((d for d, v in root.items() if v is not None), default=None)
    if last is None or top.get(last) is None:
        return None
    day = date.fromisoformat(last)

    def count(series):
        past = [series.get(_same_day(day, day.year - b).isoformat()) for b in range(1, YEARS + 1)]
        past = [v for v in past if v is not None]
        wetter = sum(v > series[last] for v in past)
        share = wetter / len(past) if len(past) >= 8 else None
        return None if share is None else {"class": "drier" if share >= 0.8 else "wetter" if share <= 0.2 else "usual", "wetter_years": wetter, "years": len(past)}

    a, b = count(top), count(root)
    return {"date": last, "top": a, "root": b} if a and b else None


def soil_moisture(lat: float, lon: float, today: date) -> dict | None:
    d = _get(ARCHIVE, {"latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata", "models": "era5_land",  # one model for all years
                       "start_date": date(today.year - YEARS - 1, 1, 1).isoformat(), "end_date": (today - timedelta(1)).isoformat(),
                       "daily": "soil_moisture_0_to_7cm_mean,soil_moisture_7_to_28cm_mean"}, 43200)["daily"]
    out = wetness(dict(zip(d["time"], d["soil_moisture_0_to_7cm_mean"])), dict(zip(d["time"], d["soil_moisture_7_to_28cm_mean"])))
    return out if out and (today - date.fromisoformat(out["date"])).days <= 14 else None


def report(lat: float, lon: float, sowing: date | None, today: date | None = None) -> dict:
    today = today or date.today()
    lat, lon = round(lat, 1), round(lon, 1)  # about 10 km: enough for weather, vague about the farm
    at = {"latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata"}
    f = _get(FORECAST, {**at, "past_days": 14, "forecast_days": 8,
                        "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min,wind_speed_10m_max"}, 3600)["daily"]
    rows = [{"date": d, "rain": f["precipitation_sum"][i], "chance": f["precipitation_probability_max"][i],
             "max": f["temperature_2m_max"][i], "min": f["temperature_2m_min"][i], "wind": f["wind_speed_10m_max"][i]}
            for i, d in enumerate(f["time"])]
    days = [r for r in rows if r["date"] >= today.isoformat() and None not in (r["rain"], r["max"], r["min"], r["wind"])][:7]
    for i, d in enumerate(days):
        nxt = days[i + 1]["rain"] if i + 1 < len(days) else 0
        d["spray"] = d["rain"] < 1 and nxt < 5 and d["wind"] < SPRAY_WIND
    out = {"lat": lat, "lon": lon, "days": days, "alerts": alerts(days) if days else [], "rain": None, "soil": None}
    try:
        out["soil"] = soil_moisture(lat, lon, today)
    except (requests.RequestException, KeyError, ValueError):
        pass  # an extra; the forecast matters more

    # Rain since sowing if the crop is in the ground, otherwise the last 30 days.
    end = today - timedelta(1)
    since_sowing = bool(sowing and 10 <= (end - sowing).days <= 330)
    start = sowing if since_sowing else end - timedelta(29)
    try:
        a = _get(ARCHIVE, {**at, "start_date": date(start.year - YEARS, 1, 1).isoformat(),
                           "end_date": (today - timedelta(3)).isoformat(), "daily": "precipitation_sum"}, 43200)["daily"]
    except requests.RequestException:
        return out  # the forecast is still worth showing
    series = dict(zip(a["time"], a["precipitation_sum"]))
    past = []
    for back in range(1, YEARS + 1):
        s = _same_day(start, start.year - back)
        v = rain_total(series, s, s + (end - start))
        if v is not None:
            past.append(v)
    for r in rows:  # the archive runs a few days late; the forecast service covers the gap
        if r["date"] < today.isoformat() and series.get(r["date"]) is None:
            series[r["date"]] = r["rain"]
    now = rain_total(series, start, end)
    if now is not None and len(past) >= 8:
        normal = sum(past) / len(past)
        out["rain"] = {"from": start.isoformat(), "to": end.isoformat(), "since_sowing": since_sowing, "mm": round(now),
                       "normal_mm": round(normal), "years": len(past),
                       # In the dry months the normal is almost nothing and a percentage would mislead.
                       "pct": round(100 * (now / normal - 1)) if normal >= 30 else None}
    return out
