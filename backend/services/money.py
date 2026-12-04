"""Costs, an income target, rent or buy, and what the crop brings when the season goes wrong.

Nothing here is a forecast. Costs are the farmer's, beside a government survey. Bad seasons are the district's own past ones."""
from __future__ import annotations

import json
from functools import lru_cache
from statistics import mean

from backend.config import CONTINGENCY_PATH, MONEY_PATH
from backend.services import advisor, farm

PRICE_FALL = 0.2
WORST = 5  # seasons that stand for dry, late, wet or hot
FEWEST = 20  # seasons that a district must have on record before five of them say anything
AROUND = 3  # a harvest is compared with the seasons up to three years before and after it, as yields grow over time
SHORT = 0.9  # under this share of the usual harvest a season counts as poor
LATEST, FEWEST_LATEST, BAD = 10, 8, 3
LIFE = {"tractor": 15, "other": 10}  # years. The notes give 10 to 12 for most machines
SALVAGE, KEEP, REPAIR = 0.10, 0.02, 0.05  # of the price: left at the end; insurance, tax and shed per year; repairs per year
INTEREST = 10.0


@lru_cache(maxsize=1)
def data() -> dict:
    return json.loads(MONEY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def plans() -> dict:
    return json.loads(CONTINGENCY_PATH.read_text(encoding="utf-8"))


def source(key: str) -> dict:
    return plans()["sources"][key]


def guide(crop: str) -> dict | None:
    """What surveyed farms in Maharashtra spent on one acre."""
    c = data()["costs"].get(crop)
    if not c:
        return None
    acre = lambda v: round(v / farm.ACRES_PER_HA, -1)
    items = {k: acre(v) for k, v in c["items"].items()}
    return {"year": data()["cost_year"], "farms": c["farms"], "items": items, "total": sum(items.values()),
            "quintals": round(c["quintals"] / farm.ACRES_PER_HA, 1), "source": source("cost_survey")}


def latest(rec: dict) -> list[float] | None:
    """The last harvests of the district, each as a share of the usual one."""
    got = [h[1] / rec["yield"] for h in rec["history"] if not h[3]][-LATEST:]
    return got if rec["tier"] == "field" and len(got) >= FEWEST_LATEST else None


def target(want: float, r: dict, rec: dict) -> dict | None:
    """What it takes to have this much left from the crop, and how often the district had such a harvest."""
    i = r["income"]
    if not i:
        return None
    acres, price = r["acres"], i["price"]
    usual = i["gross"]["mid"] / price / acres  # the harvest behind the sales figure, before it was rounded for show
    cost = (i["cost"] or 0) / acres
    left = usual * price - cost
    need = (want / acres + cost) / price
    years = latest(rec)
    reached = sum(y * usual >= need - 1e-9 for y in years) if years else None
    return {
        "want": want, "with_cost": i["cost"] is not None, "now": round(left * acres, -2), "met": left * acres >= want,
        "quintals_acre": round(need, 1), "usual_acre": round(usual, 1), "more_pct": round(100 * (need / usual - 1)),
        "reached": reached, "years": len(years) if years else None,
        "acres": round(want / left, 1) if left > 0 else None,
        "price": round((want / acres + cost) / usual), "price_now": price, "price_pct": round(100 * ((want / acres + cost) / usual / price - 1)),
        "cost_acre": round(usual * price - want / acres, -1) if i["cost"] is not None and usual * price > want / acres else None,
    }


def machine(m: dict) -> dict:
    """The yearly cost of owning a machine against renting it for the same acres."""
    life = LIFE[m["kind"]]
    rate = (m["interest"] if m["interest"] is not None else INTEREST) / 100
    fixed = {"wear": m["price"] * (1 - SALVAGE) / life, "interest": m["price"] * (1 + SALVAGE) / 2 * rate, "keep": m["price"] * KEEP, "repair": m["price"] * REPAIR}
    year = sum(fixed.values())
    own, rent = year + m["run"] * m["acres"], m["rent"] * m["acres"]
    gain = m["rent"] - m["run"]
    even = year / gain if gain > 0 else None
    return {"life": life, "interest_pct": rate * 100, "fixed": {k: round(v, -2) for k, v in fixed.items()}, "year": round(year, -2), "run": round(m["run"] * m["acres"], -2),
            "own": round(own, -2), "rent": round(rent, -2), "even_acres": round(even, 1) if even else None,
            "better": "same" if abs(own - rent) < 0.1 * max(own, rent) else "own" if own < rent else "rent",
            "farms": max(2, -int(-even // m["acres"])) if even and even > m["acres"] else None}


def relative(history: list) -> dict[int, float]:
    """Each harvest against the ones around it."""
    ok = {int(h[0][:4]): h[1] for h in history if not h[3]}
    out = {}
    for y, v in ok.items():
        near = [u for z, u in ok.items() if 0 < abs(z - y) <= AROUND]
        if len(near) >= AROUND + 1:
            out[y] = v / mean(near)
    return out


def seasons(rec: dict) -> dict | None:
    """How the district's harvest did in its driest, latest, wettest and warmest seasons since 1997."""
    if rec["tier"] != "field":
        return None
    sky = {int(y): w for y, w in data()["weather"].get(rec["district"], {}).items()}
    season = rec["season"]
    size = {"dry": lambda y: sky[y]["monsoon"], "wet": lambda y: -sky[y]["monsoon"]}
    if season == "Kharif":
        size["late"] = lambda y: sky[y]["june"]
    if season in ("Kharif", "Rabi", "Summer"):
        size["heat"] = lambda y: -sky[y]["warm"][season]
    rel = {y: v for y, v in relative(rec["history"]).items() if y in sky and (season not in sky[y]["warm"] or sky[y]["warm"][season] is not None)}
    if len(rel) < FEWEST:
        return None
    out = {}
    for kind, by in size.items():
        picked = sorted(rel, key=by)[:WORST]
        out[kind] = {"years": sorted(picked), "pct": round(100 * (mean(rel[y] for y in picked) - 1)), "poor": sum(rel[y] < SHORT for y in picked)}
    hot = out.get("heat")
    if hot:
        hot["also_dry"] = len(set(hot["years"]) & set(out["dry"]["years"]))
    return {"of": len(rel), "from": min(rel), "to": max(rel), "kinds": out}


def cases(r: dict, past: dict | None, years: list[float] | None) -> list[dict]:
    """The same field and price in other seasons. A harvest that was no worse than usual is counted as the usual one.
    bad is the mean of the lowest recent harvests, whatever caused them: the rain of a whole season hides dry weeks in it."""
    i = r["income"]
    share = {k: min(1.0, 1 + v["pct"] / 100) for k, v in (past or {"kinds": {}})["kinds"].items()}
    rows = [("usual", 1.0, 1.0), *((k, share[k], 1.0) for k in ("dry", "late", "wet", "heat") if k in share)]
    if years:
        share["bad"] = min(1.0, mean(sorted(years)[:BAD]))
        rows.append(("bad", share["bad"], 1.0))
    rows.append(("price", 1.0, 1 - PRICE_FALL))
    if years:
        rows.append(("both", share["bad"], 1 - PRICE_FALL))
    q = r["quintals"]["mid"]
    fixed = (r["official_price"] or {}).get("kind") == "frp"  # mills must pay at least this, so a price fall would be wrong
    out = []
    for kind, harvest, price in rows:
        if price < 1 and (not i or fixed):
            continue
        gross = i["gross"]["mid"] * harvest * price if i else None
        out.append({"kind": kind, "quintals": round(q * harvest, 1), "gross": round(gross, -2) if i else None, "net": round(gross - i["cost"], -2) if i and i["cost"] is not None else None})
    return out


# Sold fresh: the plans' "move the harvest and dry it" is meant for grain.
FRESH = {"sugarcane", "tomato", "potato", "banana", "grapes", "pomegranate", "mango", "orange", "mosambi"}


def steps(f: dict, rec: dict) -> dict:
    """What the plan for the farmer's region says to do, for this crop only."""
    region = farm.region(f["district"])
    p, crop, season = plans()["regions"][region], f["crop"], f["season"]
    watered = f["water"] != "rainfed"
    part = lambda block: [k for k in block.get(crop, block.get("*", [])) if watered or k != "save"]
    wet = [k for k in part(p["wet"]) if k != "shelter" or crop not in FRESH]
    late = {k: v for k, v in p["late"].items() if k not in ("pages", "rare")} if season == "Kharif" else {}
    known = lambda c: advisor.crop_detail(f["district"], c, season) is not None
    when = []
    for weeks, w in late.get(crop, {}).items():
        when.append({"weeks": int(weeks), **w, **{k: [c for c in w[k] if known(c)] or w[k] for k in ("with", "to", "or") if k in w}})
    annual = season == "Annual"
    dry = {} if annual or season != "Kharif" else {"steps": part(p["dry"]), "resow": p["dry"]["resow"].get(crop, p["dry"]["resow"].get("*")), "fodder": crop in p["dry"]["fodder"],
                                                  "then": p["dry"]["then"].get(crop, []), "pages": p["dry"]["pages"]}
    if season != "Kharif":
        low = part(p["low"]) if watered else []
        dry = {"steps": low, "resow": None, "fodder": False, "then": p["low"]["switch"].get(crop, []), "pages": p["low"]["pages"]} if low else None
    heat = p["heat"] and p["heat"].get(crop)
    return {"region": region, "district": p["district"], "source": source(f"plan_{region}"),
            "late": {"weeks": when, "rare": p["late"]["rare"], "pages": p["late"]["pages"]} if when else None,
            "dry": dry, "wet": {"steps": wet, "feed": crop in p["wet"]["feed"], "pages": p["wet"]["pages"]},
            "heat": {"steps": heat, "pages": p["heat"]["pages"]} if heat else None}


def money(f: dict, want: float | None = None, m: dict | None = None) -> dict | None:
    r = farm.my_farm(f)
    if r is None:
        return None
    rec = advisor.crop_detail(f["district"], f["crop"], f["season"])
    past, years = seasons(rec), latest(rec)
    return {
        "crop": f["crop"], "district": f["district"], "season": f["season"], "acres": f["acres"], "guide": guide(f["crop"]), "usual_acre": round(r["quintals"]["mid"] / f["acres"], 1), "price": bool(r["income"]),
        "target": target(want, r, rec) if want else None, "machine": machine(m) if m else None,
        "machine_sources": [source("hire_icar"), source("hire_own"), source("machine_cost")],
        "seasons": past, "cases": cases(r, past, years), "years": len(years) if years else None, "bad_years": BAD, "fall_pct": round(100 * PRICE_FALL), "steps": steps(f, rec),
        "mostly_rain": f["water"] != "rainfed" and rec["irr_share"] is not None and rec["irr_share"] < 0.5, "weather_source": source("nasa_power"),
    }
