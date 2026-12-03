"""Turn the official tables into the single data file the website reads.

Run: python -m pipeline.build_product   ->  data/product/cropsense.json
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from pipeline.backtest import KEY, WINDOW, point_estimates, run as run_backtest, score as bt_score
from pipeline.fetch_official import RAW, ROOT
from pipeline.history import MIN_AREA, load
from pipeline.scope import ALIASES, CROPS, DISTRICTS

OUT = ROOT / "data" / "product"
LATEST = 2024  # crop year 2024-25
# Horticulture tables carry no season. Long-duration crops go to "Annual"; the rest are listed in the seasons
# they are normally planted in Maharashtra. This is an agronomic assignment by the project, not a statistic.
HORT_SEASONS = {
    "onion": ["Kharif", "Rabi"], "tomato": ["Kharif", "Rabi", "Summer"], "potato": ["Kharif", "Rabi"],
    "grapes": ["Annual"], "banana": ["Annual"], "pomegranate": ["Annual"], "mango": ["Annual"],
    "orange": ["Annual"], "mosambi": ["Annual"], "turmeric": ["Annual"],
}


def lab(y: int) -> str:
    return f"{y}-{(y + 1) % 100:02d}"


def ranges(bt: pd.DataFrame):
    """10th and 90th percentile of actual/estimate, by crop and season, from the backtest. Falls back to the season."""
    e = np.log(bt.kg / bt["mean"])
    q = e.groupby([bt.crop, bt.season]).quantile([0.1, 0.9]).unstack()
    n = e.groupby([bt.crop, bt.season]).size()
    pooled = e.groupby(bt.season).quantile([0.1, 0.9]).unstack()

    def f(crop, season):
        if n.get((crop, season), 0) >= 60:
            return tuple(np.exp(q.loc[(crop, season)]))
        return tuple(np.exp(pooled.loc[season]))

    return f


def coverage(bt: pd.DataFrame) -> dict:
    """Honest check of the range: build it from years up to T-2, count how often year T falls inside."""
    hit, n, width = 0, 0, []
    per_year = {}
    for T in range(2015, LATEST + 1):
        f = ranges(bt[bt.year <= T - 2])
        te = bt[bt.year == T]
        b = np.array([f(c, s) for c, s in zip(te.crop, te.season)])
        ok = (te.kg.values >= te["mean"].values * b[:, 0]) & (te.kg.values <= te["mean"].values * b[:, 1])
        per_year[lab(T)] = round(100 * ok.mean(), 1)
        hit += ok.sum()
        n += len(te)
    return {"target_pct": 80, "measured_pct": round(100 * hit / n, 1), "cases": int(n), "by_year": per_year}


def irrigation():
    """Share of each crop's area that was irrigated, Agriculture Census 2015-16; district value if it rests on 500+ ha."""
    c = pd.read_csv(RAW / "agcensus_district_crop_maharashtra.csv")
    c = c[c.year == "2015-16"].assign(district=lambda d: d.district_name.str.lower().map(ALIASES))
    ids = {v["census"]: k for k, v in CROPS.items() if v["census"]}
    total = c[c.crop_name.isin(["Total Food Crops", "Total Non-Food Crop"])].groupby("district").total_ar.sum()
    c = c.assign(crop=c.crop_name.map(ids)).dropna(subset=["crop"])
    st = c.groupby("crop")[["irr_ar", "total_ar"]].sum()
    state = (st.irr_ar / st.total_ar).to_dict()
    # Tur and sesamum are not listed on their own in the census: Land Use Statistics 2002-03 (last year with usable figures).
    state.update({"tur": 0.01, "sesamum": 0.0})
    dist = {(r.district, r.crop): r.irr_ar / r.total_ar for r in c.itertuples() if r.total_ar >= 500}
    area = {(r.district, r.crop): r.total_ar for r in c.itertuples()}
    return state, dist, area, total.to_dict()


def hort_yields():
    h = pd.read_csv(RAW / "horticulture_state_maharashtra.csv")
    h = h[h.estimate_type == "Final Estimates"]
    out = {}
    for cid, c in CROPS.items():
        if c["tier"] != "horticulture":
            continue
        q = h[(h.crop_name == c["state_hort"]) & (h.area > 0) & (h.production > 0)].groupby("year")[["area", "production"]].sum()
        y = (q.production / q.area * 1000).round(0)
        out[cid] = {k: int(v) for k, v in y.items()}
    return out


def satellite():
    n = pd.read_csv(RAW / "modis_ndvi_district.csv")
    out = {}
    for d, g in n.groupby("district"):
        if g.cells.max() < 100:  # Ratnagiri and Sindhudurg: too little mapped cropland at 2 km for a fair average
            continue
        p = g.pivot(index="year", columns="doy", values="ndvi")
        k = p[[c for c in p.columns if c >= 209]]
        yr = int(k.dropna(thresh=5).index.max())
        base = k.loc[yr - 10: yr - 1].mean()
        cur = k.loc[yr]
        # Monsoon 2025 is missing from the host's MODIS archive, so the "normal" uses the other seasons.
        season = k.loc[yr - 10: yr].dropna(thresh=5).mean(axis=1)
        diff = float((cur.mean() / base.mean() - 1) * 100)
        sd = float(season.iloc[:-1].std() / season.iloc[:-1].mean() * 100)
        out[d] = {
            "year": yr,
            "now": round(float(cur.mean()), 3),
            "normal": round(float(base.mean()), 3),
            "pct": round(diff, 1),
            "usual_swing_pct": round(sd, 1),
            "class": "above" if diff > sd else "below" if diff < -sd else "normal",
            "history": {str(y): round(float(v), 3) for y, v in season.items()},
        }
    return out


def soil():
    """Latest complete Soil Health Card cycle, for the districts the team has collected."""
    s = pd.read_csv(RAW / "soil_health_card_8_districts.csv")
    s = s[s.cycle == "2025-26"]
    return {r["district"]: {"cycle": r["cycle"], "samples": int(r["N_total_samples"]),
                            **{n: [round(float(r[f"{n}_{c}_pct"])) for c in ("low", "medium", "high")] for n in ("N", "P", "K", "OC")}}
            for r in s.to_dict("records")}


def main() -> None:
    h = load()
    bt = run_backtest()
    rng = ranges(bt)
    est = point_estimates(h, LATEST)
    irr_state, irr_dist, census_area, census_total = irrigation()
    hy = hort_yields()
    eco = pd.read_csv(RAW / "fao_ecocrop.csv").set_index("crop")

    recent = h[(h.year > LATEST - WINDOW) & (h.year <= LATEST)]
    season_area = recent.groupby(["district", "season", "year"]).area.sum().groupby(["district", "season"]).mean()
    hist = {k: g.sort_values("year") for k, g in h.groupby(KEY)}
    records = []
    for r in est.itertuples():
        g = hist[(r.district, r.crop, r.season)]
        last = int(g.year.max())
        if r.n < 3 or last < LATEST - 2:
            continue  # not established here, or no longer reported
        lo, hi = rng(r.crop, r.season)
        win = g[(g.year > LATEST - WINDOW) & ~g.outlier].kg.round()
        standing = int(max((win - v).abs().le(1).sum() for v in win)) >= 3  # an assumed yield, not harvests
        ten = g[g.year > LATEST - 10]
        a_now = g[g.year > LATEST - 3].area.mean()
        a_then = g[(g.year > LATEST - 10) & (g.year <= LATEST - 7)].area.mean()
        share = r.area / season_area[(r.district, r.season)]
        if r.season == "Annual":  # sugarcane is the only field crop here: compare it with all cropped land instead
            share = r.area / recent[recent.district == r.district].groupby("year").area.sum().mean()
        records.append({
            "district": r.district, "crop": r.crop, "season": r.season, "tier": "field",
            "yield": round(r.mean), "low": round(r.mean * lo), "high": round(r.mean * hi),
            "state_yield": round(r.state), "years_used": int(r.n), "area_ha": round(r.area),
            "share": round(float(share), 4),
            "good_years": None if standing else int((ten.kg >= 0.75 * ten.kg.median()).sum()),
            "years_10": None if standing else int(len(ten)), "standing": bool(standing),
            "area_trend_pct": None if not a_then or np.isnan(a_then) or np.isnan(a_now) else round((a_now / a_then - 1) * 100),
            "irr_share": round(irr_dist.get((r.district, r.crop), irr_state[r.crop]), 2),
            "history": [[lab(int(x.year)), round(x.kg), round(x.area), bool(x.outlier)] for x in g.itertuples()],
        })
    for cid, seasons in HORT_SEASONS.items():
        ys = list(hy[cid].items())[-5:]
        v = [y for _, y in ys]
        for d in DISTRICTS:
            a = census_area.get((d, cid), 0)
            if a < MIN_AREA:
                continue
            for s in seasons:
                share = a / census_total[d]
                if s != "Annual":
                    # The census gives one whole-year area. Split it evenly over the crop's seasons (an assumption),
                    # then compare with that season's field crops, so onion and maize are measured the same way.
                    part = a / len(seasons)
                    share = part / (part + season_area.get((d, s), 0))
                records.append({
                    "district": d, "crop": cid, "season": s, "tier": "horticulture",
                    "yield": round(float(np.mean(v))), "low": min(v), "high": max(v), "state_yield": round(float(np.mean(v))),
                    "years_used": len(v), "area_ha": round(a), "share": round(float(share), 4),
                    "good_years": None, "years_10": None, "standing": False, "area_trend_pct": None,
                    "irr_share": round(irr_dist.get((d, cid), irr_state[cid]), 2),
                    "history": [[k, y, None, False] for k, y in hy[cid].items()],
                })

    per_crop = []
    for (c, s), g in bt.groupby(["crop", "season"]):
        ape = (g["mean"] - g.kg).abs() / g.kg * 100
        per_crop.append({"crop": c, "season": s, "cases": len(g), "median_ape": round(float(ape.median()), 1)})
    err = {(e["crop"], e["season"]): e["median_ape"] for e in per_crop if e["cases"] >= 60}  # fewer is not enough to quote
    for r in records:
        r["typical_error_pct"] = None if r["tier"] != "field" or r["standing"] else err.get((r["crop"], r["season"]))

    methods = {m: {k: round(float(v), 3) for k, v in bt_score(bt, m).items()} for m in ["state", "last", "mean", "median", "shrunk", "ml"]}
    product = {
        "built": date.today().isoformat(),
        "latest_year": lab(LATEST),
        "window_years": [lab(LATEST - WINDOW + 1), lab(LATEST)],
        "districts": sorted(DISTRICTS),
        "crops": {
            k: {"id": k, "name": c["name"], "tier": c["tier"], "seasons": sorted({r["season"] for r in records if r["crop"] == k}),
                "ph": [float(eco.loc[k, x]) for x in ("PHMIN", "PHOPMN", "PHOPMX", "PHMAX")] if k in eco.index else None}
            for k, c in CROPS.items()
        },
        "records": records,
        "satellite": satellite(),
        "soil": soil(),
        "evaluation": {
            "cases": len(bt), "years": [lab(int(bt.year.min())), lab(int(bt.year.max()))], "lag_years": 2,
            "methods": methods, "per_crop": per_crop, "range": coverage(bt),
            "satellite_test": json.loads((ROOT / "data/official/satellite_test.json").read_text()),
        },
        "cleaning": {"rows": len(h), "outliers": int(h.outlier.sum()), "copied": int(h.copied.sum()), "min_area_ha": MIN_AREA},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    bad = [(r["district"], r["crop"], k) for r in records for k, v in r.items() if isinstance(v, float) and np.isnan(v)]
    bad += [("satellite", d, k) for d, v in product["satellite"].items() for k, x in {**v, **v["history"]}.items() if isinstance(x, float) and np.isnan(x)]
    if bad:
        raise RuntimeError(f"missing values: {bad[:10]}")
    p = OUT / "cropsense.json"
    p.write_text(json.dumps(product, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    df = pd.DataFrame(records)
    print("records", len(df), "districts", df.district.nunique(), "crops", df.crop.nunique(), p.stat().st_size // 1024, "KB")
    print("range coverage", product["evaluation"]["range"])
    print(df.groupby("district").crop.nunique().describe())
    print({k: list(v.items())[-5:] for k, v in hy.items()})
    print({d: (s["year"], s["pct"], s["usual_swing_pct"], s["class"]) for d, s in product["satellite"].items()})


if __name__ == "__main__":
    main()
