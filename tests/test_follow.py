"""Following the crop: the farmer's answers change the water balance, the jobs and the advice, and the page can say why."""
from datetime import date, timedelta

from backend.services import roadmap
from tests.test_roadmap import TODAY, client, jobs, road, sky, waterings

ONION = {"crop": "onion", "sowing": TODAY - timedelta(40)}
GRAM = {"crop": "gram", "sowing": TODAY - timedelta(60)}


def check(ago=0, **more):
    return {"date": TODAY - timedelta(ago), "watered": None, "rain": None, "look": "good", "pests": "none", "flowering": None, **more}


def keys(r):
    return [x["key"] for x in r["follow"]["findings"]]


def change(r, key):
    return next(c for c in r["follow"]["changes"] if c["key"] == key)


def test_same_field_with_other_answers_gets_other_advice():
    none = road(**ONION)
    dry = road(**ONION, checks=[check(watered=False)])
    wet = road(**ONION, waterings=[{"date": TODAY, "light": False}], checks=[check()])
    assert none["follow"]["changes"] == [] and none["water"]["now"]["basis"] == "assumed"
    assert dry["water"]["now"]["used"] > none["water"]["now"]["used"] > wet["water"]["now"]["used"] == 0
    assert dry["water"]["now"]["state"] == "dry" and wet["water"]["now"]["state"] == "fine"
    c = change(dry, "water")
    assert c["was"]["used"] == none["water"]["now"]["used"] and c["now"]["used"] == dry["water"]["now"]["used"]
    assert c["now"]["next"] == TODAY.isoformat()


def test_a_light_watering_fills_less_and_several_are_added_up():
    long_ago = [{"date": TODAY - timedelta(8), "light": False}]
    light = road(**ONION, waterings=long_ago + [{"date": TODAY - timedelta(2), "light": True}])["water"]["now"]["used"]
    full = road(**ONION, waterings=long_ago + [{"date": TODAY - timedelta(2), "light": False}])["water"]["now"]["used"]
    assert full < light < road(**ONION, waterings=long_ago)["water"]["now"]["used"]


def test_an_advised_watering_is_put_off_by_wet_soil_and_not_dropped():
    wheat = {"crop": "wheat", "sowing": TODAY - timedelta(29)}  # advised on days 30-35, then 65-70
    r = road(sky(et0=3.0), **wheat, waterings=[{"date": TODAY, "light": True}])
    assert 35 < waterings(r)[0]["day"] < 60
    missed = road(**{**wheat, "sowing": TODAY - timedelta(45)}, waterings=[{"date": TODAY - timedelta(26), "light": False}])
    assert missed["water"]["now"]["state"] == "dry" and waterings(missed)[0]["date"] == TODAY.isoformat()


def test_the_farmers_own_rain_replaces_the_weather_service():
    showers = sky(lambda d: 2.0)
    told = [{"date": TODAY - timedelta(9), "light": False}]
    base = road(showers, **ONION, waterings=told)
    none, much = (road(showers, **ONION, waterings=told, checks=[check(rain=mm)]) for mm in (0, 60))
    assert much["water"]["now"]["used"] < base["water"]["now"]["used"] < none["water"]["now"]["used"]
    assert change(none, "rain")["was"] != change(none, "rain")["now"]
    dry_service = road(**ONION, waterings=told, checks=[check(rain=30)])  # rain the service missed
    assert dry_service["water"]["now"]["used"] < road(**ONION, waterings=told)["water"]["now"]["used"]


def test_answers_from_another_season_are_left_out():
    old = road(**ONION, waterings=[{"date": date(2025, 12, 1), "light": False}], checks=[check(400, look="wilted")], flowered=date(2025, 12, 1), done={"weed1": date(2025, 1, 1)})
    assert old["weeks"] == road(**ONION)["weeks"] and old["follow"]["last_check"] is None


def test_wilting_brings_the_watering_forward_only_when_the_soil_is_dry():
    gram = {**GRAM, "sowing": TODAY - timedelta(31)}
    calm, wilted = road(**gram), road(**gram, checks=[check(look="wilted")])
    assert calm["water"]["now"]["state"] == "wait" and wilted["water"]["now"]["state"] == "dry"
    assert waterings(wilted)[0]["date"] == TODAY.isoformat() and keys(wilted) == ["wiltDry"]
    assert change(wilted, "wilted")["was"]["next"] > change(wilted, "wilted")["now"]["next"] == TODAY.isoformat()
    soaked = road(**gram, waterings=[{"date": TODAY - timedelta(1), "light": False}], checks=[check(look="wilted")])
    assert keys(soaked) == ["wiltWet"] and soaked["water"]["now"]["state"] == "fine"
    after = road(**gram, waterings=[{"date": TODAY, "light": False}], checks=[check(look="wilted")])
    assert keys(after) == ["wiltWatered"]


def test_flowering_moves_the_stage_and_its_jobs_but_not_the_harvest():
    plan = road(**GRAM)
    early = road(**GRAM, flowered=GRAM["sowing"] + timedelta(42))
    wait = road(**GRAM, checks=[check(flowering=False)])
    peak = lambda r: next(s["from"] for s in r["stages"] if s["key"] == "peak")
    assert peak(early) < peak(plan) < peak(wait)
    assert early["harvest"] == plan["harvest"] == wait["harvest"]
    assert jobs(early, "water")[0]["day"] == 42 and jobs(wait, "water")[0]["day"] == 61
    assert [c["key"] for c in early["follow"]["changes"]] == ["flowerEarly"] and wait["follow"]["changes"][0]["key"] == "flowerWait"
    odd = road(**GRAM, flowered=GRAM["sowing"] + timedelta(5))
    assert peak(odd) == peak(plan) and odd["follow"]["changes"][-1]["key"] == "flowerOdd"
    assert not road(**ONION)["follow"]["asks_flowering"] and plan["follow"]["asks_flowering"]


def test_late_jobs_come_to_this_week_and_ticks_stay():
    r = road(sowing=TODAY - timedelta(30), crop="wheat")
    late = [j for j in jobs(r, "feed") if j["state"] == "late"]
    now = next(w for w in r["weeks"] if w["state"] == "now")
    assert late and late[0] in now["jobs"] and sum(j["id"] == late[0]["id"] for w in r["weeks"] for j in w["jobs"]) == 1
    ticked = road(sowing=TODAY - timedelta(30), crop="wheat", done={late[0]["id"]: TODAY})
    job = next(j for j in jobs(ticked, "feed") if j["id"] == late[0]["id"])
    assert job["state"] == "done" and job["done"] == TODAY.isoformat()
    assert ticked["follow"]["done"] == r["follow"]["done"] + 1 and ticked["follow"]["due"] == r["follow"]["due"]
    gone = jobs(road(sowing=TODAY - timedelta(60), crop="wheat", fed=0), "feed")
    assert gone[-1]["state"] == "missed"


def test_every_job_has_its_own_name():
    for crop, season in (("wheat", "Rabi"), ("sugarcane", "Annual"), ("rice", "Kharif")):
        r = road(crop=crop, season=season, district="Kolhapur", sowing=TODAY)
        names = [j["id"] for j in r["before"] + [j for w in r["weeks"] for j in w["jobs"]]]
        assert len(names) == len(set(names))


def test_the_satellite_is_set_beside_the_answer():
    seen = {"date": TODAY - timedelta(4), "kind": "weaker", "bare": False, "weak_pct": 20}
    assert "satDiffers" in keys(road(**ONION, checks=[check()], seen=seen))
    assert "patchMap" in keys(road(**ONION, checks=[check(look="patchy")], seen=seen))
    assert "satEarly" in keys(road(**ONION, checks=[check(look="yellow")], seen={**seen, "kind": "similar"}))
    assert keys(road(**ONION, checks=[check()], seen={**seen, "date": TODAY - timedelta(30)})) == ["good"]
    assert "satBare" in keys(road(**ONION, seen={**seen, "bare": True}))


def test_yellow_leaves_look_at_the_records_first():
    wheat = {"crop": "wheat", "sowing": TODAY - timedelta(30)}
    assert keys(road(**wheat, checks=[check(look="yellow")])) == ["yellowFeed", "yellowAsk"]
    assert keys(road(**wheat, checks=[check(look="yellow", rain=80)]))[0] == "yellowWet"
    assert "pestsMany" in keys(road(**wheat, checks=[check(pests="many")]))
    assert keys(road(**wheat, checks=[check(10, look="yellow")])) == []  # too old to describe the field now


def test_the_address_takes_the_answers(monkeypatch):
    monkeypatch.setattr(roadmap, "_sky", lambda *a: sky())
    today = date.today()
    body = {
        "district": "Latur", "crop": "onion", "season": "Rabi", "water": "assured", "acres": 1, "sowing": (today - timedelta(40)).isoformat(),
        "waterings": [{"date": today.isoformat()}], "checks": [{"date": today.isoformat(), "look": "good"}], "done": {"stand1": today.isoformat()},
        "seen": {"date": today.isoformat(), "class": "weaker", "bare": False, "weak_pct": 10},
    }
    r = client.post("/api/farm/roadmap", json=body)
    assert r.status_code == 200 and r.json()["follow"]["findings"][0]["key"] == "satDiffers"
    assert client.post("/api/farm/roadmap", json={**body, "checks": [{"date": today.isoformat(), "look": "odd"}]}).status_code == 422
