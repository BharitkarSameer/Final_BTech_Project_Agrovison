"""Does a satellite or rainfall reading taken during the season improve the yield estimate?

Baseline : 7-year district mean, known before sowing.
Adjusted : baseline x exp(b_crop * anomaly). Anomaly = this season's district NDVI (or rain) against the
           same 7 previous years. Coefficients come only from harvests up to T-2, shrunk to a season-wide
           slope, so year T is never seen.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from pipeline.backtest import KEY, LAG, WINDOW, point_estimates
from pipeline.fetch_official import RAW, ROOT
from pipeline.history import load


def seasonal_signals() -> pd.DataFrame:
    n = pd.read_csv(RAW / "modis_ndvi_district.csv")
    k = n[n.doy >= 209].groupby(["district", "year"]).ndvi.agg(["mean", "size"]).query("size >= 5")["mean"].rename("ndvi").reset_index().assign(season="Kharif")
    r = n[n.doy < 60].groupby(["district", "year"]).ndvi.agg(["mean", "size"]).query("size >= 3")["mean"].rename("ndvi").reset_index().assign(season="Rabi")
    r["year"] -= 1  # January-February canopy belongs to the crop year that began the previous June
    w = pd.read_csv(RAW / "nasa_power_monthly.csv")
    rain = np.log(w[w.month.between(6, 10)].groupby(["district", "year"]).rain_mm.sum()).rename("rain").reset_index()
    s = pd.concat([k, r]).merge(rain, on=["district", "year"], how="left").sort_values(["district", "season", "year"])
    for c in ("ndvi", "rain"):
        past = s.groupby(["district", "season"])[c].transform(lambda x: x.shift(1).rolling(WINDOW, min_periods=5).mean())
        s[c + "_a"] = s[c] - past
    return s


def slopes(tr: pd.DataFrame, cols: list[str]):
    """Ridge around a season-wide slope: crops with little signal fall back to the pooled value."""
    out = {}
    for season, g in tr.groupby("season"):
        X, y = g[cols].values, g.y.values
        pooled = np.linalg.lstsq(X, y, rcond=None)[0]
        for crop, c in g.groupby("crop"):
            Xc, yc = c[cols].values, c.y.values
            lam = np.diag(X.var(axis=0) * 60)
            out[(crop, season)] = pooled + np.linalg.solve(Xc.T @ Xc + lam, Xc.T @ (yc - Xc @ pooled))
    return out


def main():
    h, sig = load(), seasonal_signals()
    rows = []
    for y in range(2004, 2025):
        t = h[(h.year == y) & ~h.copied].drop(columns="area").merge(point_estimates(h, y - LAG), on=KEY)
        rows.append(t)
    d = pd.concat(rows).merge(sig, on=["district", "season", "year"]).dropna(subset=["ndvi_a", "rain_a"])
    d["y"] = np.log(d.kg / d["mean"]).clip(-1.4, 1.4)
    variants = {"rain": ["rain_a"], "ndvi": ["ndvi_a"], "both": ["rain_a", "ndvi_a"]}
    res = []
    for T in range(2012, 2025):
        tr = d[(d.year <= T - LAG) & ~d.outlier]
        te = d[d.year == T].copy()
        for name, cols in variants.items():
            b = slopes(tr, cols)
            te[name] = [m * np.exp(np.clip(np.dot(b.get((c, s), np.zeros(len(cols))), x), -0.5, 0.5))
                        for m, c, s, x in zip(te["mean"], te.crop, te.season, te[cols].values)]
        res.append(te)
    r = pd.concat(res)
    summary = {}
    for season, g in r.groupby("season"):
        summary[season] = {"cases": len(g)}
        for col in ["mean", "rain", "ndvi", "both"]:
            ape = (g[col] - g.kg).abs() / g.kg * 100
            summary[season][col] = {
                "median_ape": round(float(ape.groupby(g.crop).median().mean()), 1),
                "mean_log_err": round(float(np.abs(np.log(g[col] / g.kg)).groupby(g.crop).mean().mean()), 3),
            }
        print(season, json.dumps(summary[season]))
    big = r.groupby("crop").area.sum().nlargest(8).index
    for season, g in r[r.crop.isin(big)].groupby("season"):
        e = pd.DataFrame({c: np.abs(np.log(g[c] / g.kg)).groupby(g.crop).mean() for c in ["mean", "rain", "ndvi", "both"]})
        print(season, "\n", e.round(3))
    c = d[~d.outlier].groupby(["season", "crop"])[["y", "ndvi_a", "rain_a"]].corr().y.unstack()[["ndvi_a", "rain_a"]]
    print(c.round(2))
    # Year-by-year: is the direction right for the season as a whole?
    yr = r[r.season == "Kharif"].groupby("year")[["y", "ndvi_a", "rain_a"]].mean()
    print(yr.round(3), yr.corr().round(2))
    boot = []
    rng = np.random.default_rng(0)
    years = r.year.unique()
    for season in ["Kharif", "Rabi"]:
        g = r[r.season == season]
        diff = (np.abs(np.log(g["mean"] / g.kg)) - np.abs(np.log(g.ndvi / g.kg))).groupby([g.year, g.crop]).mean().unstack()
        bs = [diff.loc[rng.choice(years, len(years))].mean().mean() for _ in range(2000)]
        summary[season]["ndvi_gain_log_err"] = [round(float(x), 4) for x in (diff.mean().mean(), *np.percentile(bs, [2.5, 97.5]))]
        print(season, "gain from NDVI (log error), 95% range over years:", summary[season]["ndvi_gain_log_err"])
    (ROOT / "data/official/satellite_test.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
