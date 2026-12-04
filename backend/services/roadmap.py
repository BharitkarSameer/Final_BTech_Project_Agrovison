"""A season from sowing to harvest, week by week: growth stage, jobs, fertiliser and water.

Water follows FAO-56: a store in the root zone that rain and irrigation fill and the crop empties each day
(crop use = Kc x reference evaporation). Past days use the weather that came, the next seven the forecast, and the rest
is played through with each of the last ten years. Nothing is stored."""
from __future__ import annotations

import json
import os
from copy import copy
from datetime import date, timedelta
from functools import lru_cache
from statistics import mean, median

from backend.config import CACHE_DIR, ROADMAP_GUIDE_PATH
from backend.services import farm, follow, weather

STAGES = ("start", "growth", "peak", "ripening")  # FAO: initial, development, mid-season, late season
LITRES_ACRE_MM = 4046.86
FIRST_ROOTS = 0.3  # m, roots and wetted soil just after sowing (FAO-56 chapter 8)
YEARS = 10
SKY = "et0_fao_evapotranspiration,precipitation_sum"
LEGUMES = {"gram", "tur", "moong", "urad", "soybean", "groundnut"}
# Where the season has no published sowing window: an ordinary start, shown as our assumption.
USUAL_START = {"Kharif": "06-25", "Rabi": "11-01", "Summer": "02-01", "Annual": "01-15"}


@lru_cache(maxsize=1)
def guide() -> dict:
    return json.loads(ROADMAP_GUIDE_PATH.read_text(encoding="utf-8"))


def source(key: str) -> dict:
    return guide()["sources"].get(key) or farm.guide()["sources"][key]


def supported(crop: str) -> bool:
    return crop in guide()["crops"]


def usual_days(crop: str, season: str) -> tuple[int, str]:
    c = guide()["crops"][crop]
    return tuple(c.get("days_by", {}).get(season) or (c["days"], c["days_src"]))


class Crop:
    """One crop's curve, with the FAO stages stretched to the season length in use."""

    def __init__(self, name: str, days: int, published: bool = False, deep: bool = False):
        """published: water only at the times ICAR names. deep: the crop lives on stored or rain water, so its roots go further."""
        c = guide()["crops"][name]
        self.c, self.days, self.published = c, days, published
        self.root = c["root"][1 if deep else 0]
        scale = days / sum(c["stages"])
        ends, total = [], 0.0
        for s in c["stages"]:
            total += s * scale
            ends.append(round(total))
        ends[-1] = days
        self._set(ends)

    def _set(self, ends: list[int]) -> None:
        self.ends = ends
        self.last_water = self.days - self.c["stop"] if "stop" in self.c else ends[2] + (self.days - ends[2]) // 2

    def flowering_on(self, day: int) -> Crop:
        """The same crop with its peak stage starting on this day. The harvest day belongs to the variety and stays."""
        out = copy(self)
        a, b, c, d = self.ends
        out._set([a, day, day + round((d - day) * (c - b) / (d - b)), d])
        return out

    def stage(self, day: int) -> int:
        return next((i for i, e in enumerate(self.ends) if day < e), 3)

    def kc(self, day: int) -> float:
        ini, mid, end = self.c["kc"]
        a, b, c, d = self.ends
        if day < a:
            return ini
        if day < b:
            return ini + (mid - ini) * (day - a) / max(b - a, 1)
        if day < c:
            return mid
        return mid + (end - mid) * min((day - c) / max(d - c, 1), 1)

    def store(self, day: int, soil: str) -> tuple[float, float]:
        """Total and easily used water in the root zone, in mm."""
        grown = min(day / max(self.ends[1], 1), 1)
        top = min(FIRST_ROOTS, self.root)
        taw = 1000 * guide()["soils"][soil] * (top + (self.root - top) * grown)
        return taw, taw * self.c["p"]

    def one_watering(self, soil: str) -> int:
        """FAO's practical depth of a single watering, in mm at the roots."""
        return guide()["depths"][self.c["rooting"]][soil]


def after_watering(used: float, light: bool, once: int) -> float:
    """A full watering wets the whole root zone, a light one counts as half of FAO's practical depth."""
    return max(used - once / 2, 0.0) if light else 0.0


def run(crop: Crop, soil: str, first: int, used: float, sky: list[tuple[float, float]], water: bool, key_days=(), told=None, had=(), force: int | None = None):
    """Play days through. sky is (evaporation, rain) for each. Returns the store at the end, waterings {day: mm} and the stress per day.
    Each published period gets one watering. told: waterings the farmer gave, {day: light}.
    had: days already watered before this stretch. force: a day on which the crop must get water."""
    given, stress = {}, []
    told_days = tuple(told or ())
    # A published watering that the wet soil did not need, or that was missed, waits until the soil dries or the next one is due.
    starts = sorted(a for a, _ in key_days)
    open_days = [(a, b, next((s for s in starts if s > b), b + 1)) for a, b in key_days]
    for i, (et0, rain) in enumerate(sky):
        day = first + i
        taw, raw = crop.store(day, soil)
        once = crop.one_watering(soil)
        used = min(max(used - rain, 0.0), taw)
        if told and day in told:
            used = after_watering(used, told[day], once)
        elif day == force:
            given[day] = min(used, once)
            used -= given[day]
        elif water and (
            any(a <= day < end and not any(a <= d < end for d in (*had, *told_days, *given)) and used >= (0.4 * raw if day <= b else min(raw, once)) for a, b, end in open_days)
            if crop.published else 0 < day <= crop.last_water and used >= min(raw, once)
        ):
            # Deep roots hold more than one watering should bring, so a published watering does not fill them.
            given[day] = min(used, once) if crop.published else used
            used -= given[day]
        ks = 1.0 if used <= raw else max((taw - used) / (taw - raw), 0.0)
        stress.append(ks)
        used = min(used + ks * crop.kc(day) * et0, taw)
    return used, given, stress


def plan_start(crop: str, season: str, water: str, today: date) -> date:
    """The day to plan from when the farmer has not named one: today inside the advised window, otherwise its next first day."""
    row = farm._pick(farm.guide()["calendar"], crop, season, water)
    a, b = row["window"] if row else (USUAL_START[season], USUAL_START[season])
    b = max(b, (row or {}).get("late") or b)
    if a <= today.strftime("%m-%d") <= b:
        return today
    start = date.fromisoformat(f"{today.year}-{a}")
    return start if start >= today else start.replace(year=today.year + 1)


def _about(step: dict, crop: Crop) -> tuple[int, int]:
    """Days after sowing for a job. Jobs tied to a growth stage get the stage's usual place, and the page names the stage."""
    if step["from"] is not None:
        return step["from"], step["to"]
    a, b, c, _ = crop.ends
    at = {"tillering": a, "panicle": b - 7, "flowering": b, "podfill": (b + c) // 2, "boll": (b + c) // 2}[step["stage"]]
    return at, at + 7


def _jobs(f: dict, crop: Crop, r: dict, sowing: date, today: date, f_done: dict, fed: int | None) -> list[dict]:
    day = (today - sowing).days
    jobs, rounds = [], 0
    kg = r["fertiliser"].get("kg")
    for s in r["calendar"]["steps"]:
        a, b = _about(s, crop)
        if a >= crop.days:
            continue
        j = {"kind": s["kind"], "day": a, "to": b, "stage": s["stage"]}
        if s["kind"] == "feed":
            part = [kg["n"] * s["n_pct"] / 100, kg["p"] * s["pk_pct"] / 100, kg["k"] * s["pk_pct"] / 100]
            j |= {"plain": farm.bags(*part, False), "with_dap": farm.bags(*part, True), "n_pct": s["n_pct"], "pk_pct": s["pk_pct"]}
            rounds += 1
            j["round"] = rounds
        jobs.append(j)
    if r["fertiliser"]["dose"] and not r["fertiliser"]["dose"]["split"]:
        jobs.append({"kind": "feed_total", "day": 0, "to": 0, "stage": None, "plain": r["fertiliser"]["plain"], "with_dap": r["fertiliser"]["with_dap"]})
    seed = next((s for s in guide()["seed"] if s["crop"] == f["crop"] and s["season"] == f["season"]), None)
    first = [{"kind": "soil_test"}] if not any(f["soil"].get(k) for k in "npk") else []
    first += [{"kind": "land"}]
    if not crop.c.get("planted"):
        first += [{"kind": "seed", "kg": [round(v * f["acres"], 1) for v in seed["kg_acre"]] if seed and seed["kg_acre"] else None}]
        first += [{"kind": "treat", "legume": f["crop"] in LEGUMES}]
    jobs += [{"day": -14, "to": -1, "stage": None, **j} for j in first]
    jobs.append({"kind": "plant" if crop.c.get("planted") or f["crop"] == "sugarcane" else "sow", "day": 0, "to": 0, "stage": None,
                 "spacing": seed["spacing"] if seed else None})
    jobs += [{"kind": "stand", "day": 8, "to": 13, "stage": None}, {"kind": "scout", "day": crop.ends[0], "to": crop.ends[0] + 6, "stage": None},
             {"kind": "scout", "day": crop.ends[1], "to": crop.ends[1] + 6, "stage": None},
             {"kind": "harvest", "day": (crop.days - 1) // 7 * 7, "to": crop.days, "stage": None}]
    jobs.sort(key=lambda j: j["day"])
    count, ticked = {}, any(k.startswith("feed") for k in f_done)
    for j in jobs:
        count[j["kind"]] = count.get(j["kind"], 0) + 1
        j["id"] = f"{j['kind']}{count[j['kind']]}"
        j["dates"] = [(sowing + timedelta(j["day"])).isoformat(), (sowing + timedelta(j["to"])).isoformat()]
        j["state"] = "past" if j["to"] + 2 < day else "now" if j["day"] <= day + 6 else "later"
        j["tick"] = j["kind"] not in ("water", "sow", "plant")  # waterings have a list of their own, and sowing has its date
        if j["id"] in f_done:
            j |= {"state": "done", "done": f_done[j["id"]].isoformat()}
        elif j["kind"] == "feed" and fed is not None and not ticked and j["round"] <= fed:
            j["state"] = "done"
        elif j["state"] == "past" and f["sowing"]:
            late = follow.job_state(j["kind"], j["to"], crop.ends[1], day)
            j["state"] = late or ("missed" if j["kind"] == "feed" and (fed is not None or ticked) else "past")
    return jobs


def _rows(d: dict) -> dict:
    return {t: (e, r) for t, e, r in zip(d["time"], d["et0_fao_evapotranspiration"], d["precipitation_sum"]) if e is not None and r is not None}


def _finished_years(at: dict, last_year: int) -> dict:
    """Years that are over do not change, and the weather service limits long requests, so each place is asked for them once."""
    path = CACHE_DIR / f"sky_{at['latitude']}_{at['longitude']}_{last_year}.json"
    try:
        return {k: tuple(v) for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError):
        pass
    rows = _rows(weather._get(weather.ARCHIVE, {**at, "start_date": f"{last_year - YEARS - 1}-01-01", "end_date": f"{last_year}-12-31", "daily": SKY}, 60)["daily"])
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(f".{os.getpid()}.tmp")
        part.write_text(json.dumps(rows), encoding="utf-8")
        part.replace(path)
    except OSError:
        pass  # only a saving
    return rows


def _sky(lat: float, lon: float, today: date):
    """Evaporation and rain: what came, and the forecast."""
    at = {"latitude": round(lat, 1), "longitude": round(lon, 1), "timezone": "Asia/Kolkata"}
    end = today - timedelta(3)
    past = dict(_finished_years(at, end.year - 1))
    past |= _rows(weather._get(weather.ARCHIVE, {**at, "start_date": f"{end.year}-01-01", "end_date": end.isoformat(), "daily": SKY}, 43200)["daily"])
    near = _rows(weather._get(weather.FORECAST, {**at, "past_days": 14, "forecast_days": 8, "daily": SKY}, 3600)["daily"])
    return past, {k: v for k, v in near.items() if k not in past}


def water_plan(f: dict, crop: Crop, sowing: date, today: date, key_days: list, past: dict, near: dict, rep: follow.Reports, wilted: bool = False) -> dict | None:
    soil, irrigated = f["soil_type"], f["water"] != "rainfed"
    known = {**past, **near}
    day = max((today - sowing).days, 0)
    dates = [sowing + timedelta(i) for i in range(crop.days)]
    back = lambda d, n: weather._same_day(d, d.year - n).isoformat()
    last = max(past)
    # A year counts if its record covers the whole season.
    shifts = [n for n in range(1, YEARS + 3) if back(dates[-1], n) <= last and all(back(d, n) in past for d in dates)][:YEARS]
    if len(shifts) < 8:
        return None
    usual = [(mean(past[back(d, n)][0] for n in shifts), mean(past[back(d, n)][1] for n in shifts)) for d in dates]
    real = [known.get(d.isoformat()) for d in dates]

    done = rep.rained([real[i] or (usual[i][0], 0.0) for i in range(min(day, crop.days))])
    real[:len(done)] = done
    known = min(rep.known, len(done)) if rep.known is not None else len(done)
    once = crop.one_watering(soil)
    used, before, _ = run(crop, soil, 0, 0.0, done[:known], irrigated, key_days)
    used, _, _ = run(crop, soil, known, used, done[known:], False, told=rep.told)
    if day in rep.told:
        used = after_watering(used, rep.told[day], once)
    had = [*before, *rep.told]
    force = day if wilted and irrigated and used >= once / 2 else None
    runs = {}
    for n in shifts:
        ahead = [real[i] or past[back(dates[i], n)] for i in range(day, crop.days)]
        runs[n] = run(crop, soil, day, used, ahead, irrigated, key_days, had=had, force=force)
    total = {n: sum(r[1].values()) for n, r in runs.items()}
    middle = median(total.values())
    typical = min(shifts, key=lambda n: (abs(total[n] - middle), n))
    gross = lambda mm: mm / guide()["methods"][f["method"]]
    litres = lambda mm: round(gross(mm) * LITRES_ACRE_MM * f.get("water_acres", f["acres"]), -3)
    water = [{"day": d, "date": dates[d].isoformat(), "mm": round(mm), "litres": litres(mm), "stage": STAGES[crop.stage(d)],
              "key": any(a <= d <= b for a, b in key_days) or crop.stage(d) == 2, "forecast": dates[d].isoformat() in near}
             for d, mm in runs[typical][1].items()]
    by_size = sorted(total.values())
    weeks = []
    for w in range(0, crop.days, 7):
        span = range(w, min(w + 7, crop.days))
        gone = span[-1] < day
        weeks.append({
            "need": round(sum(crop.kc(i) * (real[i] or usual[i])[0] for i in span)),
            "rain": round(sum((real[i] or usual[i])[1] if gone else usual[i][1] for i in span)), "rain_real": gone,
            "dry_years": None if irrigated or span[0] < day else sum(mean(r[2][i - day] for i in span) < 0.8 for r in runs.values()),
        })
    # Weeks in which a crop on rain usually runs short, leaving out ripening, when a dry soil does little harm.
    short = [i for i, w in enumerate(weeks) if (w["dry_years"] or 0) >= len(shifts) / 2 and i * 7 <= crop.last_water]
    taw, raw = crop.store(min(day, crop.days - 1), soil)
    sown = sowing <= today and day < crop.days
    state = "dry" if used >= raw else "soon" if used >= 0.6 * min(raw, once) else "fine"
    # The guide lets some crops dry between waterings, so a dry soil alone is no reason to water them.
    if crop.published and state != "fine" and not (water and water[0]["day"] <= day + 2):
        state = "wait"
    if force is not None:
        state = "dry"
    if day > crop.last_water and not water:
        state = "late"
    out = {
        "weeks": weeks, "waterings": water, "years": len(shifts), "typical_year": sowing.year - typical,
        "left": {"mm": round(middle), "litres": litres(middle), "count": len(water),
                 "wet_litres": litres(by_size[1]), "dry_litres": litres(by_size[-2])} if irrigated else None,
        "once": once, "now": None,
        "dry": [(sowing + timedelta(short[0] * 7)).isoformat(), (sowing + timedelta(min(short[-1] * 7 + 6, crop.days - 1))).isoformat()] if short else None,
    }
    if sown:
        out["now"] = {
            "used": round(used), "litres": litres(min(used, once) if crop.published else used) if irrigated else None, "easy": round(raw), "all": round(taw),
            "state": state,
            "basis": "told" if rep.known is not None else "assumed" if irrigated else "rain", "next": water[0] if water else None,
            "assumed_last": dates[max(before)].isoformat() if before and rep.known is None else None,
            "rain_week": sum(x[1] for x in done[-7:]),
        }
    return out


def _changes(told_plan, rep: follow.Reports, moved: str | None, plain: Crop, crop: Crop) -> list[dict]:
    """What each kind of answer did to the plan, added one after the other: from the plan without answers to the plan shown."""
    steps = [("water", lambda: told_plan(plain, rep.without("rain"), False))] if rep.known is not None else []
    if rep.rain:
        steps.append(("rain", lambda: told_plan(plain, rep, False)))
    if moved and crop is not plain:
        steps.append((moved, lambda: told_plan(crop, rep, False)))
    if rep.wilted:
        steps.append(("wilted", lambda: told_plan(crop, rep, True)))
    if not steps:
        return []
    short = lambda n: {"used": n["used"], "next": n["next"]["date"] if n["next"] else None}
    was, out = short(told_plan(plain, rep.without("told", "dry", "rain"), False)["now"]), []
    for key, plan in steps:
        now = short(plan()["now"])
        out.append({"key": key, "was": was, "now": now, "same": was == now})
        was = now
    return out


def roadmap(f: dict, lat: float, lon: float, today: date | None = None, sky=None) -> dict | None:
    """f is the farm as My farm knows it, with the answers of RoadmapBody."""
    if not supported(f["crop"]):
        return None
    today = today or date.today()
    days, days_src = usual_days(f["crop"], f["season"])
    usual = days
    days = f.get("season_days") or days
    sowing = f["sowing"] or plan_start(f["crop"], f["season"], f["water"], today)
    dry_land = f["water"] == "rainfed"
    published = not dry_land and f"{f['crop']}|{f['season']}" in guide()["follow_published"]
    # Thin, light soil stops the roots. Gram is grown on stored moisture with one or two waterings.
    crop = Crop(f["crop"], days, published, deep=(dry_land or f["crop"] == "gram") and f["soil_type"] != "light")
    r = farm.my_farm({**f, "sowing": sowing}, today)
    if r is None:
        return None
    day = (today - sowing).days
    growing = f["sowing"] is not None and 0 <= day < days
    rep = follow.Reports(f, sowing, today)
    asks = follow.asks_flowering(r["calendar"]["steps"])
    plain, moved = crop, None
    if growing and asks:
        start, moved = follow.flowering(rep, crop.ends)
        crop = crop.flowering_on(start) if start is not None else crop
    f_done = {k: d for k, d in (f.get("done") or {}).items() if sowing - timedelta(60) <= d <= today}
    jobs = _jobs(f, crop, r, sowing, today, f_done, f.get("fed"))
    key_days = [(j["day"], j["to"]) for j in jobs if j["kind"] == "water"]
    water, failed, changes = None, False, []
    if not crop.c.get("ponded"):
        try:
            past, near = sky or _sky(lat, lon, today)

            def told_plan(c: Crop, reports: follow.Reports, wilted: bool) -> dict | None:
                windows = key_days if c is crop else [(j["day"], j["to"]) for j in _jobs(f, c, r, sowing, today, {}, None) if j["kind"] == "water"]
                return water_plan(f, c, sowing, today, windows, past, near, reports, wilted)

            water = told_plan(crop, rep, rep.wilted)
            if water and water["now"]:
                changes = _changes(told_plan, rep, moved, plain, crop)
        except (weather.requests.RequestException, KeyError, ValueError):
            failed = True  # the jobs and dates are still worth showing
    weeks = []
    for i, a in enumerate(range(0, days, 7)):
        b = min(a + 6, days - 1)
        weeks.append({
            "n": i + 1, "from": (sowing + timedelta(a)).isoformat(), "to": (sowing + timedelta(b)).isoformat(),
            "stage": STAGES[crop.stage(a)], "state": "past" if b < day else "now" if a <= day <= b else "later",
            "jobs": [j for j in jobs if a <= j["day"] <= b or (b == days - 1 and j["day"] > b)],
            "waterings": [w for w in water["waterings"] if a <= w["day"] <= b] if water else [],
            **({k: water["weeks"][i][k] for k in ("need", "rain", "rain_real", "dry_years")} if water else {}),
        })
    for w in weeks:  # work that is late but still useful belongs to this week
        if w["state"] == "now":
            late = [j for j in jobs if j["state"] == "late" and j["day"] >= 0 and j not in w["jobs"]]
            for x in weeks:
                x["jobs"] = [j for j in x["jobs"] if j not in late]
            w["jobs"] = late + w["jobs"]
    if not water and crop is not plain:
        changes = [{"key": moved, "was": None, "now": None, "same": True}]
    if moved == "flowerOdd":
        changes.append({"key": moved, "was": None, "now": None, "same": True})
    followed = None
    if growing:
        seen = f.get("seen")
        if seen:
            seen = {**seen, "day": (seen["date"] - sowing).days}
        now = water["now"] if water else None
        due = [j for j in jobs if j["tick"] and 0 <= j["day"] <= day and j["kind"] != "harvest"]
        followed = {
            "findings": follow.findings(rep, jobs, now, now["rain_week"] if now else None, seen if seen and seen["day"] >= 0 else None, STAGES[crop.stage(day)], f.get("scan", False)),
            "changes": changes, "done": sum(j["state"] == "done" for j in due), "due": len(due),
            "asks_flowering": asks and day >= crop.ends[0], "last_check": rep.checks[-1]["date"].isoformat() if rep.checks else None,
        }
    few = guide()["few_waterings"].get(f["crop"]) if f["water"] == "limited" else None
    srcs = ["fao56", "fao_depth", "fao_eff"] if water and f["water"] != "rainfed" else ["fao56"]
    seed = next((s for s in guide()["seed"] if s["crop"] == f["crop"] and s["season"] == f["season"]), None)
    srcs += [s for s in (days_src, seed["src"] if seed else None) if s and s not in srcs]
    listed = [source(s) for s in srcs]
    for s in (r["calendar"]["source"], (r["fertiliser"]["dose"] or {}).get("source")):
        if s and s not in listed:
            listed.append(s)
    return {
        "crop": f["crop"], "sowing": sowing.isoformat(), "assumed_sowing": f["sowing"] is None, "timing": r["calendar"]["timing"],
        "window": r["calendar"]["window"], "day": day, "days": days, "usual_days": usual, "harvest": (sowing + timedelta(days)).isoformat(),
        "state": "before" if day < 0 else "over" if day >= days else "growing", "like": crop.c["like"], "ponded": bool(crop.c.get("ponded")), "published": published,
        "stages": [{"key": k, "from": (sowing + timedelta(a)).isoformat(), "to": (sowing + timedelta(b - 1)).isoformat(), "days": b - a}
                   for k, a, b in zip(STAGES, [0, *crop.ends], crop.ends)],
        "before": [j for j in jobs if j["day"] < 0], "weeks": weeks, "water": {k: water[k] for k in ("now", "left", "years", "typical_year", "once", "dry")} if water else None,
        "weather_failed": failed, "few": {k: v for k, v in few.items() if k != "src"} if few else None, "sources": listed,
        "method": f["method"], "soil_type": f["soil_type"], "irrigated": f["water"] != "rainfed", "follow": followed,
    }
