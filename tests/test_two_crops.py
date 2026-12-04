"""Two crops together: the pairs are sourced, the land and the money add up, and clashes are found. No network is used."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import advisor, roadmap, two_crops
from tests.test_roadmap import FARM, TODAY, sky

client = TestClient(app)
KHARIF = {**FARM, "season": "Kharif", "water": "limited", "acres": 4, "sowing": None}


def plan(a, b, way="parts", share=None, weather=None, first=None, second=None):
    return two_crops.two({**KHARIF, "crop": a, **(first or {})}, {**KHARIF, "crop": b, **(second or {})}, way, share, 18.4, 76.6, TODAY, weather or sky())


def test_pairs_are_sourced_and_use_our_crops_and_districts():
    g, product = two_crops.guide(), advisor.product()
    for p in g["pairs"]:
        assert p["season"] in product["crops"][p["a"]]["seasons"] and p["season"] in product["crops"][p["b"]]["seasons"]
        assert two_crops.source(p["src"])["url"].startswith("http") and p["page"]
        assert p["place"] is None or p["place"] in g["places"]
        assert roadmap.supported(p["a"]) and roadmap.supported(p["b"])
        assert "trial" not in p or set(g["trials"][p["trial"]]["together"]) == {p["a"], p["b"]}
    assert {d for ds in g["places"].values() for d in ds} <= set(product["districts"])


def test_each_pair_comes_once_and_the_area_has_its_own_ratio():
    latur = two_crops.pairs("Latur", "Kharif")
    assert len({(p["a"], p["b"]) for p in latur}) == len(latur)
    ratio = lambda d: next(p["rows"] for p in two_crops.pairs(d, "Kharif") if (p["a"], p["b"]) == ("cotton", "tur"))
    assert ratio("Latur") == [6, 1] and ratio("Akola") == [6, 2]
    assert two_crops.pairs("Ratnagiri", "Kharif") == []


def test_shares_are_counted_by_rows():
    by = {(p["a"], p["b"]): p["shares"] for p in two_crops.pairs("Latur", "Kharif")}
    assert by["soybean", "tur"] == [0.667, 0.333]
    assert by["cotton", "moong"] == [1.0, 0.25]  # one 30 cm row in each 120 cm of full cotton


def test_parts_share_out_land_money_and_water():
    r = plan("tur", "soybean", share=0.25)
    assert [c["acres"] for c in r["crops"]] == [1, 3]
    rows = r["options"]
    assert r["chosen"]["money"] == rows[3]["money"] and r["chosen"]["litres"] == rows[3]["litres"]
    assert rows[2]["money"]["mid"] == pytest.approx((rows[0]["money"]["mid"] + rows[4]["money"]["mid"]) / 2, abs=100)
    assert all(o["money"]["bad"] < o["money"]["mid"] for o in rows)
    # Two crops rarely fail in the same years, so a mix is never worse in its bad years than the mix of their bad years.
    assert rows[2]["money"]["bad"] >= (rows[0]["money"]["bad"] + rows[4]["money"]["bad"]) / 2 - 100
    assert r["money"] == {"kind": "gross", "own_price": [False, False], "years": 10, "bad_years": 3}


def test_the_first_share_is_the_one_that_does_best_in_bad_years():
    r = plan("tur", "soybean")
    best = max(r["options"][1:-1], key=lambda o: o["money"]["bad"])
    assert r["share"] == best["share"][0]


def test_costs_are_taken_off_only_when_both_are_known():
    cost = lambda a, b: plan("tur", "soybean", share=0.5, first={"cost_per_acre": a}, second={"cost_per_acre": b})
    none, one, both = cost(None, None), cost(9000, None), cost(9000, 11000)
    assert one["chosen"] == none["chosen"] and one["money"]["kind"] == "gross"
    assert both["money"]["kind"] == "net" and none["chosen"]["money"]["mid"] - both["chosen"]["money"]["mid"] == pytest.approx(2 * 9000 + 2 * 11000, abs=100)


def test_rows_go_in_together_and_share_the_water():
    r = plan("tur", "soybean", "rows")
    a, b = r["crops"]
    assert a["sowing"] == b["sowing"] == "2027-06-20" and a["assumed_sowing"] and b["assumed_sowing"]
    assert r["longer"] == "a" and {x["who"] for w in r["weeks"] for x in w["waterings"]} == {"a"}
    # One watering wets the whole field, so its litres are those of the longer crop on all four acres.
    assert r["options"][1]["litres"] == r["options"][0]["litres"]
    between = [w for w in r["weeks"] if w["clash"]]
    assert len(between) == 1 and between[0]["clash"] == ["between"]
    assert any(j["kind"] == "harvest" and j["who"] == "b" for j in between[0]["jobs"])


def test_an_added_crop_leaves_cotton_whole_and_gets_no_fertiliser():
    for first, second in (("cotton", "moong"), ("moong", "cotton")):
        r = plan(first, second, "rows")
        land = {c["crop"]: c["acres"] for c in r["crops"]}
        assert land == {"cotton": 4, "moong": 1}
        fed = {"ab"[[first, second].index("cotton")]}
        assert {j["who"] for w in r["weeks"] for j in w["jobs"] if j["kind"].startswith("feed")} == fed


def test_rows_need_a_recommended_pair():
    assert plan("bajra", "soybean", "rows") is None
    assert plan("tur", "tur") is None


def test_every_job_is_on_the_common_timeline_once():
    r = plan("tur", "soybean", share=0.5)
    seen = [j for j in r["before"] + [j for w in r["weeks"] for j in w["jobs"]]]
    for who, crop in (("a", "tur"), ("b", "soybean")):
        alone = roadmap.roadmap({**KHARIF, "crop": crop, "acres": 2, "sowing": date.fromisoformat(r["crops"]["ab".index(who)]["sowing"])}, 18.4, 76.6, TODAY, sky())
        want = [j["kind"] for j in alone["before"] + [j for w in alone["weeks"] for j in w["jobs"]]]
        assert sorted(j["kind"] for j in seen if j["who"] in (who, "both")) == sorted(want)
    a = date.fromisoformat(r["weeks"][0]["from"])
    assert all(date.fromisoformat(w["from"]) == a + timedelta(7 * i) for i, w in enumerate(r["weeks"]))


def test_clashes_of_work_and_water():
    same = date(2027, 6, 24)
    r = plan("tur", "soybean", share=0.5, first={"sowing": same}, second={"sowing": same})
    assert "work" in r["weeks"][0]["clash"]  # both are sown that week
    assert r["easier"] is None  # the farmer has named the date
    both = [w for w in r["weeks"] if "water" in w["clash"]]
    assert both and all({x["who"] for x in w["waterings"]} == {"a", "b"} and w["litres"] == sum(x["litres"] for x in w["waterings"]) for w in both)


def test_a_later_sowing_is_advised_only_when_it_helps():
    r = plan("tur", "soybean", share=0.5)
    assert r["easier"] and r["easier"]["now"] < r["easier"]["was"] and r["easier"]["date"][5:] <= "07-05"


def test_both_wait_for_the_next_season_when_the_time_of_one_has_passed():
    rabi = {"season": "Rabi", "water": "assured"}
    r = plan("wheat", "gram", share=0.5, first=rabi, second=rabi)
    assert [c["sowing"] for c in r["crops"]] == ["2027-11-01", "2027-10-25"] and not r["apart"]
    r = plan("wheat", "gram", share=0.5, first={**rabi, "sowing": date(2026, 11, 20)}, second=rabi)
    assert r["apart"] and r["weeks"] == []


def test_a_crop_without_a_price_gives_no_money():
    r = plan("onion", "soybean", share=0.5)
    assert r["money"] is None and r["chosen"]["money"] is None and r["chosen"]["litres"]


def test_rain_fed_land_has_no_litres():
    r = plan("tur", "soybean", share=0.5, first={"water": "rainfed"})
    assert not r["irrigated"] and all(o["litres"] is None for o in r["options"])


def test_without_weather_the_jobs_still_come():
    r = plan("tur", "soybean", share=0.5, weather=({}, {}))
    assert r["weather_failed"] and r["weeks"] and r["options"][0]["litres"] is None and r["thirsty"] is None


def test_api(monkeypatch):
    monkeypatch.setattr(roadmap, "_sky", lambda *a: sky())
    pairs = client.get("/api/farm/pairs", params={"district": "Latur", "season": "Kharif"}).json()["pairs"]
    assert any(p["trial"] and p["trial"]["source"]["url"] for p in pairs)
    farm = {"district": "Latur", "crop": "tur", "season": "Kharif", "acres": 3}
    ask = lambda **more: client.post("/api/farm/two", json={"first": farm, "second": {**farm, "crop": "soybean"}, "way": "rows", **more})
    assert ask().status_code == 200 and ask(way="parts", share=0.5).json()["crops"][0]["acres"] == 1.5
    assert ask(way="parts", share=0.95).status_code == 422
    assert ask(second={**farm, "crop": "rice"}).status_code == 404
    assert "icar_pairs" in client.get("/api/about").json()["farm_sources"]
