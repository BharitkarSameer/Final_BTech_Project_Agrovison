"""The season roadmap: sourced crop data, the water balance and the jobs. The weather is made up, so no network is used."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import advisor, farm, roadmap

client = TestClient(app)
TODAY = date(2026, 12, 4)
FARM = {
    "district": "Latur", "crop": "wheat", "season": "Rabi", "water": "assured", "acres": 2, "sowing": date(2026, 11, 10), "price": None,
    "cost_per_acre": None, "soil": {}, "harvests": [], "place": None, "soil_type": "medium", "method": "flood", "season_days": None, "last_water": None, "fed": None,
}


def sky(rain=lambda d: 0.0, et0=5.0):
    days = [date(2014, 1, 1) + timedelta(i) for i in range((TODAY + timedelta(8) - date(2014, 1, 1)).days)]
    rows = {d.isoformat(): (et0, rain(d)) for d in days}
    cut = (TODAY - timedelta(3)).isoformat()
    return {k: v for k, v in rows.items() if k <= cut}, {k: v for k, v in rows.items() if k > cut}


def road(weather=None, **more):
    return roadmap.roadmap({**FARM, **more}, 18.4, 76.6, TODAY, weather or sky())


def waterings(r):
    return [w for x in r["weeks"] for w in x["waterings"]]


def jobs(r, kind):
    return [j for j in r["before"] + [j for w in r["weeks"] for j in w["jobs"]] if j["kind"] == kind]


def test_guide_is_sourced_and_consistent():
    g, crops = roadmap.guide(), advisor.product()["crops"]
    for name, c in g["crops"].items():
        assert name in crops and len(c["stages"]) == 4 and len(c["kc"]) == 3, name
        assert 0 < c["root"][0] <= c["root"][1] and 0 < c["p"] < 1
        assert roadmap.source(c["days_src"])["url"].startswith("http")
    for s in g["seed"]:
        assert s["season"] in crops[s["crop"]]["seasons"] and roadmap.source(s["src"])
    for key in g["follow_published"]:
        crop, season = key.split("|")
        assert any(s[0] == "water" if isinstance(s, list) else True for s in farm._pick(farm.guide()["calendar"], crop, season, "limited")["steps"])


def test_every_crop_with_stages_gets_whole_weeks_in_every_season():
    crops, tried = advisor.product()["crops"], 0
    for crop in roadmap.guide()["crops"]:
        for season in crops[crop]["seasons"]:
            place = next((d for d in advisor.product()["districts"] if advisor.crop_detail(d, crop, season)), None)
            if place is None:
                continue
            r = road(district=place, crop=crop, season=season, sowing=None)
            assert r and r["assumed_sowing"] and date.fromisoformat(r["sowing"]) >= TODAY, (crop, season)
            assert sum(s["days"] for s in r["stages"]) == r["days"] and all(s["days"] > 0 for s in r["stages"])
            assert len(r["weeks"]) == -(-r["days"] // 7)
            assert [w["to"] for w in r["weeks"]][-1] == (date.fromisoformat(r["harvest"]) - timedelta(1)).isoformat()
            assert jobs(r, "harvest") and (r["ponded"] or r["water"]), (crop, season)
            tried += 1
    assert tried >= 24


def test_fruit_trees_are_refused_politely():
    body = {"district": "Nagpur", "crop": "orange", "season": "Annual", "water": "assured", "acres": 1}
    assert client.post("/api/farm/roadmap", json=body).json() == {"available": False}


def test_the_balance_by_hand():
    crop = roadmap.Crop("wheat", 110)
    taw, raw = crop.store(0, "medium")
    assert taw == pytest.approx(1000 * 0.155 * 0.3) and raw == pytest.approx(taw * crop.c["p"])
    used, given, stress = roadmap.run(crop, "medium", 0, 0.0, [(5.0, 0.0), (5.0, 2.0)], False)
    k0, k1 = crop.kc(0), crop.kc(1)
    assert used == pytest.approx(max(5 * k0 - 2, 0) + 5 * k1) and not given and stress == [1.0, 1.0]
    dry, _, stress = roadmap.run(crop, "medium", 0, 0.0, [(8.0, 0.0)] * 60, False)
    assert stress[-1] < 0.5 and dry <= crop.store(59, "medium")[0]  # a dry crop slows down and cannot use more than the soil holds


def test_litres_follow_depth_area_and_method():
    flood, drip, small = road(), road(method="drip"), road(acres=1)
    w = waterings(flood)[0]
    assert w["litres"] == pytest.approx(w["mm"] / 0.6 * 4046.86 * 2, rel=0.02)
    assert waterings(drip)[0]["litres"] == pytest.approx(w["litres"] * 0.6 / 0.9, rel=0.01)
    assert waterings(small)[0]["litres"] == pytest.approx(w["litres"] / 2, rel=0.01)
    assert flood["water"]["left"]["mm"] == pytest.approx(sum(x["mm"] for x in waterings(flood)), abs=len(waterings(flood)))


def test_rain_saves_water_and_the_range_is_in_order():
    wet = road(sky(lambda d: 12.0 if d.day % 3 == 0 else 0.0))
    assert wet["water"]["left"]["litres"] < road()["water"]["left"]["litres"]
    mixed = road(sky(lambda d: (d.year % 5) if d.day % 4 == 0 else 0.0))["water"]["left"]
    assert mixed["wet_litres"] <= mixed["litres"] <= mixed["dry_litres"]


def test_gram_and_wheat_are_watered_at_the_published_stages():
    for crop in ("gram", "wheat"):
        r = road(crop=crop, sowing=TODAY, water="limited")
        windows = [(j["day"], j["to"]) for j in jobs(r, "water")]
        assert r["published"] and waterings(r)
        spans = [(a, next((x for x, _ in windows if x > b), b + 1)) for a, b in windows]
        assert all(sum(a <= w["day"] < end for w in waterings(r)) <= 1 for a, end in spans)
        assert all(any(a <= w["day"] < end for a, end in spans) for w in waterings(r))
    assert road(water="limited")["few"] and not road()["few"]
    assert len(waterings(road(crop="gram", sowing=TODAY))) == 2  # one in each period, however dry the year
    gram = road(crop="gram", sowing=TODAY - timedelta(52), last_water=TODAY - timedelta(1))
    assert len(waterings(gram)) == 1  # the first one is already given
    early = road(crop="gram", sowing=TODAY - timedelta(31))["water"]["now"]
    assert early["used"] >= early["easy"] and early["state"] == "wait"  # dry, but the guide says flowering


def test_one_watering_stays_practical():
    for crop, season in (("wheat", "Rabi"), ("sugarcane", "Annual"), ("gram", "Rabi")):
        for soil in ("light", "medium", "heavy"):
            r = road(crop=crop, season=season, sowing=TODAY, soil_type=soil, district="Latur")
            once = r["water"]["once"]
            assert once <= 70 and waterings(r) and all(w["mm"] <= once + 10 for w in waterings(r)), (crop, soil)


def test_a_ripening_crop_is_not_told_to_water():
    r = road(crop="onion", sowing=TODAY - timedelta(145))
    assert r["water"]["now"]["state"] == "late" and not waterings(r)
    assert jobs(r, "harvest") == r["weeks"][-1]["jobs"]


def test_the_last_watering_decides_what_is_missing():
    today, old = road(crop="onion", last_water=TODAY), road(crop="onion", last_water=FARM["sowing"])
    assert today["water"]["now"]["used"] == 0 and today["water"]["now"]["state"] == "fine"
    assert old["water"]["now"]["state"] == "dry" and old["water"]["now"]["basis"] == "told"
    assert old["water"]["now"]["next"]["date"] == TODAY.isoformat()
    n = old["water"]["now"]
    assert n["litres"] == pytest.approx(n["used"] / 0.6 * 4046.86 * 2, rel=0.02)
    assert road(crop="onion")["water"]["now"]["basis"] == "assumed"


def test_a_crop_on_rain_gets_no_waterings_but_shows_the_dry_weeks():
    r = road(crop="gram", water="rainfed")
    assert not waterings(r) and r["water"]["left"] is None and r["water"]["now"]["litres"] is None
    assert max(w["dry_years"] or 0 for w in r["weeks"]) == r["water"]["years"]


def test_rice_has_jobs_but_no_amounts():
    r = road(crop="rice", season="Kharif", district="Raigad", sowing=date(2026, 7, 1))
    assert r["ponded"] and r["water"] is None and not r["weather_failed"] and r["state"] == "growing" or r["state"] == "over"


def test_fertiliser_rounds_given_and_missed():
    r = road(sowing=TODAY - timedelta(60), fed=1)
    feeds = jobs(r, "feed")
    assert len(feeds) >= 2 and feeds[0]["state"] == "done" and feeds[1]["state"] == "missed"
    assert all(j["state"] != "done" for j in jobs(road(sowing=TODAY - timedelta(60)), "feed"))
    whole = farm.my_farm({**FARM}, TODAY)["fertiliser"]["plain"]["urea"]["kg"]
    assert sum(j["plain"].get("urea", {"kg": 0})["kg"] for j in feeds) == pytest.approx(whole, abs=2)


def test_the_farmers_variety_stretches_the_season():
    r = road(season_days=130)
    assert r["days"] == 130 and r["usual_days"] == 110 and r["harvest"] == (FARM["sowing"] + timedelta(130)).isoformat()


def test_without_weather_the_jobs_still_come(monkeypatch):
    def fail(*a, **k):
        raise roadmap.weather.requests.ConnectionError

    monkeypatch.setattr(roadmap, "_sky", fail)
    r = roadmap.roadmap(FARM, 18.4, 76.6, TODAY)
    assert r["weather_failed"] and r["water"] is None and jobs(r, "feed") and r["weeks"]


def test_past_years_are_fetched_once(monkeypatch, tmp_path):
    calls = []

    def get(url, params, ttl):
        calls.append(params["start_date"])
        return {"daily": {"time": ["2020-01-01", "2020-01-02"], "et0_fao_evapotranspiration": [4.0, None], "precipitation_sum": [1.0, 2.0]}}

    monkeypatch.setattr(roadmap, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(roadmap.weather, "_get", get)
    at = {"latitude": 18.4, "longitude": 76.6}
    assert roadmap._finished_years(at, 2025) == roadmap._finished_years(at, 2025) == {"2020-01-01": (4.0, 1.0)}
    assert calls == ["2014-01-01"]
