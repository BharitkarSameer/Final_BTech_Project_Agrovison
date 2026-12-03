"""Crop ranking and yield lookup. Reads data/product/cropsense.json; needs no network and no model file."""
from __future__ import annotations

import json
import math
from functools import lru_cache

from backend.config import DISTRICTS_GEOJSON, MANIFEST_PATH, PRODUCT_PATH

SEASONS = ("Kharif", "Rabi", "Summer", "Annual")
WATER = ("rainfed", "limited", "assured")
# Chosen by judgement, tested for sensitivity in pipeline/check_ranking.py.
WEIGHTS = {"local": 0.40, "yield": 0.25, "stable": 0.20, "water": 0.15}


@lru_cache(maxsize=1)
def product() -> dict:
    return json.loads(PRODUCT_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _centres() -> dict[str, tuple[float, float]]:
    shapes = json.loads(DISTRICTS_GEOJSON.read_text(encoding="utf-8"))["features"]
    return {f["properties"]["district"]: (f["properties"]["lat"], f["properties"]["lon"]) for f in shapes}


def centre(district: str) -> tuple[float, float]:
    return _centres()[district]


def water_need(irr_share: float, season: str) -> str:
    """How much the crop leans on irrigation here: share of its area that farmers irrigate."""
    if season == "Summer" or irr_share >= 0.6:
        return "high"
    return "medium" if irr_share >= 0.2 else "low"


def parts(r: dict, water: str) -> dict[str, float]:
    """Four scores from 0 to 1."""
    # Established locally: 0.1% of the season's area scores near 0, 20% or more scores 1 (log scale).
    local = min(1.0, math.log(1 + r["share"] / 0.002) / math.log(101))
    if r["tier"] == "field":
        local *= min(1.0, r["years_used"] / 7)
        yld = min(1.0, max(0.0, (r["yield"] / r["state_yield"] - 0.6) / 0.8))
        stable = r["good_years"] / r["years_10"] if r["years_10"] else 0.5
    else:
        yld = stable = 0.5  # no district yield series: neutral, never a bonus
    need = water_need(r["irr_share"], r["season"])
    fit = {"rainfed": {"low": 1.0, "medium": 0.5, "high": 0.0},
           "limited": {"low": 1.0, "medium": 1.0, "high": 0.4},
           "assured": {"low": 1.0, "medium": 1.0, "high": 1.0}}[water][need]
    return {"local": local, "yield": yld, "stable": stable, "water": fit}


def ph_check(crop: str, ph: float | None) -> str | None:
    rng = product()["crops"][crop]["ph"]
    if ph is None or not rng:
        return None
    lo, olo, ohi, hi = rng
    return "outside" if ph < lo or ph > hi else "ideal" if olo <= ph <= ohi else "tolerable"


def evidence(r: dict) -> str:
    if r["tier"] == "horticulture" or r["standing"]:
        return "limited"
    return "strong" if r["years_used"] >= 6 and r["area_ha"] >= 5000 else "moderate"


def public(r: dict, p: dict[str, float], ph: float | None, weights=WEIGHTS) -> dict:
    total = 100 * sum(weights[k] * p[k] for k in weights) / sum(weights.values())
    check = ph_check(r["crop"], ph)
    if check == "outside":
        total *= 0.5
    score = round(total)
    return {
        **{k: v for k, v in r.items() if k != "history"},
        "score": score,
        "fit": "strong" if score >= 70 else "good" if score >= 50 else "possible",
        "parts": {k: round(100 * v) for k, v in p.items()},
        "water_need": water_need(r["irr_share"], r["season"]),
        "ph_check": check,
        "evidence": evidence(r),
    }


def recommend(district: str, season: str, water: str = "limited", ph: float | None = None, weights=WEIGHTS) -> dict:
    rows = [r for r in product()["records"] if r["district"] == district and r["season"] == season]
    ranked, needs_water = [], []
    for r in rows:
        item = public(r, parts(r, water), ph, weights)
        # With rain only, a crop farmers here normally irrigate is not a recommendation.
        (needs_water if water == "rainfed" and item["water_need"] == "high" else ranked).append(item)
    ranked.sort(key=lambda x: (-x["score"], -x["area_ha"]))
    return {
        "district": district, "season": season, "water": water, "ph": ph,
        "crops": ranked, "needs_irrigation": sorted(r["crop"] for r in needs_water),
        "satellite": product()["satellite"].get(district),
        "soil": product()["soil"].get(district),
        "period": product()["window_years"],
    }


def crop_detail(district: str, crop: str, season: str) -> dict | None:
    for r in product()["records"]:
        if (r["district"], r["crop"], r["season"]) == (district, crop, season):
            return {**r, "water_need": water_need(r["irr_share"], season), "evidence": evidence(r),
                    "ph_range": product()["crops"][crop]["ph"], "period": product()["window_years"]}
    return None


def about() -> dict:
    p = product()
    recs = p["records"]
    cover = [{"district": d,
              "field": len({r["crop"] for r in recs if r["district"] == d and r["tier"] == "field"}),
              "horticulture": len({r["crop"] for r in recs if r["district"] == d and r["tier"] == "horticulture"})}
             for d in p["districts"]]
    return {"built": p["built"], "latest_year": p["latest_year"], "window_years": p["window_years"],
            "evaluation": p["evaluation"], "cleaning": p["cleaning"], "coverage": cover, "weights": WEIGHTS,
            "sources": manifest(), "ranking_check": p.get("ranking_check")}
