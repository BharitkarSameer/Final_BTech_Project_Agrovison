"""Checks on the published data file and the API. Run: python -m pytest tests -q"""
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.config import ROOT
from backend.services import advisor

P = advisor.product()
client = TestClient(app)
SEASONS = ["Kharif", "Rabi", "Summer", "Annual"]


def test_scope():
    assert len(P["districts"]) >= 20
    assert len({r["crop"] for r in P["records"]}) == 30
    assert {r["district"] for r in P["records"]} == set(P["districts"])


def test_every_source_file_matches_its_checksum():
    for name, m in advisor.manifest().items():
        # Compare with LF endings: Git may check text out as CRLF on Windows.
        raw = (ROOT / m["file"]).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(raw).hexdigest() == m["sha256"], name
        assert m["page"].startswith("https://") and m["publisher"], name


def test_no_kaggle_or_synthetic_data_in_the_product():
    assert "kaggle" not in json.dumps([P, advisor.manifest()]).lower()
    used = {m["file"] for m in advisor.manifest().values()}
    assert {f.relative_to(ROOT).as_posix() for f in (ROOT / "data/official/raw").iterdir()} <= used


def test_yields_are_possible():
    top = {"sugarcane": 130000, "banana": 90000, "tomato": 40000, "potato": 40000, "grapes": 35000, "onion": 25000}
    for r in P["records"]:
        assert 0 < r["low"] < r["yield"] < r["high"], r["crop"]
        assert r["yield"] < top.get(r["crop"], 20000), (r["district"], r["crop"])


def test_estimate_equals_the_official_average():
    """Recompute one published figure directly from the raw government table."""
    import csv

    rows = csv.DictReader(open(ROOT / "data/official/raw/apy_upag_maharashtra.csv", encoding="utf-8"))
    v = [float(r["yield"]) for r in rows if (r["district_name"], r["crop_name"], r["season"]) == ("Latur", "Soybean", "Kharif") and r["year"] >= "2018"]
    got = advisor.crop_detail("Latur", "soybean", "Kharif")["yield"]
    assert len(v) == 7 and got == pytest.approx(sum(v) / 7, abs=1)


@pytest.mark.parametrize("season", SEASONS)
@pytest.mark.parametrize("water", ["rainfed", "limited", "assured"])
def test_recommend_everywhere(season, water):
    for d in P["districts"]:
        r = client.get("/api/recommend", params={"district": d, "season": season, "water": water})
        assert r.status_code == 200
        scores = [c["score"] for c in r.json()["crops"]]
        assert scores == sorted(scores, reverse=True) and all(0 <= s <= 100 for s in scores)
        if water == "rainfed":
            assert all(c["water_need"] != "high" for c in r.json()["crops"])


def test_known_cropping_patterns():
    top = lambda d, s, w: [c["crop"] for c in advisor.recommend(d, s, w)["crops"][:3]]
    assert "jowar" in top("Solapur", "Rabi", "rainfed")
    assert "soybean" in top("Latur", "Kharif", "rainfed")
    assert "sugarcane" in top("Kolhapur", "Annual", "assured")
    assert "rice" in top("Ratnagiri", "Kharif", "rainfed")
    assert "orange" in top("Nagpur", "Annual", "assured")


def test_soil_ph_outside_limits_lowers_the_score():
    base = {c["crop"]: c for c in advisor.recommend("Latur", "Kharif", "limited")["crops"]}
    acid = {c["crop"]: c for c in advisor.recommend("Latur", "Kharif", "limited", ph=4.0)["crops"]}
    assert acid["soybean"]["ph_check"] == "outside" and acid["soybean"]["score"] < base["soybean"]["score"]


def test_bad_input_is_refused():
    assert client.get("/api/recommend", params={"district": "Delhi", "season": "Kharif"}).status_code == 404
    assert client.get("/api/recommend", params={"district": "Pune", "season": "Winter"}).status_code == 422
    assert client.get("/api/recommend", params={"district": "Pune", "season": "Kharif", "ph": 20}).status_code == 422
    assert client.get("/api/crop", params={"district": "Ratnagiri", "crop": "wheat", "season": "Rabi"}).status_code == 404


def test_crop_detail_and_about():
    r = client.get("/api/crop", params={"district": "Nashik", "crop": "onion", "season": "Rabi"}).json()
    assert r["evidence"] == "limited" and r["typical_error_pct"] is None
    a = client.get("/api/about").json()
    assert a["evaluation"]["range"]["measured_pct"] > 50 and len(a["coverage"]) == len(P["districts"])


def test_horticulture_is_compared_with_the_same_season():
    """Nashik grows far more onion than maize in rabi, so onion must score at least as high on local area."""
    items = client.get("/api/recommend", params={"district": "Nashik", "season": "Rabi", "water": "assured"}).json()["crops"]
    local = {c["crop"]: c["parts"]["local"] for c in items}
    assert local["onion"] >= local["maize"]


def test_only_impossibly_high_yields_are_left_out():
    """Crop failures must stay in the averages."""
    for r in advisor.product()["records"]:
        kept = [kg for _, kg, _, out in r["history"] if not out]
        assert all(kg > max(kept) * 0.5 for _, kg, _, out in r["history"] if out), (r["district"], r["crop"])


def test_garbled_ai_text_is_rejected():
    from backend.services.llm import _WRONG_SCRIPT
    assert _WRONG_SCRIPT.search("क्षेत्र ओвяखाली आहे") and _WRONG_SCRIPT.search("१२६۰ किलो")
    assert not _WRONG_SCRIPT.search("लातूर: 1,329 kg/ha – “सरासरी” १३२९ ✓")


def test_repeated_official_figures_are_not_shown_as_precise():
    """Summer bajra is listed at the same yield year after year; it must carry no error figure and limited evidence."""
    rows = [r for r in advisor.product()["records"] if r["standing"]]
    assert rows and all(r["typical_error_pct"] is None and r["good_years"] is None and advisor.evidence(r) == "limited" for r in rows)
    assert any(r["crop"] == "bajra" and r["season"] == "Summer" for r in rows)
    assert all(r["typical_error_pct"] is None or r["typical_error_pct"] > 5 for r in advisor.product()["records"])
