from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import CROP_REC_CSV, MODELS_DIR, SEASON_IDS  # noqa: E402

FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall", "season_id"]


def load_training_table() -> pd.DataFrame:
    if not CROP_REC_CSV.exists():
        raise FileNotFoundError(f"Missing {CROP_REC_CSV}")
    df = pd.read_csv(CROP_REC_CSV)
    df.columns = [c.strip() for c in df.columns]
    df["label"] = df["label"].str.lower().str.strip()
    df["season"] = df["season"].str.strip()
    frames = []
    for _, row in df.iterrows():
        season = row["season"]
        seasons = ["Kharif", "Rabi"] if season == "Both" else [season]
        for s in seasons:
            rec = row.to_dict()
            rec["season"] = s
            rec["season_id"] = SEASON_IDS.get(s, 0)
            frames.append(rec)
    out = pd.DataFrame(frames)
    return out.reset_index(drop=True)


def main():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    df = load_training_table()
    out_csv = ROOT / "data" / "crop_training.csv"
    df.to_csv(out_csv, index=False)

    X = df[FEATURES]
    y = df["label"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    model = RandomForestClassifier(
        n_estimators=250,
        max_depth=14,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    acc = accuracy_score(y_test, pred)
    print(classification_report(y_test, pred))
    print(f"accuracy={acc:.4f}")

    joblib.dump(model, MODELS_DIR / "crop_recommender.joblib")
    season_of = (
        pd.read_csv(CROP_REC_CSV)
        .assign(label=lambda d: d["label"].str.lower().str.strip())
        .groupby("label")["season"]
        .first()
        .to_dict()
    )
    meta = {
        "features": FEATURES,
        "classes": list(model.classes_),
        "accuracy": acc,
        "trained_on": datetime.now(timezone.utc).isoformat(),
        "n_rows": int(len(df)),
        "algorithm": "RandomForestClassifier",
        "source": str(CROP_REC_CSV.name),
        "season_ids": SEASON_IDS,
        "crop_season": season_of,
    }
    (MODELS_DIR / "crop_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"saved {MODELS_DIR / 'crop_recommender.joblib'}")


if __name__ == "__main__":
    main()
