from __future__ import annotations

import json

import joblib
import pandas as pd

from backend.config import (
    CROP_EMOJI,
    CROP_INFO,
    CROP_PROFILES,
    MODELS_DIR,
    MODEL_BLEND_ML_WEIGHT,
    MODEL_BLEND_RULE_WEIGHT,
    RECOMMEND_CROPS,
    SEASON_IDS,
    SEASON_MATCH,
)

FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall", "season_id"]

_model = None
_meta: dict | None = None


def _load():
    global _model, _meta
    if _model is not None:
        return
    model_path = MODELS_DIR / "crop_recommender.joblib"
    meta_path = MODELS_DIR / "crop_meta.json"
    if not model_path.exists():
        raise FileNotFoundError(
            "Crop model missing. Run `python -m ml.train_crop` from the project root."
        )
    _model = joblib.load(model_path)
    _meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"classes": list(_model.classes_)}


def _range_score(value: float | None, low: float, high: float) -> float:
    if value is None:
        return 50.0
    if low <= value <= high:
        return 100.0
    span = high - low if high > low else 1.0
    dist = (low - value) / span if value < low else (value - high) / span
    return max(0.0, 100.0 - dist * 100.0)


def rule_scores(
    N: float, P: float, K: float, temperature: float, humidity: float, ph: float, rainfall: float
) -> dict[str, float]:
    out = {}
    for crop in RECOMMEND_CROPS:
        profile = CROP_PROFILES.get(crop)
        if not profile:
            continue
        s = (
            _range_score(ph, *profile["ph"])
            + _range_score(N, *profile["n"])
            + _range_score(P, *profile["p"])
            + _range_score(K, *profile["k"])
            + _range_score(temperature, *profile["temp"])
            + _range_score(humidity, *profile["hum"])
            + _range_score(rainfall, *profile["rain"])
        ) / 7.0
        out[crop] = s / 100.0
    return out


def crop_season(crop: str) -> str:
    meta_map = (_meta or {}).get("crop_season") or {}
    if crop in meta_map:
        return str(meta_map[crop])
    return CROP_PROFILES.get(crop, {}).get("season", "Kharif")


def season_fits(crop: str, user_season: str) -> bool:
    allowed = SEASON_MATCH.get(user_season, {user_season, "Both"})
    return crop_season(crop) in allowed


def recommend_crops(
    N: float,
    P: float,
    K: float,
    temperature: float,
    humidity: float,
    ph: float,
    rainfall: float,
    season: str | None = "Kharif",
    top_k: int = 5,
) -> list[dict]:
    _load()
    user_season = (season or "Kharif").title()
    if user_season not in SEASON_IDS:
        user_season = "Kharif"
    season_id = SEASON_IDS[user_season]
    x = pd.DataFrame(
        [[N, P, K, temperature, humidity, ph, rainfall, season_id]],
        columns=FEATURES,
    )
    # Older models trained without season_id
    model_features = (_meta or {}).get("features") or FEATURES
    if "season_id" not in model_features:
        x = x[[c for c in FEATURES if c != "season_id"]]
    proba = _model.predict_proba(x)[0]
    classes = list(_model.classes_)
    ml = {str(c): float(p) for c, p in zip(classes, proba)}

    rules = rule_scores(N, P, K, temperature, humidity, ph, rainfall)
    blended: dict[str, float] = {}
    for crop in RECOMMEND_CROPS:
        m = ml.get(crop, 0.0)
        r = rules.get(crop, 0.0)
        score = MODEL_BLEND_ML_WEIGHT * m + MODEL_BLEND_RULE_WEIGHT * r
        if not season_fits(crop, user_season):
            score *= 0.15
        blended[crop] = score

    ranked = sorted(blended.items(), key=lambda kv: kv[1], reverse=True)
    in_season = [(c, s) for c, s in ranked if season_fits(c, user_season)]
    pick = in_season[:top_k] if in_season else ranked[:top_k]
    results = []
    for crop, score in pick:
        results.append(
            {
                "crop": crop,
                "score": round(score, 4),
                "confidence_pct": round(min(score * 100, 99.0), 1),
                "season": crop_season(crop),
                "emoji": CROP_EMOJI.get(crop, ""),
                "info": CROP_INFO.get(crop, ""),
                "ml_probability": round(ml.get(crop, 0.0), 4),
                "rule_score": round(rules.get(crop, 0.0), 4),
            }
        )
    return results
