"""About this land: the rules, on made-up land. No internet is used."""
from datetime import date, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import land
from backend.services.field import FieldError

SQUARE = [(18.350, 76.600), (18.350, 76.601), (18.351, 76.601), (18.351, 76.600)]


def seasons(monsoon, winter, summer, years=range(2018, 2026)):
    return {(y, s): v for y in years for s, v in (("monsoon", monsoon), ("winter", winter), ("summer", summer))}


def test_season_of():
    assert land.season_of(date(2024, 10, 1)) == (2024, "monsoon")
    assert land.season_of(date(2024, 12, 20)) == (2024, "winter")
    assert land.season_of(date(2025, 1, 20)) == (2024, "winter")  # sown in 2024
    assert land.season_of(date(2025, 4, 20)) == (2025, "summer")
    assert land.season_of(date(2025, 7, 1)) is None


@pytest.mark.parametrize("values, finding", [
    ((0.6, 0.6, 0.6), "always"), ((0.6, 0.2, 0.6), "summer"), ((0.6, 0.6, 0.2), "winter"), ((0.6, 0.2, 0.2), "monsoon"), ((0.2, 0.2, 0.2), "never"),
])
def test_what_past_seasons_say(values, finding):
    r = land.history(seasons(*values))
    assert r["finding"] == finding
    assert r["count"]["monsoon"]["of"] == 8


def test_too_few_seasons_say_nothing():
    r = land.history(seasons(0.6, 0.6, 0.6, range(2023, 2026)))
    assert r["finding"] is None and r["latest"] is None


def test_newest_season_against_the_same_season_before():
    v = seasons(0.6, 0.5, 0.2)
    assert land.history({**v, (2026, "monsoon"): 0.4})["latest"] == {"year": 2026, "season": "monsoon", "green": 0.4, "usual": 0.6, "of": 8, "class": "weaker"}
    assert land.history({**v, (2026, "monsoon"): 0.75})["latest"]["class"] == "greener"
    assert land.history({**v, (2026, "monsoon"): 0.55})["latest"]["class"] == "similar"
    # Winter of 2025 runs into 2026, so it is newer than the monsoon of 2025 and older than the summer of 2026.
    assert land.history(v)["latest"]["season"] == "winter"
    assert land.history({**v, (2026, "summer"): 0.2})["latest"]["season"] == "summer"


def test_slope_and_the_way_it_falls():
    rows, cols = np.indices((5, 5))
    down_to_south_east = 500 - 0.9 * cols - 0.9 * rows
    r = land.plane(down_to_south_east, 30, 30)
    assert r["falls"] == "se" and r["pct"] == 4.2 and r["class"] == "sloping"
    nearly_flat = land.plane(500 - 0.2 * cols, 30, 30)
    assert nearly_flat["class"] == "flat" and nearly_flat["falls"] is None  # the maps disagree on flat land


def test_nearest_water():
    months = np.zeros((200, 200))
    months[0:2, 0:1] = 12  # two pixels are too few to trust
    assert land.nearest_water(months, 30, 30) == {"some": None, "all_year": None, "within_m": 3000}
    months[98:102, 130:134] = 5
    months[20:24, 98:102] = 12
    r = land.nearest_water(months, 30, 30)
    assert r["some"] == {"m": 900, "to": "e"}
    assert r["all_year"]["to"] == "n" and 2200 <= r["all_year"]["m"] <= 2400
    months[:] = 255  # no data
    assert land.nearest_water(months, 30, 30)["some"] is None


def days(first, last, rain):
    d, out = date(first, 1, 1), {}
    while d <= date(last, 12, 31):
        out[d.isoformat()] = (4.0, rain(d))
        d += timedelta(1)
    return out


def test_rain_and_dry_spells():
    def made(d):
        if not 6 <= d.month <= 9:
            return 0.0
        if d.year == 2023 and d.month == 8 and d.day <= 20:
            return 1.0  # drizzle is not a rainy day
        return 5.0 if d.year != 2026 else 2.5
    r = land.rain(days(2015, 2026, made), date(2026, 12, 4))
    assert r["years"] == 10 and r["usual"] == 610
    assert r["driest"]["year"] == 2023 and r["spells"] == 1
    assert r["longest"] == {"year": 2023, "mm": 530, "spell": 20, "spell_from": "2023-08-01"}
    assert r["this"]["pct"] == -50
    assert r["dry_half"]["rain"] == 0 and r["dry_half"]["takes"] in (848, 852)


def test_rain_needs_enough_years_and_skips_an_unfinished_monsoon():
    assert land.rain(days(2021, 2025, lambda d: 3.0), date(2026, 5, 1)) is None
    part = {k: v for k, v in days(2015, 2026, lambda d: 3.0).items() if k < "2026-08-10"}
    assert land.rain(part, date(2026, 8, 10))["this"] is None


def test_one_source_away_does_not_lose_the_rest(monkeypatch):
    monkeypatch.setattr(land, "terrain", lambda c: (None, {"some": None, "all_year": None, "within_m": 3000}))
    from backend.services import roadmap
    monkeypatch.setattr(roadmap, "_sky", lambda *a: (_ for _ in ()).throw(ConnectionError()))
    r = land.about(SQUARE, date(2026, 12, 4))
    assert r["rain"] is None and r["slope"] is None and r["water"]["within_m"] == 3000


def test_wrong_shapes_are_refused():
    api = TestClient(app)
    put = lambda c: api.post("/api/farm/land", json={"corners": [{"lat": a, "lon": b} for a, b in c]})
    r = put([SQUARE[0], SQUARE[2], SQUARE[1], SQUARE[3]])
    assert r.status_code == 422 and r.json()["detail"] == "field.crossed"
    with pytest.raises(FieldError, match="size"):
        land.years([(18.0, 76.0), (18.0, 76.1), (18.1, 76.1)])
