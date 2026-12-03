"""Two checks on the ranking, stored in the product file.

1. Sensitivity: the four weights are a judgement. Each is varied by up to +/-50% at random, 200 times.
2. Back-check: rebuild the same score from harvests up to 2017-18, then see what happened to its top five
   in 2022-23 to 2024-25. This tests consistency with what farmers kept growing, not profit or causation.
"""
from __future__ import annotations

import json

import numpy as np

from backend.services import advisor as A
from pipeline.backtest import point_estimates
from pipeline.history import load


def main():
    prod = A.product()
    rng = np.random.default_rng(1)
    same1, over3, n = 0, 0.0, 0
    combos = [(d, s) for d in prod["districts"] for s in ("Kharif", "Rabi")]
    base = {c: [x["crop"] for x in A.recommend(*c)["crops"]] for c in combos}
    combos = [c for c in combos if len(base[c]) >= 5]
    for _ in range(200):
        w = {k: v * rng.uniform(0.5, 1.5) for k, v in A.WEIGHTS.items()}
        for c in combos:
            alt = [x["crop"] for x in A.recommend(*c, weights=w)["crops"]]
            same1 += alt[0] == base[c][0]
            over3 += len(set(alt[:3]) & set(base[c][:3])) / 3
            n += 1

    h = load()
    asof = 2017
    est = point_estimates(h, asof)
    est = est[(est.n >= 3)]
    recent = h[(h.year > asof - 7) & (h.year <= asof)]
    sa = recent.groupby(["district", "season", "year"]).area.sum().groupby(["district", "season"]).mean()
    later = h[h.year >= 2022].groupby(["district", "crop", "season"]).agg(kg=("kg", "mean"), yrs=("kg", "size"))
    state_later = h[(h.year >= 2022) & ~h.outlier].groupby(["crop", "season"]).apply(lambda g: np.average(g.kg, weights=g.area), include_groups=False)
    irr = {(r["district"], r["crop"]): r["irr_share"] for r in prod["records"]}
    stats = {"top5": [], "rest": []}
    for (d, s), g in est[est.season.isin(["Kharif", "Rabi"])].groupby(["district", "season"]):
        rows = []
        for r in g.itertuples():
            t = h[(h.district == d) & (h.crop == r.crop) & (h.season == s) & (h.year <= asof) & (h.year > asof - 10)]
            rec = {"tier": "field", "share": r.area / sa[(d, s)], "years_used": r.n, "yield": r.mean, "state_yield": r.state,
                   "good_years": int((t.kg >= 0.75 * t.kg.median()).sum()), "years_10": len(t), "irr_share": irr.get((d, r.crop), 0.1), "season": s}
            p = A.parts(rec, "limited")
            rows.append((sum(A.WEIGHTS[k] * p[k] for k in p), r.crop))
        if len(rows) < 7:
            continue
        for i, (_, crop) in enumerate(sorted(rows, reverse=True)):
            k = (d, crop, s)
            kept = k in later.index and later.loc[k, "yrs"] >= 2
            above = bool(kept and later.loc[k, "kg"] >= state_later[(crop, s)])
            stats["top5" if i < 5 else "rest"].append((kept, above))
    res = {
        "weight_trials": 200, "season_lists": len(combos),
        "top1_unchanged_pct": round(100 * same1 / n, 1), "top3_overlap_pct": round(100 * over3 / n, 1),
        "backcheck": {k: {"cases": len(v), "still_grown_pct": round(100 * np.mean([a for a, _ in v]), 1),
                          "yield_at_or_above_state_pct": round(100 * np.mean([b for _, b in v]), 1)} for k, v in stats.items()},
    }
    print(json.dumps(res, indent=1))
    prod["ranking_check"] = res
    A.PRODUCT_PATH.write_text(json.dumps(prod, separators=(",", ":"), allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
