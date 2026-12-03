"""My Farm: the sourced guide, the sums and the safeguards."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import advisor, farm, field, llm, weather

client = TestClient(app)
BASE = {"district": "Latur", "crop": "gram", "season": "Rabi", "water": "limited", "acres": 2}


def plan(**more):
    r = client.post("/api/farm", json={**BASE, **more})
    assert r.status_code == 200, r.text
    return r.json()


def test_guide_is_sourced_and_consistent():
    g, crops = farm.guide(), advisor.product()["crops"]
    assert sorted(d for ds in g["regions"].values() for d in ds) == sorted(advisor.product()["districts"])
    for row in g["doses"] + g["calendar"]:
        assert row["src"] in g["sources"] and row["season"] in crops[row["crop"]]["seasons"], row
    for d in g["doses"]:
        assert all(0 <= d[k][0] <= d[k][1] for k in "npk")
        if d["split"]:
            assert sum(s[1] for s in d["split"]) == 100 and sum(s[2] for s in d["split"]) == 100, d
    for c, p in g["prices"].items():
        assert c in crops and p["src"] in g["sources"]


def test_without_own_harvests_the_district_figure_stands():
    r = plan()
    assert r["yield"]["n"] == 0
    assert r["yield"]["mid"] == r["district_yield"]["yield"]


def test_one_farm_has_a_wider_range_than_its_district_and_harvests_narrow_it():
    none, two = plan(), plan(harvests=[{"year": "2023-24", "quintals": 7, "acres": 2}, {"year": "2024-25", "quintals": 7, "acres": 2}])
    spread = lambda y: y["high"] / y["low"]
    assert spread(none["yield"]) > spread(two["yield"]) > spread(none["district_yield"])


def test_own_harvests_move_the_estimate_part_of_the_way():
    rec = advisor.crop_detail("Latur", "gram", "Rabi")
    year, kg = rec["history"][-1][:2]
    double = {"year": year, "acres": 1, "quintals": 2 * kg / 100 / farm.ACRES_PER_HA}
    one, three = plan(harvests=[double]), plan(harvests=[double] * 3)
    assert rec["yield"] < one["yield"]["mid"] < three["yield"]["mid"] < 2 * rec["yield"]
    assert one["yield"]["used"][0]["pct"] == 100
    # A farm is less certain than its district, so the range must not shrink.
    assert one["yield"]["high"] / one["yield"]["low"] > rec["high"] / rec["low"]


def test_failed_harvest_counts_and_typing_slip_does_not():
    bad = plan(harvests=[{"year": "2023-24", "acres": 2, "quintals": 0}])
    assert bad["yield"]["n"] == 1 and bad["yield"]["pct"] < 0
    slip = plan(harvests=[{"year": "2023-24", "acres": 2, "quintals": 900}])
    assert slip["yield"]["n"] == 0 and slip["yield"]["used"][0]["odd"]


def test_income_uses_the_weight_farmers_sell():
    r = plan(crop="cotton", season="Kharif", cost_per_acre=10000)
    ha = 2 / farm.ACRES_PER_HA
    assert r["quintals"]["mid"] == pytest.approx(r["yield"]["mid"] * 3 / 100 * ha, abs=0.1)
    assert r["income"]["gross"]["mid"] == pytest.approx(r["quintals"]["mid"] * 8267, rel=0.01)
    assert r["income"]["net"]["mid"] == r["income"]["gross"]["mid"] - 20000
    assert plan(price=7000)["income"]["own_price"]


def test_own_price_is_compared_with_the_government_price():
    own, gov = plan(price=7440.0, cost_per_acre=1000)["income"], plan(cost_per_acre=1000)["income"]
    assert gov["at_official"] is None
    assert own["at_official"]["gross"] == gov["gross"] and own["at_official"]["net"] == gov["net"]
    assert own["at_official"]["pct"] == round(100 * (7440 / gov["price"] - 1))
    assert own["gross"]["mid"] == pytest.approx(gov["gross"]["mid"] * 7440 / gov["price"], abs=110)


def test_no_official_price_means_no_income():
    r = client.post("/api/farm", json={**BASE, "district": "Nashik", "crop": "onion"}).json()
    assert r["official_price"] is None and r["income"] is None


def test_soil_test_changes_the_dose():
    r = plan(soil={"n": 100, "p": 15, "k": 500})["fertiliser"]
    assert r["ratings"] == {"n": "low", "p": "medium", "k": "high"}
    assert r["dose"]["adjusted"] == {"n": [32, 32], "p": [50, 50], "k": [18, 18]}
    assert farm.rating("n", 280) == "medium" and farm.rating("k", 280) == "medium"


def test_bags_deliver_the_nutrients():
    for n, p, k in ((25, 50, 25), (120, 60, 40), (20, 60, 0)):
        for dap in (True, False):
            kg = {name: v["kg"] for name, v in farm.bags(n, p, k, dap).items()}
            assert kg.get("urea", 0) * 0.46 + kg.get("dap", 0) * 0.18 == pytest.approx(n, abs=1)
            assert kg.get("ssp", 0) * 0.16 + kg.get("dap", 0) * 0.46 == pytest.approx(p, abs=1)
            assert kg.get("mop", 0) * 0.60 == pytest.approx(k, abs=1)


def test_dose_from_another_region_is_marked():
    f = farm.fertiliser("bajra", "Kharif", "rainfed", "Nashik", 1, {})
    assert f["dose"]["region"] == "marathwada" and not f["dose"]["own_region"]
    assert farm.fertiliser("sesamum", "Kharif", "rainfed", "Nashik", 1, {})["dose"] is None


def test_calendar_dates_and_timing():
    f = {**BASE, "sowing": date(2026, 11, 5), "price": None, "cost_per_acre": None, "soil": {}, "harvests": [], "crop": "wheat", "district": "Pune"}
    c = farm.my_farm(f, today=date(2026, 11, 22))["calendar"]
    assert c["timing"] == "in" and c["day"] == 17
    now = [s for s in c["steps"] if s.get("state") == "now"]
    assert {"water", "feed"} == {s["kind"] for s in now} and now[0]["dates"][0] == "2026-11-23"
    assert farm.my_farm({**f, "sowing": date(2027, 1, 5)}, today=date(2027, 1, 6))["calendar"]["timing"] == "late"


def test_every_crop_in_every_district_gives_a_plan():
    for r in advisor.product()["records"]:
        f = {"district": r["district"], "crop": r["crop"], "season": r["season"], "acres": 1, "sowing": None, "price": None, "cost_per_acre": None, "soil": {},
             "harvests": [{"year": "2024-25", "quintals": 8, "acres": 1}]}
        for water in advisor.WATER:
            out = farm.my_farm({**f, "water": water})
            assert 0 < out["quintals"]["low"] <= out["quintals"]["mid"] <= out["quintals"]["high"]


@pytest.mark.parametrize("bad", [{"acres": 0}, {"soil": {"ph": 20}}, {"sowing": "1999-01-01"}, {"harvests": [{"year": "last", "quintals": 1, "acres": 1}]}])
def test_bad_input_is_refused(bad):
    assert client.post("/api/farm", json={**BASE, **bad}).status_code == 422


def test_invented_numbers_are_caught():
    facts = {"acres": 2, "date": "2026-11-23", "rain": 12.4, "price": 5958}
    assert llm.invented_numbers("Water on 23 November 2026. Rain 12 mm. Price 5,958.", facts) == []
    assert llm.invented_numbers("२३ नोव्हेंबर, ५९५८ रुपये", facts) == []
    assert llm.invented_numbers("Spray 30 ml per pump", facts) == [30]


def test_weather_rules():
    day = {"date": "2026-07-01", "rain": 0, "max": 30, "min": 22}
    assert [a["key"] for a in weather.alerts([day] * 7)] == ["dry"]
    assert [a["key"] for a in weather.alerts([{**day, "rain": 80}] + [day] * 6)] == ["heavy", "hold"]
    assert {a["key"] for a in weather.alerts([{**day, "rain": 4, "max": 41, "min": 9}] * 7)} == {"heat", "cold"}


def test_field_size_and_class():
    square = [(18.35, 76.55), (18.35, 76.552), (18.3518, 76.552), (18.3518, 76.55)]
    assert field.acres(square) == pytest.approx(10.4, abs=0.2)
    assert [field.classify(x) for x in (10, 50, 90)] == ["weaker", "similar", "greener"]
    tiny = [{"lat": 18.35 + a, "lon": 76.55 + b} for a, b in ((0, 0), (0, 0.00005), (0.00005, 0))]
    assert client.post("/api/farm/field", json={"corners": tiny}).json()["detail"] == "field.size"


def test_crops_side_by_side_use_the_same_figures_as_one_plan():
    c = client.get("/api/farm/choices", params={"district": "Latur", "season": "Kharif", "water": "limited"}).json()["crops"]
    assert len(c) >= 3
    for x in c:
        assert x["good_years"] is None or 0 <= x["good_years"] <= x["years_10"] <= 10
        r = plan(crop=x["crop"], season="Kharif")
        assert r["district_yield"]["yield"] == x["yield"]
        if x["value_per_acre"]:
            assert r["income"]["gross"]["mid"] == pytest.approx(2 * x["value_per_acre"], abs=200)
