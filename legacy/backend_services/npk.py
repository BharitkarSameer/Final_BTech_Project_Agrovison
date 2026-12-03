from functools import lru_cache

import pandas as pd

from backend.config import SHC_CSV
from backend.services.bbox import nearest_district

# Soil Health Card High/Medium/Low shares mapped onto the crop-recommender NPK scale
# (Crop_recommendation_WITH_SEASON.csv: N 0–140, P 5–145, K 5–205).
_N_LOW, _N_MED, _N_HIGH = 20.0, 50.0, 90.0
_P_LOW, _P_MED, _P_HIGH = 20.0, 50.0, 90.0
_K_LOW, _K_MED, _K_HIGH = 20.0, 50.0, 90.0
_PH_ACID, _PH_NEUT, _PH_ALK = 5.5, 7.0, 8.2

# App district names → Soil Health Card district names
_SHC_NAME = {
    "ahmednagar": "ahilyanagar",
    "ahilyanagar": "ahilyanagar",
    "pune": "pune",
    "nashik": "nashik",
    "satara": "satara",
    "solapur": "solapur",
    "sangli": "sangli",
    "kolhapur": "kolhapur",
    "latur": "latur",
}


@lru_cache(maxsize=1)
def _shc() -> pd.DataFrame:
    df = pd.read_csv(SHC_CSV)
    df["district_key"] = df["district"].str.lower().str.strip()
    return df


def _weighted(low_pct: float, med_pct: float, high_pct: float, low: float, med: float, high: float) -> float:
    return (low_pct * low + med_pct * med + high_pct * high) / 100.0


def district_npk(district: str, season: str | None = None) -> dict:
    """District Soil Health Card NPK, mapped to the crop-model scale. Not a lab test."""
    key = _SHC_NAME.get(district.lower(), district.lower())
    df = _shc()
    subset = df[df["district_key"] == key]
    if subset.empty:
        return {
            "N": 50.0,
            "P": 50.0,
            "K": 50.0,
            "ph": 7.0,
            "year": None,
            "season": season or "Kharif",
            "district": district,
            "source": "fallback",
            "cycle": None,
        }

    latest = int(subset["year_end"].max())
    row = subset[subset["year_end"] == latest].iloc[0]
    n = _weighted(row["N_low_pct"], row["N_medium_pct"], row["N_high_pct"], _N_LOW, _N_MED, _N_HIGH)
    p = _weighted(row["P_low_pct"], row["P_medium_pct"], row["P_high_pct"], _P_LOW, _P_MED, _P_HIGH)
    k = _weighted(row["K_low_pct"], row["K_medium_pct"], row["K_high_pct"], _K_LOW, _K_MED, _K_HIGH)
    ph = (
        float(row["pH_acidic_pct"]) * _PH_ACID
        + float(row["pH_neutral_pct"]) * _PH_NEUT
        + float(row["pH_alkaline_pct"]) * _PH_ALK
    ) / 100.0
    return {
        "N": round(float(n), 1),
        "P": round(float(p), 1),
        "K": round(float(k), 1),
        "ph": round(float(ph), 2),
        "year": latest,
        "season": season or "all",
        "district": district,
        "source": "district",
        "cycle": str(row.get("cycle", "")),
        "N_class": str(row.get("N_dominant_class", "")),
        "P_class": str(row.get("P_dominant_class", "")),
        "K_class": str(row.get("K_dominant_class", "")),
    }


def npk_for_point(lat: float, lon: float, season: str | None = None) -> dict:
    name, dist_km = nearest_district(lat, lon)
    payload = district_npk(name, season)
    payload["distance_km"] = round(dist_km, 1)
    return payload


def pune_npk(season: str | None = None) -> dict:
    return district_npk("Pune", season)
