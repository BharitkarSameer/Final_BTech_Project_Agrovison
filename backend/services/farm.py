"""One farmer's own figures: yield, income, fertiliser and calendar. No network, nothing stored."""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from functools import lru_cache

from backend.config import GUIDE_PATH
from backend.services import advisor

ACRES_PER_HA = 2.47105
# Official yields are lint and milled rice. Farmers sell seed cotton and paddy.
SOLD = {"cotton": 3.0, "rice": 1.5}
# How much farms differ from their district, and how much one farm's luck moves from year to year
# (log scale). Set by judgement: there are no farm records to measure them. See docs for the effect.
FARM_SPREAD, FARM_LUCK = 0.35, 0.25
Z80 = 1.2816
KG_BAG = {"urea": 45, "dap": 50, "ssp": 50, "mop": 50}
LIMITS = {"n": (280, 560), "p": (10, 25), "k": (120, 280)}
ADJUST = {"low": 1.3, "medium": 1.0, "high": 0.7}


@lru_cache(maxsize=1)
def guide() -> dict:
    return json.loads(GUIDE_PATH.read_text(encoding="utf-8"))


def region(district: str) -> str:
    return next(r for r, ds in guide()["regions"].items() if district in ds)


def price_for(crop: str, season: str) -> dict | None:
    p = guide()["prices"].get(crop)
    if not p or season not in p:
        return None
    return {"rs": p[season], "year": p["year"], "kind": "frp" if p["src"] == "frp" else "msp", "source": guide()["sources"][p["src"]]}


def _pick(rows: list[dict], crop: str, season: str, water: str, reg: str | None = None) -> dict | None:
    """Rows for this water source only, the farmer's own region first, then one for the whole state."""
    w = "rainfed" if water == "rainfed" else "irrigated"
    fit = [r for r in rows if r["crop"] == crop and r["season"] == season and r.get("water", w) == w]
    order = {reg: 0, "state": 1}
    return min(fit, key=lambda r: order.get(r.get("region"), 2), default=None)


def my_yield(rec: dict, harvests: list[dict]) -> dict:
    """Shift the district figure by how this farm did against the district in the same years."""
    sold = SOLD.get(rec["crop"], 1.0)
    district = {h[0]: h[1] for h in rec["history"] if not h[3]}
    used = []
    for h in harvests:
        kg_ha = h["quintals"] * 100 / (h["acres"] / ACRES_PER_HA) / sold
        same_year = rec["tier"] == "field" and h["year"] in district
        base = district[h["year"]] if same_year else rec["yield"]
        ratio = kg_ha / base
        used.append({"year": h["year"], "farm": round(kg_ha), "district": base, "same_year": same_year,
                     "pct": round(100 * (ratio - 1)), "odd": ratio > 4})
    # A failed harvest counts, as a quarter of the district figure, because the log of zero has no value.
    logs = [math.log(max(u["farm"] / u["district"], 0.25)) for u in used if not u["odd"]]
    n = len(logs)
    weight = n * FARM_SPREAD**2 / (n * FARM_SPREAD**2 + FARM_LUCK**2)
    shift = weight * sum(logs) / n if n else 0.0
    # One farm strays further than a whole district, so its range is wider, most of all before any harvest is known.
    extra = FARM_SPREAD**2 * (1 - weight) + FARM_LUCK**2
    mid = rec["yield"] * math.exp(shift)
    down = math.hypot(math.log(rec["yield"] / rec["low"]), Z80 * math.sqrt(extra))
    up = math.hypot(math.log(rec["high"] / rec["yield"]), Z80 * math.sqrt(extra))
    return {"n": n, "used": used, "mid": round(mid), "low": round(mid * math.exp(-down)), "high": round(mid * math.exp(up)),
            "pct": round(100 * (math.exp(shift) - 1))}


def rating(key: str, value: float | None) -> str | None:
    if value is None:
        return None
    lo, hi = LIMITS[key]
    return "low" if value < lo else "high" if value > hi else "medium"


def bags(n: float, p: float, k: float, with_dap: bool) -> dict:
    """Kilograms of product for kilograms of N, P2O5 and K2O."""
    if with_dap:
        # DAP carries nitrogen too. Stop where its nitrogen is enough; single super phosphate gives the rest.
        dap = min(p / 0.46, n / 0.18)
        kg = {"dap": dap, "ssp": max(0.0, p - dap * 0.46) / 0.16, "urea": max(0.0, n - dap * 0.18) / 0.46, "mop": k / 0.60}
    else:
        kg = {"urea": n / 0.46, "ssp": p / 0.16, "mop": k / 0.60}
    return {name: {"kg": round(v), "bags": round(v / KG_BAG[name], 1)} for name, v in kg.items() if v >= 0.5}


def fertiliser(crop: str, season: str, water: str, district: str, acres: float, soil: dict) -> dict:
    ratings = {key: rating(key, soil.get(key)) for key in "npk"}
    reg = region(district)
    d = _pick(guide()["doses"], crop, season, water, reg)
    if not d:
        return {"dose": None, "ratings": ratings}
    ha = acres / ACRES_PER_HA
    per_ha = {key: [round(v * ADJUST[ratings[key] or "medium"]) for v in d[key]] for key in "npk"}
    mid = {key: sum(per_ha[key]) / 2 * ha for key in "npk"}
    return {
        "dose": {"general": {key: d[key] for key in "npk"}, "adjusted": per_ha, "split": d["split"],
                 "region": d["region"], "own_region": d["region"] in (reg, "state"), "farmer_region": reg,
                 "source": guide()["sources"][d["src"]], "page": d.get("page")},
        "ratings": ratings,
        "tested": any(ratings.values()),
        "kg": {key: round(v, 3) for key, v in mid.items()},  # fine enough for the rounds to add up
        "plain": bags(mid["n"], mid["p"], mid["k"], False),
        "with_dap": bags(mid["n"], mid["p"], mid["k"], True),
    }


def calendar(crop: str, season: str, water: str, district: str, sowing: date | None, split: list | None, today: date) -> dict:
    c = _pick(guide()["calendar"], crop, season, water)
    steps = [{"kind": s[0], "from": s[1] if isinstance(s[1], int) else None, "to": s[2] if isinstance(s[1], int) else None,
              "stage": None if isinstance(s[1], int) else s[1]} for s in (c["steps"] if c else [])]
    if water == "rainfed":
        steps = [s for s in steps if s["kind"] != "water"]
    for day, n_pct, pk_pct in split or []:
        steps.append({"kind": "feed", "from": day if isinstance(day, int) else None, "to": day if isinstance(day, int) else None,
                      "stage": None if isinstance(day, int) else day, "n_pct": n_pct, "pk_pct": pk_pct})
    steps.sort(key=lambda s: (s["from"] is None, s["from"] or 0))
    for s in steps:
        if sowing and s["from"] is not None:
            a, b = sowing + timedelta(s["from"]), sowing + timedelta(s["to"])
            s["dates"] = [a.isoformat(), b.isoformat()]
            # A two-day grace: work planned for yesterday is still today's job.
            s["state"] = "past" if b + timedelta(2) < today else "now" if a <= today + timedelta(6) else "later"
    out = {"steps": steps, "sowing": sowing.isoformat() if sowing else None,
           "day": (today - sowing).days if sowing else None, "window": None, "late": None, "timing": None, "source": None, "page": None}
    if c:
        out.update(window=c["window"], late=c.get("late"), source=guide()["sources"][c["src"]], page=c.get("page"))
        if sowing:
            md = sowing.strftime("%m-%d")
            a, b = c["window"]
            # Cane has several planting seasons, so a date outside this window is not wrong.
            out["timing"] = "in" if a <= md <= b else None if season == "Annual" else "early" if sowing.month >= 4 and md < a else "late"
    return out


def my_farm(f: dict, today: date | None = None) -> dict | None:
    today = today or date.today()
    rec = advisor.crop_detail(f["district"], f["crop"], f["season"])
    if rec is None:
        return None
    sold = SOLD.get(f["crop"], 1.0)
    y = my_yield(rec, f["harvests"])
    q = {k: y[k] * sold / 100 * f["acres"] / ACRES_PER_HA for k in ("low", "mid", "high")}
    official = price_for(f["crop"], f["season"])
    rs = f["price"] or (official["rs"] if official else None)
    cost = f["cost_per_acre"] * f["acres"] if f["cost_per_acre"] is not None else None
    income = None

    def sums(price):
        gross = {k: round(v * price, -2) for k, v in q.items()}
        return {"gross": gross, "net": {k: v - cost for k, v in gross.items()} if cost is not None else None}

    if rs:
        income = {"price": rs, "own_price": bool(f["price"]), **sums(rs), "cost": cost,
                  "break_even_quintals": round(cost / rs, 1) if cost else None,
                  # beside the farmer's own price, what the same harvest brings at the government price
                  "at_official": {**sums(official["rs"]), "pct": round(100 * (rs / official["rs"] - 1))} if f["price"] and official else None}
    feed = fertiliser(f["crop"], f["season"], f["water"], f["district"], f["acres"], f["soil"])
    split = feed["dose"]["split"] if feed["dose"] else None
    return {
        "crop": f["crop"], "district": f["district"], "season": f["season"], "water": f["water"], "acres": f["acres"],
        "tier": rec["tier"], "standing": rec["standing"], "district_yield": {k: rec[k] for k in ("yield", "low", "high")},
        "sold_factor": sold, "yield": y, "quintals": {k: round(v, 1) for k, v in q.items()},
        "official_price": official, "income": income, "fertiliser": feed,
        "calendar": calendar(f["crop"], f["season"], f["water"], f["district"], f["sowing"], split, today),
        "ph_check": advisor.ph_check(f["crop"], f["soil"].get("ph")),
        "too_dry": f["water"] == "rainfed" and rec["water_need"] == "high", "irr_share": rec["irr_share"],
    }


def choices(district: str, season: str, water: str, ph: float | None) -> list[dict]:
    """The district ranking with the value of one acre at the official price, where there is one."""
    out = []
    for c in advisor.recommend(district, season, water, ph)["crops"]:
        p = price_for(c["crop"], season)
        value = round(c["yield"] * SOLD.get(c["crop"], 1.0) / 100 / ACRES_PER_HA * p["rs"], -2) if p else None
        out.append({k: c[k] for k in ("crop", "fit", "score", "tier", "standing", "yield", "low", "high", "water_need", "good_years", "years_10")} | {"value_per_acre": value})
    return out
