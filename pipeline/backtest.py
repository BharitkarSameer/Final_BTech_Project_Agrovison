"""Choose the yield estimator by rolling backtest, not by taste.

For each target year T the methods may only use harvests up to T-LAG. LAG is 2 because official
district yields arrive one to two years late. Errors are measured on the log ratio actual/estimate
and reported as median absolute percentage error, equally weighted over crops.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from pipeline.history import load

warnings.filterwarnings("ignore")
LAG = 2
YEARS = range(2010, 2025)
KEY = ["district", "crop", "season"]
WINDOW = 7  # years of history behind each estimate
K = 2.0  # pseudo-years of weight given to the state figure


def wmean(g):
    return np.average(g.kg, weights=g.area)


def point_estimates(h: pd.DataFrame, asof: int) -> pd.DataFrame:
    """Everything the simple methods need, from harvests <= asof."""
    w = h[(h.year <= asof) & (h.year > asof - WINDOW) & ~h.outlier]
    st = w.groupby(["crop", "season"]).apply(wmean).rename("state")
    g = w.sort_values("year").groupby(KEY)
    d = g.kg.agg(n="size", mean="mean", median="median", last="last", lo="min", hi="max")
    d["area"] = g.area.mean()
    d = d.reset_index().merge(st.reset_index(), on=["crop", "season"])
    d["shrunk"] = np.exp((d.n * np.log(d["median"]) + K * np.log(d.state)) / (d.n + K))
    return d


def ml_challenger(h: pd.DataFrame, asof: int, est: dict[int, pd.DataFrame], rain: pd.DataFrame, target: pd.DataFrame) -> pd.Series:
    """LightGBM on lagged yields, state level, area and normal rain: does machine learning beat the simple rule?"""
    from lightgbm import LGBMRegressor

    def feats(d):
        return pd.DataFrame({
            "last": np.log(d["last"] / d["median"]), "vs_state": np.log(d["median"] / d.state), "n": d.n,
            "area": np.log(d.area), "rain": d.rain_norm, "crop": d.crop.astype("category").cat.set_categories(sorted(h.crop.unique())),
            "season": d.season.astype("category").cat.set_categories(["Kharif", "Rabi", "Summer", "Annual"]),
        })

    tr = []
    for y in range(2004, asof + 1):
        if y in est:
            tr.append(h[(h.year == y) & ~h.outlier].merge(est[y].drop(columns="area"), on=KEY))
    tr = pd.concat(tr).merge(rain, on="district")
    m = LGBMRegressor(n_estimators=250, learning_rate=0.03, num_leaves=15, min_child_samples=40, subsample=0.8,
                      subsample_freq=1, colsample_bytree=0.8, objective="l1", random_state=0, verbose=-1)
    m.fit(feats(tr), np.log(tr.kg / tr["median"]))
    t = target.merge(rain, on="district", how="left")
    return t["median"].values * np.exp(m.predict(feats(t)))


def run() -> pd.DataFrame:
    h = load()
    clim = pd.read_csv("data/official/raw/nasa_power_monthly.csv")
    rain = clim[clim.month.between(6, 10) & (clim.year <= 2009)].groupby("district").rain_mm.sum().div(13).rename("rain_norm").reset_index()
    est = {y: point_estimates(h, y - LAG) for y in range(2004, 2025)}
    out = []
    for y in YEARS:
        # Score on every reported value, including flagged outliers: the real world is not cleaned.
        t = h[(h.year == y) & ~h.copied].drop(columns=["outlier", "copied"]).rename(columns={"area": "area_t"}).merge(est[y], on=KEY)
        t["ml"] = ml_challenger(h, y - LAG, est, rain, t)
        out.append(t)
    return pd.concat(out, ignore_index=True)


def score(b: pd.DataFrame, col: str) -> dict:
    ape = (b[col] - b.kg).abs() / b.kg * 100
    per = ape.groupby(b.crop).median()
    return {"median_ape": per.mean(), "within_25pct": (ape.groupby(b.crop).apply(lambda s: (s <= 25).mean())).mean() * 100,
            "log_mae": np.abs(np.log(b[col] / b.kg)).groupby(b.crop).mean().mean()}


if __name__ == "__main__":
    b = run()
    b.to_pickle("data/official/_backtest.pkl")
    print("cases", len(b), "years", b.year.min(), b.year.max())
    r = pd.DataFrame({c: score(b, c) for c in ["state", "last", "mean", "median", "shrunk", "ml"]}).T
    print(r.round(3))
    r2 = pd.DataFrame({c: score(b[b.year >= 2019], c) for c in ["state", "last", "mean", "median", "shrunk", "ml"]}).T
    print("2019+\n", r2.round(3))
