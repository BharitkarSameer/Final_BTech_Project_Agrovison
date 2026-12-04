"""Two crops in one season on one field: mixed in rows that an official body recommends, or on separate parts.

Each crop keeps its own roadmap and its own district record. This file only shares out the land and lays the two together."""
from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from statistics import mean

from backend.config import PAIRS_PATH
from backend.services import advisor, farm, roadmap, weather

HEAVY = {"sow", "plant", "weed", "thin", "feed", "feed_total", "harvest"}  # work that needs many hands or a machine
SAME = {"soil_test", "land", "stand", "scout", "weed", "water"}  # one job for the whole field when both crops have it in a week
PARTS = (1.0, 0.75, 0.5, 0.25, 0.0)
YEARS, FEWEST, BAD = 10, 8, 3  # the last years of the district record, how many both crops must have, how many count as bad
SHIFTS = (7, 14, 21)
APART = 120  # days between two sowing dates that cannot belong to the same season


@lru_cache(maxsize=1)
def guide() -> dict:
    return json.loads(PAIRS_PATH.read_text(encoding="utf-8"))


def source(key: str) -> dict:
    return guide()["sources"].get(key) or roadmap.source(key)


def pairs(district: str, season: str) -> list[dict]:
    """The recommended pairs for this district, each once. A ratio tested for the area comes before one for the whole state."""
    g, out = guide(), {}
    local = [p for p in g["pairs"] if p["place"] and district in g["places"][p["place"]]]
    for p in local + [p for p in g["pairs"] if not p["place"]]:
        key = (p["a"], p["b"])
        if p["season"] != season or key in out or not all(advisor.crop_detail(district, c, season) for c in key):
            continue
        trial = g["trials"].get(p.get("trial"))
        out[key] = {"a": p["a"], "b": p["b"], "rows": p["rows"], "added": "add" in p, "shares": shares(p), "for_area": bool(p["place"]),
                    "source": source(p["src"]), "page": p["page"],
                    "trial": {**trial, "source": source(trial["src"])} if trial else None}
    return list(out.values())


def shares(p: dict) -> list[float]:
    """The part of a full crop that each one makes. Counted by rows, so a gain from growing them together is left out."""
    if "add" in p:
        return [1.0, round(p["add"][0] / p["add"][1] * p["rows"][1] / p["rows"][0], 3)]
    return [round(r / sum(p["rows"]), 3) for r in p["rows"]]


def yearly(district: str, crops: list[str], season: str) -> list[list[float]] | None:
    """For each recent year that both crops have on record: the harvest as a share of the usual one."""
    recs = [advisor.crop_detail(district, c, season) for c in crops]
    own = [{h[0]: h[1] / r["yield"] for h in r["history"] if not h[3]} for r in recs]
    same = sorted(set(own[0]) & set(own[1]))[-YEARS:]
    return [[o[y] for o in own] for y in same] if len(same) >= FEWEST else None


def money(whole: list[dict], years: list | None, options: list[list[float]]) -> dict | None:
    """What each way of sharing the land brings. whole: both crops on the whole field, from My farm."""
    if not all(w["income"] for w in whole):
        return None
    costs = [w["income"]["cost"] for w in whole]
    net = all(c is not None for c in costs)
    usual = [w["income"]["gross"]["mid"] for w in whole]
    spent = costs if net else [0, 0]
    total = lambda part, harvest: sum(s * (u * h - c) for s, u, h, c in zip(part, usual, harvest, spent))
    return {
        "kind": "net" if net else "gross", "own_price": [w["income"]["own_price"] for w in whole], "years": len(years) if years else None, "bad_years": BAD,
        "rows": [{"mid": round(total(o, (1, 1)), -2), "bad": round(mean(sorted(total(o, y) for y in years)[:BAD]), -2) if years else None} for o in options],
    }


def _all_jobs(r: dict) -> list[dict]:
    return r["before"] + [j for w in r["weeks"] for j in w["jobs"]]


def _heavy(r: dict, start: date, shift: int = 0) -> set[int]:
    return {(date.fromisoformat(j["dates"][0]) + timedelta(shift) - start).days // 7 for j in _all_jobs(r) if j["kind"] in HEAVY}


def timeline(a: dict, b: dict, rows: bool, today: date) -> tuple[list[dict], list[dict]]:
    """Both roadmaps in the same calendar weeks, with the weeks in which they get in each other's way."""
    start = min(date.fromisoformat(x["sowing"]) for x in (a, b))
    end = max(date.fromisoformat(x["harvest"]) for x in (a, b))
    weeks = [{"from": start + timedelta(i), "jobs": [], "waterings": []} for i in range(0, (end - start).days + 1, 7)]
    before = []
    for who, r in (("a", a), ("b", b)):
        for j in _all_jobs(r):
            i = (date.fromisoformat(j["dates"][0]) - start).days // 7
            jobs = before if i < 0 else weeks[min(i, len(weeks) - 1)]["jobs"]
            twin = next((x for x in jobs if x["kind"] == j["kind"] and x["who"] != who), None) if j["kind"] in SAME else None
            if twin:
                twin["who"] = "both"
            else:
                jobs.append({**j, "who": who})
        for x in (x for w in r["weeks"] for x in w["waterings"]):
            weeks[(date.fromisoformat(x["date"]) - start).days // 7]["waterings"].append({**x, "who": who})
    first_out = min((a["harvest"], b["harvest"]))
    for w in weeks:
        last = w["from"] + timedelta(6)
        hard = {who for j in w["jobs"] if j["kind"] in HEAVY for who in ("ab" if j["who"] == "both" else j["who"])}
        wet = {x["who"] for x in w["waterings"]}
        clash = []
        if rows:
            # Rows are sown, weeded and watered together by design. Only the first harvest has to work around the other crop.
            if a["harvest"] != b["harvest"] and any(j["kind"] == "harvest" and j["dates"][1] == first_out for j in w["jobs"]):
                clash.append("between")
        else:
            clash += ["work"] if len(hard) == 2 else []
            clash += ["water"] if len(wet) == 2 else []
        w |= {"clash": clash, "litres": sum(x["litres"] for x in w["waterings"]),
              "state": "past" if last < today else "now" if w["from"] <= today else "later", "from": w["from"].isoformat(), "to": last.isoformat()}
    return before, weeks


def same_season(a: dict, b: dict, today: date) -> tuple[date, date]:
    """Sowing days for separate parts. When the time for one crop has passed this year, the other one waits for the next season too,
    unless the farmer has named its date."""
    days = [x["sowing"] or roadmap.plan_start(x["crop"], x["season"], x["water"], today) for x in (a, b)]
    if abs((days[0] - days[1]).days) > APART:
        early = days.index(min(days))
        x = (a, b)[early]
        if not x["sowing"]:
            days[early] = roadmap.plan_start(x["crop"], x["season"], x["water"], max(days) - timedelta(60))
    return days[0], days[1]


def _easier(a: dict, b: dict, window: list | None, late: str | None) -> dict | None:
    """Whether sowing the second crop one to three weeks later, still inside its advised window, leaves fewer busy weeks."""
    if not window or not b["assumed_sowing"]:
        return None
    start, sown = (date.fromisoformat(x["sowing"]) for x in (a, b))
    mine = _heavy(a, start)
    count = {s: len(mine & _heavy(b, start, s)) for s in (0, *SHIFTS) if (sown + timedelta(s)).strftime("%m-%d") <= max(window[1], late or "") and (sown + timedelta(s)).year == sown.year}
    best = min(count, key=lambda s: (count[s], s))
    return {"date": (sown + timedelta(best)).isoformat(), "days": best, "was": count[0], "now": count[best]} if count and best else None


def two(a: dict, b: dict, way: str, share: float | None, lat: float, lon: float, today: date | None = None, sky=None) -> dict | None:
    """a and b are farms as the roadmap knows them, on the same field in the same season. share is the land of a, only for separate parts."""
    today = today or date.today()
    acres, crops = a["acres"], [a["crop"], b["crop"]]
    b = {**b, **{k: a[k] for k in ("district", "season", "water", "acres", "soil", "place", "soil_type", "method")}}
    whole = [farm.my_farm(x, today) for x in (a, b)]
    if not all(whole) or crops[0] == crops[1] or not all(roadmap.supported(c) for c in crops):
        return None
    pair = None
    if way == "rows":
        pair = next((p for p in pairs(a["district"], a["season"]) if {p["a"], p["b"]} == set(crops)), None)
        if pair is None:
            return None
        part = pair["shares"] if pair["a"] == crops[0] else pair["shares"][::-1]
        options = [[1.0, 0.0], part, [0.0, 1.0]]
        # Rows go in together, so both get the same day.
        given = a["sowing"] or b["sowing"]
        day = given or max(roadmap.plan_start(c, a["season"], a["water"], today) for c in crops)
        a, b = {**a, "sowing": day}, {**b, "sowing": day}
    else:
        options = [[s, 1 - s] for s in PARTS]
        given = [x["sowing"] for x in (a, b)]
        days = same_season(a, b, today)
        a, b = {**a, "sowing": days[0]}, {**b, "sowing": days[1]}
    cash = money(whole, yearly(a["district"], crops, a["season"]), options)
    if way == "parts":
        if share is None:  # start from the split that does best in bad years
            inner = range(1, len(options) - 1)
            share = options[max(inner, key=lambda i: cash["rows"][i]["bad"])][0] if cash and cash["years"] else 0.5
        part = [share, 1 - share]
        mine = money(whole, yearly(a["district"], crops, a["season"]), [part])
    try:
        sky = sky or roadmap._sky(lat, lon, today)
    except (weather.requests.RequestException, KeyError, ValueError):
        sky = ({}, {})  # the roadmaps then come without water
    days = [roadmap.usual_days(c, a["season"])[0] for c in crops]
    longer = days.index(max(days))
    roads = []
    for i, x in enumerate((a, b)):
        x = {**x, "acres": acres * part[i]}
        if way == "rows":
            x["water_acres"] = acres  # one watering wets the rows of both
        roads.append(roadmap.roadmap(x, lat, lon, today, sky))
    for i, r in enumerate(roads):
        r["assumed_sowing"] = (given if way == "rows" else given[i]) is None
    if way == "rows":
        other = roads[1 - longer]
        for w in other["weeks"]:
            w["waterings"] = []
            w["jobs"] = [j for j in w["jobs"] if j["kind"] != "water"]
        if pair["added"]:  # in the trial the added crop got no fertiliser of its own
            extra = roads[crops.index(pair["b"])]
            for w in extra["weeks"]:
                w["jobs"] = [j for j in w["jobs"] if j["kind"] not in ("feed", "feed_total")]
    apart = abs((date.fromisoformat(roads[0]["sowing"]) - date.fromisoformat(roads[1]["sowing"])).days) > APART
    before, weeks = ([], []) if apart else timeline(*roads, way == "rows", today)
    eff = roadmap.guide()["methods"][a["method"]]
    litres = [r["water"]["left"]["mm"] / eff * roadmap.LITRES_ACRE_MM * acres if r["water"] and r["water"]["left"] else None for r in roads]
    if None in litres:
        use = None
    elif way == "rows":
        use = [round(v, -3) for v in (litres[0], litres[longer], litres[1])]
    else:
        use = [round(o[0] * litres[0] + o[1] * litres[1], -3) for o in options]
    need = [sum(w.get("need") or 0 for w in r["weeks"]) for r in roads]
    listed = [pair["source"]] if pair else []
    for r in roads:
        listed += [s for s in r["sources"] if s not in listed]
    late = whole[1]["calendar"].get("late")
    return {
        "way": way, "acres": acres, "pair": pair, "share": part[0], "first_crop": crops[0], "irrigated": a["water"] != "rainfed", "longer": "ab"[longer],
        "crops": [{"crop": r["crop"], "acres": round(acres * s, 2), "share": s, "sowing": r["sowing"], "harvest": r["harvest"], "assumed_sowing": r["assumed_sowing"],
                   "days": r["days"], "day": r["day"], "stages": r["stages"], "need": n or None, "dry": r["water"]["dry"] if r["water"] else None}
                  for r, s, n in zip(roads, part, need)],
        "options": [{"share": o, "money": cash["rows"][i] if cash else None, "litres": use[i] if use else None} for i, o in enumerate(options)],
        "chosen": {"money": mine["rows"][0] if mine else None, "litres": round(part[0] * litres[0] + part[1] * litres[1], -3) if use else None} if way == "parts"
                  else {"money": cash["rows"][1] if cash else None, "litres": use[1] if use else None},
        "money": {k: v for k, v in cash.items() if k != "rows"} if cash else None,
        "thirsty": None if not all(need) or abs(need[0] - need[1]) < 0.1 * max(need) else "ab"[need.index(max(need))],
        "before": before, "weeks": weeks, "easier": _easier(*roads, whole[1]["calendar"]["window"], late) if way == "parts" and not apart else None, "apart": apart,
        "weather_failed": not sky[0], "sources": listed,
    }
