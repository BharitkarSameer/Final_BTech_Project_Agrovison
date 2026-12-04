"""Figures for the money and risk part of My farm (backend/services/money.py), from two files that are already stored:

1. What it costs to grow a crop, item by item: the government's cost survey, newest year, in rupees per hectare.
2. The weather of each year in each district: June rain, monsoon rain, and how warm each season was (NASA POWER).

Run: python -m pipeline.build_money   (no internet needed)
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from statistics import mean

from backend.config import MONEY_PATH, ROOT

RAW = ROOT / "data" / "official" / "raw"
YEAR = "2021-22"
FEWEST_FARMS = 20
CROPS = {"Paddy": "rice", "Wheat": "wheat", "Jowar": "jowar", "Bajra": "bajra", "Maize": "maize", "Tur (Arhar)": "tur", "Moong": "moong", "Urad": "urad",
         "Gram": "gram", "Groundnut": "groundnut", "Soyabean": "soybean", "Cotton": "cotton", "Onion": "onion", "Sugarcane": "sugarcane"}
ITEMS = {
    "seed": ["seed"], "fertiliser": ["fertilizer"], "manure": ["manure"], "protection": ["insecticides"],
    "labour": ["hmn_lab_attached", "hmn_lab_casual"], "machine": ["mch_lab_hired", "mch_lab_owned"], "bullock": ["ani_lab_hired", "ani_lab_owned"],
    "water": ["irrigation_chrg"], "other": ["crop_insurance", "misc", "contractor_pay", "interest_on_wrk_cap"], "family": ["hmn_lab_family"],
}
SEASONS = {"Kharif": [(m, 0) for m in range(6, 11)], "Rabi": [(11, 0), (12, 0), (1, 1), (2, 1), (3, 1)], "Summer": [(m, 1) for m in range(2, 6)]}


def costs() -> dict:
    out = {}
    with (RAW / "cost_of_cultivation_maharashtra.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            crop = CROPS.get(r["crop_name"])
            if r["year"] != YEAR or not crop or float(r["num_holdings_sample"]) < FEWEST_FARMS:
                continue
            items = {k: round(sum(float(r[f"opr_cost_{c}"] or 0) for c in cols)) for k, cols in ITEMS.items()}
            if abs(sum(items.values()) - float(r["opr_cost"])) > 10:
                raise ValueError(f"{crop}: the items do not add up to the published total")
            out[crop] = {"items": items, "farms": int(float(r["num_holdings_sample"])), "quintals": float(r["derived_yield"])}
    return dict(sorted(out.items()))


def weather() -> dict:
    at = defaultdict(dict)
    with (RAW / "nasa_power_monthly.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            at[r["district"]][int(r["year"]), int(r["month"])] = (float(r["rain_mm"]), float(r["temp_c"]))
    out = {}
    for d, m in sorted(at.items()):
        out[d] = {}
        for y in sorted({k[0] for k in m}):
            if not all((y, k) in m for k in (6, 7, 8, 9)):
                continue
            warm = {}
            for s, months in SEASONS.items():
                got = [m.get((y + o, k)) for k, o in months]
                warm[s] = round(mean(g[1] for g in got), 2) if all(got) else None
            out[d][y] = {"june": round(m[y, 6][0]), "monsoon": round(sum(m[y, k][0] for k in (6, 7, 8, 9))), "warm": warm}
    return out


if __name__ == "__main__":
    c, w = costs(), weather()
    MONEY_PATH.write_text(json.dumps({"cost_year": YEAR, "costs": c, "weather": w}, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(c)} crops with costs, {len(w)} districts, {min(map(len, w.values()))} to {max(map(len, w.values()))} years")
