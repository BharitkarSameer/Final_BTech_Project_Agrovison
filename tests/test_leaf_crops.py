"""Cotton and sugarcane leaf scan, and the older model keeping to the picked crop."""
import io
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from backend.services import plant_health_bridge as ph

ROOT = Path(__file__).resolve().parent.parent
OLD_TEST = ROOT / "Crop health/plant-health-monitor/data/processed/test"
assert ph.ensure_loaded(), ph.load_error
from app.services.field_crop_advice import ADVICE, advice_for  # noqa: E402
from app.services.field_crop_service import CROPS, field_crop_service as service  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def ready():
    if not service.is_ready():
        pytest.skip(service.error)


def jpg(pixels):
    out = io.BytesIO()
    Image.fromarray(pixels.astype("uint8")).save(out, "JPEG")
    return out.getvalue()


def old_photo(folder):
    return min((OLD_TEST / folder).glob("plantvillage_*"), key=lambda f: len(f.name)).read_bytes()


def test_every_condition_has_advice_in_three_languages():
    text = (ROOT / "frontend/src/fieldLeafText.ts").read_text(encoding="utf-8")
    for c in service.info["classes"]:
        if c["crop"] == "other" or c["label"] == "Healthy":
            continue
        assert (c["crop"].capitalize(), c["label"]) in ADVICE
        a = advice_for(c["crop"].capitalize(), c["label"])
        for line in (c["label"], a["causes"], *a["symptoms"], *a["preventive_measures"], *a["management_practices"]):
            assert f'"{line}": [' in text or f"\n  {line}: [" in text, line


@pytest.mark.parametrize("crop", CROPS)
def test_another_plant_and_a_blank_picture_are_refused(crop):
    for photo in (old_photo("Tomato___Late_blight"), jpg(np.full((400, 400, 3), (46, 125, 50)))):
        r = service.predict(photo, crop)
        assert r["health_status"] == "Uncertain" and r["crop_match_warning"]


def test_chances_add_up_and_ignore_the_other_crop():
    p, share = service.chances(old_photo("Tomato___healthy"), "Cotton")
    assert abs(sum(p.values()) - 1) < 1e-5 and 0 <= share <= 1
    assert "Red rot" not in p and "Other plant" not in p


def test_broken_file_is_an_input_error():
    with pytest.raises(ValueError):
        service.predict(b"not a photo", "Cotton")


def test_older_model_keeps_to_the_picked_crop():
    old = ph.inference_service
    old.initialize()
    if not old.is_ready():
        pytest.skip("older leaf model is not installed")
    photo = old_photo("Tomato___Late_blight")
    r = old.predict(photo, crop_hint="Potato")
    assert r["crop"] == "Potato" and {c["crop"] for c in r["top_candidates"]} == {"Potato"}
    assert old.predict(photo)["crop"] == old.predict(photo, crop_hint=None)["crop"]


def test_scores_on_the_site_match_the_test_file():
    made = json.loads((ROOT / "Crop health/plant-health-monitor/artifacts/field_crops/field_crops_test.json").read_text(encoding="utf-8"))
    assert made["version"] == service.info["version"]
    for lang in ("en", "hi", "mr"):
        said = json.loads((ROOT / f"frontend/src/locales/{lang}/translation.json").read_text(encoding="utf-8"))["health"]["tested"]
        for crop, r in made["crops"].items():
            assert str(r["photos"]) in said[crop] and str(r["right_condition"]) in said[crop]
