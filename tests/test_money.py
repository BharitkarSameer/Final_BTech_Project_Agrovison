"""Costs, target, machines and bad seasons: everything is sourced, adds up, and promises nothing. No network is used."""
import csv

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.config import ROOT
from backend.services import advisor, farm, money
from pipeline import build_money

client = TestClient(app)
TUR = {"district": "Latur", "crop": "tur", "season": "Kharif", "water": "limited", "acres": 5, "cost_per_acre": 14000}


def ask(**more):
    r = client.post("/api/farm/money", json={**TUR, **more})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_data_file_is_what_the_script_makes():
    assert money.data()["costs"] == build_money.costs()
    assert set(money.data()["weather"]) == set(advisor.product()["districts"])


def test_survey_costs_match_the_published_total():
    with (ROOT / "data/official/raw/cost_of_cultivation_maharashtra.csv").open(encoding="utf-8") as fh:
        cotton = next(r for r in csv.DictReader(fh) if r["crop_name"] == "Cotton" and r["year"] == "2021-22")
    g = money.guide("cotton")
    assert g["total"] == pytest.approx(float(cotton["opr_cost"]) / farm.ACRES_PER_HA, abs=60) and g["farms"] == 179
    assert money.guide("safflower") is None  # two farms, and years ago
    assert all(c["farms"] >= 20 for c in money.data()["costs"].values())


def test_target_works_backwards_to_the_same_money():
    t = ask(target=200000)["target"]
    assert not t["met"] and t["more_pct"] == t["price_pct"] > 0
    assert (t["quintals_acre"] * t["price_now"] - 14000) * 5 == pytest.approx(200000, rel=0.02)
    assert (t["usual_acre"] * t["price"] - 14000) * 5 == pytest.approx(200000, rel=0.02)
    assert t["now"] / 5 * t["acres"] == pytest.approx(200000, rel=0.02)
    assert 0 <= t["reached"] <= t["years"] == 10
    assert ask(target=t["now"] - 5000)["target"]["met"]


def test_target_without_profit_or_price():
    t = ask(target=50000, cost_per_acre=60000)["target"]
    assert t["acres"] is None and t["now"] < 0 and t["cost_acre"] is not None
    assert ask(crop="onion", season="Kharif", district="Nashik", target=50000)["target"] is None
    assert ask(crop="onion", season="Kharif", district="Nashik", target=50000, price=1500)["target"]["reached"] is None  # only a state figure


def test_machine_follows_the_worked_example_of_the_notes():
    """Lecture 10: a tiller for 1,50,000 with 10 years of life costs 13,500 + 8,250 + 1,500 + 1,500 a year, and 7,500 for repairs."""
    m = money.machine({"kind": "other", "price": 150000, "rent": 400, "run": 107.5, "acres": 100, "interest": 10})
    assert m["fixed"] == {"wear": 13500, "interest": 8200, "keep": 3000, "repair": 7500} and m["year"] == 32200
    assert m["even_acres"] == pytest.approx(32250 / 292.5, abs=0.1)
    assert m["farms"] == 2 and m["better"] == "same"


def test_machine_advice_turns_with_the_acres():
    base = {"kind": "tractor", "price": 800000, "rent": 1200, "run": 500, "interest": None}
    assert money.machine({**base, "acres": 30})["better"] == "rent"
    assert money.machine({**base, "acres": 600})["better"] == "own"
    assert money.machine({**base, "acres": 30, "run": 1300})["even_acres"] is None


def test_bad_seasons_come_from_the_record():
    past = ask()["seasons"]
    rec = advisor.crop_detail("Latur", "tur", "Kharif")
    sky = money.data()["weather"]["Latur"]
    rel = money.relative(rec["history"])
    assert 2016 not in rel  # a doubtful figure is left out
    dry = past["kinds"]["dry"]["years"]
    assert len(dry) == 5 and max(sky[str(y)]["monsoon"] for y in dry) <= min(sky[str(y)]["monsoon"] for y in rel if y not in dry)
    assert past["kinds"]["late"]["pct"] < -10
    assert ask(crop="mango", district="Ratnagiri", season="Annual")["seasons"] is None


def test_cases_never_beat_the_usual_year():
    cases = {c["kind"]: c for c in ask()["cases"]}
    assert all(c["net"] <= cases["usual"]["net"] for c in cases.values())
    assert cases["bad"]["net"] < cases["usual"]["net"] and cases["both"]["net"] < min(cases["bad"]["net"], cases["price"]["net"])
    assert cases["price"]["gross"] == pytest.approx(0.8 * cases["usual"]["gross"], abs=200)


def test_every_district_crop_and_season_answers():
    for d in advisor.product()["districts"]:
        for c, v in advisor.product()["crops"].items():
            for s in v["seasons"]:
                if advisor.crop_detail(d, c, s):
                    f = {"district": d, "crop": c, "season": s, "water": "rainfed", "acres": 2, "sowing": None, "price": None, "cost_per_acre": None, "soil": {}, "harvests": []}
                    r = money.money(f)
                    assert r["cases"][0]["kind"] == "usual" and r["steps"]["wet"]["steps"]
                    assert s == "Kharif" or r["steps"]["late"] is None


def test_plans_are_sourced_and_use_our_crops():
    crops, p = advisor.product()["crops"], money.plans()
    assert set(p["regions"]) == set(farm.guide()["regions"])
    assert all(s["url"].startswith("http") and s["publisher"] for s in p["sources"].values())
    for name, r in p["regions"].items():
        assert f"plan_{name}" in p["sources"] and r["district"] in farm.guide()["regions"][name]
        for crop, weeks in ((k, v) for k, v in r["late"].items() if k not in ("pages", "rare")):
            assert "Kharif" in crops[crop]["seasons"]
            for w in weeks.values():
                assert w["do"] in ("keep", "mix", "switch", "others") and (w["do"] not in ("mix", "switch") or w.get("with") or w.get("to"))
                assert {c for k in ("with", "to", "or") for c in w.get(k, [])} <= set(crops)


def test_steps_suit_the_farm():
    dry = lambda **m: ask(**m)["steps"]["dry"]
    assert "save" in dry()["steps"] and "save" not in dry(water="rainfed")["steps"]
    assert dry(crop="soybean")["resow"] == 50 and dry()["resow"] == 75
    wheat = ask(district="Nagpur", crop="wheat", season="Rabi")["steps"]
    assert wheat["dry"]["then"] == ["gram", "safflower"] and wheat["late"] is None
    cotton = ask(district="Akola", crop="cotton")["steps"]["late"]["weeks"]
    assert [w["do"] for w in cotton] == ["keep", "switch", "switch", "switch"]


def test_bad_input_is_refused():
    assert client.post("/api/farm/money", json={**TUR, "target": -1}).status_code == 422
    assert client.post("/api/farm/money", json={**TUR, "district": "Atlantis"}).status_code in (404, 422)


def test_cane_is_not_dried_and_its_price_does_not_fall():
    cane = ask(district="Kolhapur", crop="sugarcane", season="Annual", water="assured")
    assert not {"price", "both"} & {c["kind"] for c in cane["cases"]}
    assert "shelter" not in cane["steps"]["wet"]["steps"]
    assert "shelter" in ask()["steps"]["wet"]["steps"]
