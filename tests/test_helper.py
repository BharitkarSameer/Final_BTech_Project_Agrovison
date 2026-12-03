"""Field history, soil moisture, government news and the farm helper. Nothing here uses the network."""
import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import requests
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import assistant, field, field_deep, news, weather
from backend.services.llm import _WRONG_SCRIPT

client = TestClient(app)
ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "hi", "mr")


# Satellite

def test_a_winter_season_keeps_its_starting_year():
    assert field_deep.season_of(date(2025, 12, 20)) == (2025, "winter")
    assert field_deep.season_of(date(2026, 1, 20)) == (2025, "winter")
    assert field_deep.season_of(date(2026, 5, 15)) is None


def _pictures(seasons: int, weak_in: int):
    """A 10 by 10 field whose top corner is weak in some of its seasons."""
    out = {}
    for i in range(seasons):
        v = np.full((10, 10), 0.6)
        if i < weak_in:
            v[:3, :3] = 0.4
        out[(2018 + i, "winter")] = v
    return out


def test_a_patch_weak_in_most_seasons_is_found():
    share, used = field_deep.every_year(_pictures(8, 7), np.ones((10, 10), bool))
    assert used == 8 and share[0, 0] == pytest.approx(7 / 8) and share[9, 9] == 0


def test_too_few_bare_or_cloudy_seasons_give_no_answer():
    inside = np.ones((10, 10), bool)
    assert field_deep.every_year(_pictures(field_deep.SEASONS_NEEDED - 1, 5), inside)[0] is None
    bare = {k: v - 0.4 for k, v in _pictures(8, 7).items()}
    assert field_deep.every_year(bare, inside) == (None, 0)
    cloudy = _pictures(8, 7)
    for v in cloudy.values():
        v[:5] = np.nan
    assert field_deep.every_year(cloudy, inside) == (None, 0)


def test_pale_is_judged_against_equally_green_farmland():
    ndvi = np.linspace(0.2, 0.8, 400).reshape(20, 20)
    edge = ndvi * 0.5
    edge[10, 10] -= 0.1
    left = field_deep.paleness(ndvi, edge, np.ones((20, 20), bool))
    assert left[10, 10] < -0.08 and abs(np.median(left)) < 0.01


def test_land_warning_only_when_clearly_not_farmland():
    assert field.land_class(np.array([50] * 4 + [40] * 6)) == "built"
    assert field.land_class(np.array([80] * 4 + [40] * 6)) == "water"
    assert field.land_class(np.array([10] * 5 + [40] * 5)) is None  # a half-shaded field is still a field
    assert field.land_class(np.array([40] * 10)) is None


def test_field_check_scores_are_kept_with_the_data():
    assert json.loads((ROOT / "data/product/field_check.json").read_text(encoding="utf-8"))


# Soil moisture

def _soil(now: float, years: int = 10):
    return {**{f"{2026 - b}-12-01": 0.2 + b / 100 for b in range(1, years + 1)}, "2026-12-01": now}


def test_soil_is_compared_with_the_same_day_in_past_years():
    r = weather.wetness(_soil(0.1), _soil(0.5))
    assert r["date"] == "2026-12-01"
    assert (r["top"]["class"], r["top"]["wetter_years"]) == ("drier", 10)
    assert (r["root"]["class"], r["root"]["wetter_years"]) == ("wetter", 0)
    assert weather.wetness(_soil(0.255), _soil(0.255))["top"]["class"] == "usual"


def test_soil_needs_enough_years():
    assert weather.wetness(_soil(0.1, 5), _soil(0.1, 5)) is None
    assert weather.wetness({}, {}) is None


# News

def test_amounts_read_the_unit_in_three_languages():
    assert news.amounts("४ हजार ७६४ कोटी") == news.amounts("4,764 crore") == {4764e7}
    assert news.amounts("1.44 lakh") != news.amounts("1.44 crore")


def test_a_wrong_unit_or_invented_figure_is_dropped():
    item = {"useful": True, "topic": "loan", "title": {"en": "1.44 lakh farmers get relief"}, "text": {"en": "1.44 crore rupees released", "hi": "99 करोड़ रुपये", "mr": "परिस्थित S" + chr(0x902) + "नुसार"}}
    got = news.clean(item, "१.४४ कोटी रुपये")
    assert got["title"] == {} and got["text"] == {"en": "1.44 crore rupees released"}
    assert news.clean({"useful": "yes"}, "") is None


def test_garbled_words_are_caught_and_normal_ones_are_not():
    assert _WRONG_SCRIPT.search("परिस्थित S" + chr(0x902) + "नुसार")
    for fine in ("DBT द्वारे मिळते", "DBTद्वारे", "शेतकऱ्यांना १.५ लाख", "ज़मीन, हूँ, कर्ज़", "Ask the KVK."):
        assert not _WRONG_SCRIPT.search(fine)


def test_every_scheme_is_complete_in_three_languages_with_a_source():
    got = news.schemes()
    assert date.fromisoformat(got["checked"]) and len(got["schemes"]) >= 9
    for s in got["schemes"]:
        assert all(v for lang in LANGS for v in s[lang].values()), s["id"]
        assert s["en"].keys() == s["hi"].keys() == s["mr"].keys()
        assert any(str(v).startswith("https://") for v in s.values() if isinstance(v, str)) or "https://" in json.dumps(s)


# Helper

def test_helper_answers_need_a_source_for_every_figure():
    known = news.amounts("Urea 110 kg", every_part=True) | assistant.ALWAYS
    assert assistant.trusted("Give 110 kg of urea.", known)
    assert not assistant.trusted("Give 140 kg of urea.", known)
    assert not assistant.trusted("", known)


def test_one_visitor_cannot_use_up_the_daily_limit():
    assert all(assistant.allowed("test-visitor", limit=3) for _ in range(3))
    assert not assistant.allowed("test-visitor", limit=3)
    assert assistant.allowed("another-visitor", limit=3)


def test_helper_tools_use_the_site_records():
    crops = assistant.run_tool("crops_for_district", {"district": "Latur", "season": "Rabi"}, "en")["crops"]
    assert crops and {"crop", "usual_yield_quintals_per_acre"} <= crops[0].keys()
    feed = assistant.run_tool("fertiliser_and_steps", {"district": "Latur", "season": "Rabi", "crop": "gram", "acres": 5}, "en")
    assert feed["acres"] == 5 and feed["fertiliser"]["option_with_DAP"]
    assert "result" in assistant.safe_tool("crop_record", {"district": "Nowhere", "season": "Rabi", "crop": "gram"}, "en")


def _asked(monkeypatch, facts):
    sent = {}
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setattr(assistant, "_post", lambda model, key, body, timeout: sent.update(body) or {"candidates": [{"content": {"parts": [{"text": "Check the soil by hand."}]}}]})
    assert assistant.ask([{"who": "farmer", "text": "What now?"}], "en", facts) == "Check the soil by hand."
    return sent["systemInstruction"]["parts"][0]["text"]


def test_helper_is_told_when_the_crop_stage_is_unknown(monkeypatch):
    assert "do not know what stage" in _asked(monkeypatch, {"sowing_date": "not decided", "days_since_sowing": None})
    assert "do not know what stage" not in _asked(monkeypatch, {"sowing_date": "1 November 2026", "days_since_sowing": 33})


def test_a_slow_service_ends_in_a_clear_answer(monkeypatch):
    tried = []

    def slow(model, key, body, timeout):
        tried.append(model)
        raise requests.Timeout

    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setattr(assistant, "_post", slow)
    monkeypatch.setattr(assistant, "rest", lambda model: None)
    with pytest.raises(RuntimeError, match="busy"):
        assistant.ask([{"who": "farmer", "text": "Hello"}], "en", None)
    assert len(tried) == len(set(tried)) >= 3
    tried.clear()
    monkeypatch.setattr(assistant, "PATIENCE", 0)
    with pytest.raises(RuntimeError, match="busy"):
        assistant.ask([{"who": "farmer", "text": "Hello"}], "en", None)
    assert not tried


def test_bad_requests_are_refused():
    assert client.post("/api/assistant/ask", json={"turns": [], "language": "en"}).status_code == 422
    assert client.post("/api/assistant/hear?language=mr", content=b"not sound").status_code == 415
    assert client.post("/api/assistant/hear?language=mr", content=b"RIFF" + b"0" * 5_000_000).status_code == 413
    assert client.post("/api/farm/field/deep", json={"corners": [[18, 76]]}).status_code == 422
    assert client.get("/api/news?district=Nowhere").status_code in (400, 404, 422)


# Texts

def _flat(d, at=""):
    return {k2: v2 for k, v in d.items() for k2, v2 in (_flat(v, f"{at}{k}.").items() if isinstance(v, dict) else {f"{at}{k}": v}.items())}


def test_the_site_says_the_same_things_in_three_languages():
    texts = {lang: _flat(json.loads((ROOT / f"frontend/src/locales/{lang}/translation.json").read_text(encoding="utf-8"))) for lang in LANGS}
    holes = lambda s: sorted(re.findall(r"{{\s*(\w+)", str(s)))
    for lang in ("hi", "mr"):
        assert texts[lang].keys() == texts["en"].keys()
        assert not [k for k, v in texts[lang].items() if not v or holes(v) != holes(texts["en"][k])]
