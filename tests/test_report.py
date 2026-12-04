"""My farm report: a whole PDF in both languages from the same figures. The weather is made up, so no network is used."""
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import advisor, land, report, roadmap, weather

fitz = pytest.importorskip("fitz")
client = TestClient(app)
TODAY = date.today()
TUR = {"district": "Latur", "crop": "tur", "season": "Kharif", "water": "limited", "acres": 5, "cost_per_acre": 20000, "target": 200000,
       "machine": {"price": 800000, "rent": 1200, "run": 500, "acres": 30}, "sheet": {"seed": 1050, "labour": 8750}}
WHEAT = {"district": "Nagpur", "crop": "wheat", "season": "Rabi", "water": "assured", "acres": 3, "price": 2700, "sowing": (TODAY - timedelta(24)).isoformat(), "fed": 1}
CANE = {"district": "Kolhapur", "crop": "sugarcane", "season": "Annual", "water": "assured", "acres": 2, "sowing": (TODAY - timedelta(45)).isoformat(), "method": "drip"}
MANGO = {"district": "Ratnagiri", "crop": "mango", "season": "Annual", "water": "rainfed", "acres": 3}
FARMS = [TUR, WHEAT, CANE, MANGO]


@pytest.fixture(autouse=True)
def made_up_sky(monkeypatch):
    days = [{"date": (TODAY + timedelta(i)).isoformat(), "rain": 0.0, "chance": 5, "max": 31.0, "min": 18.0, "wind": 9.0, "spray": True} for i in range(7)]
    sky = {"lat": 18.4, "lon": 76.6, "days": days, "alerts": [{"key": "dry", "date": days[-1]["date"], "value": 0}], "rain": None, "soil": None}
    monkeypatch.setattr(weather, "report", lambda *a: sky)
    rows = {(date(TODAY.year - 12, 1, 1) + timedelta(i)).isoformat(): (5.0, 0.0) for i in range(366 * 13)}
    cut, end = (TODAY - timedelta(3)).isoformat(), (TODAY + timedelta(8)).isoformat()
    monkeypatch.setattr(roadmap, "_sky", lambda *a: ({k: v for k, v in rows.items() if k <= cut}, {k: v for k, v in rows.items() if cut < k < end}))


def pdf(farm, lang="en", **more):
    r = client.post("/api/farm/report", json={**farm, "language": lang, **more})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf" and r.headers["cache-control"] == "no-store" and f"_{lang}.pdf" in r.headers["content-disposition"]
    return fitz.open("pdf", r.content)


def words(doc):
    return " ".join(" ".join(p.get_text() for p in doc).split())


@pytest.mark.parametrize("farm", FARMS, ids=lambda f: f["crop"])
def test_both_languages_show_the_same_money_and_water(farm):
    en, mr = words(pdf(farm)), words(pdf(farm, "mr"))
    big = lambda s: sorted(set(re.findall(r"−?₹?\d[\d,]*,\d{3}", s)))
    assert big(en) == big(mr)
    assert big(en) or farm is MANGO  # no official price and no roadmap for mango
    assert re.search("[\u0900-\u097f]", mr) and not re.search("[\u0900-\u097f]", en)


@pytest.mark.parametrize("farm", FARMS, ids=lambda f: f["crop"])
@pytest.mark.parametrize("lang", report.LANGS)
def test_every_text_is_filled_in(farm, lang):
    doc = pdf(farm, lang)
    s = words(doc)
    assert not re.search(r"\{\{|\}\}|\bNone\b|\bnan\b|\[image\]", s)
    assert not re.search(r"\b(?:farm|road|cash|land|report|step|part|kind)\.[a-zA-Z]+", s.replace("farm.gov", ""))
    assert 4 <= len(doc) <= 14 and all(len(p.get_text()) > 60 for p in doc)
    assert len(doc.get_toc()) >= 6


def test_the_figures_are_those_of_the_page():
    s = words(pdf(TUR))
    r = client.post("/api/farm", json=TUR).json()
    usual = client.post("/api/farm/money", json=TUR).json()["cases"][0]
    for v in (r["income"]["net"]["mid"], usual["net"], 200000):
        assert report.rupees(v) in s
    assert usual["net"] == pytest.approx(r["income"]["net"]["mid"], abs=100)


def test_always_five_steps_with_the_urgent_ones_first():
    for farm in FARMS:
        s = words(pdf(farm))
        body = s[s.rindex("In short"):]
        when = re.findall(r"(?:^| )([1-5]) (?=(Now|On|From|By|Before|Between|Every|At))", body)
        assert [n for n, _ in when][:5] == list("12345"), (farm["crop"], when)
        now = [w == "Now" for _, w in when[:5]]
        assert now == sorted(now, reverse=True)


def test_a_name_is_printed_as_typed_and_nothing_else():
    s = words(pdf(TUR, who={"name": "Asha <b>& Patil", "village": "{{crop}}", "taluka": " Latur \n x "}))
    assert "Asha <b>& Patil" in s and "{{crop}}" in s and "Latur x" in s


def test_services_that_do_not_answer_leave_a_note_and_not_a_hole(monkeypatch):
    away = lambda *a: (_ for _ in ()).throw(ConnectionError())
    for where, name in ((weather, "report"), (roadmap, "_sky"), (land, "kept")):
        monkeypatch.setattr(where, name, away)
    doc = pdf(TUR, corners=[{"lat": 18.35, "lon": 76.6}, {"lat": 18.35, "lon": 76.6016}, {"lat": 18.3512, "lon": 76.6}])
    assert len(doc) >= 4 and "did not answer" in words(doc)


def test_no_crop_breaks_the_report():
    for crop, v in advisor.product()["crops"].items():
        season = v["seasons"][0]
        place = next(d for d in advisor.product()["districts"] if advisor.crop_detail(d, crop, season))
        pdf({"district": place, "crop": crop, "season": season, "water": "limited", "acres": 2}, "mr")


def test_bad_input_is_refused():
    for wrong in ({"language": "hi"}, {"corners": [{"lat": 18, "lon": 76}]}, {"sheet": {"seed": -1}}, {"sheet": {"bribe": 5}}, {"who": {"name": "x" * 61}}, {"target": 0}):
        assert client.post("/api/farm/report", json={**TUR, **wrong}).status_code == 422, wrong
    assert client.post("/api/farm/report", json={**TUR, "district": "Atlantis"}).status_code in (404, 422)


def test_own_texts_have_the_same_blanks_in_both_languages():
    def pairs(x, at=""):
        if isinstance(x, dict):
            for k, v in x.items():
                yield from pairs(v, f"{at}.{k}")
        elif isinstance(x[0], list):
            for i, v in enumerate(x):
                yield from pairs(v, f"{at}.{i}")
        else:
            yield at, x
    blanks = lambda s: sorted(re.findall(r"\{\{(\w+)", s))
    for at, (en, mr) in pairs(report._own()):
        assert en and mr and blanks(en) == blanks(mr), at
