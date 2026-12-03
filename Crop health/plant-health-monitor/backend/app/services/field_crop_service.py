"""
backend/app/services/field_crop_service.py
------------------------------------------
Leaf check for crops the farmer names first (sugarcane and cotton).

A second, separate model. It is made by pipeline/leaf_train.py at the project root, and it only compares the
conditions of the crop that was picked. The older model keeps its own crops.
"""

import io
import json
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image, ImageOps

from ..utils.image_utils import validate_image_bytes
from .field_crop_advice import advice_for
from .recommendation_service import get_recommendations_for_prediction

FOLDER = Path(__file__).resolve().parents[3] / "artifacts" / "field_crops"
CROPS = ("Sugarcane", "Cotton")
SURE = 0.80        # chance needed before saying sick or healthy
RIGHT_CROP = 0.50  # below this the photo does not look like the picked crop
WORTH_NAMING = 0.10
FLAT = 10         # a picture with less contrast than this shows no leaf. Real leaf photos start at about 11


def square(im: Image.Image, size: int) -> np.ndarray:
    """The middle square of the photo, as in training."""
    s = min(im.size)
    x, y = (im.width - s) // 2, (im.height - s) // 2
    return np.asarray(im.crop((x, y, x + s, y + s)).resize((size, size), Image.Resampling.BILINEAR))


class FieldCropService:
    def __init__(self):
        self.session = None
        self.info: Dict[str, Any] = {}
        self.error: Optional[str] = None

    def is_ready(self) -> bool:
        """Loads the model on first use. False when the model file or onnxruntime is missing."""
        if self.session is None and self.error is None:
            try:
                import onnxruntime
                self.info = json.loads((FOLDER / "leaf_field_crops.json").read_text(encoding="utf-8"))
                self.session = onnxruntime.InferenceSession(str(FOLDER / "leaf_field_crops.onnx"), providers=["CPUExecutionProvider"])
            except Exception as exc:
                self.error = f"{type(exc).__name__}: {exc}"
                self.info = {}
        return self.session is not None

    def chances(self, image_bytes: bytes, crop: str):
        """(chance of each condition of this crop, chance that it is this crop at all)."""
        i = self.info
        with Image.open(io.BytesIO(image_bytes)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
        k = 384 / min(im.size)  # the training photos were stored at this size
        if k < 1:
            im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.LANCZOS)
        x = (square(im, i["size"]).astype("float32") / 255 - np.float32(i["mean"])) / np.float32(i["std"])
        z = self.session.run(None, {"photo": x.transpose(2, 0, 1)[None]})[0][0] / i["softening"]
        p = np.exp(z - z.max())
        p /= p.sum()
        if np.asarray(im.convert("L").resize((256, 256)), dtype="float32").std() < FLAT:
            p[[c["crop"] == crop.lower() for c in i["classes"]]] *= 1e-3
        mine = {c["label"]: float(v) for c, v in zip(i["classes"], p) if c["crop"] == crop.lower()}
        share = sum(mine.values())
        return {k: v / share for k, v in mine.items()}, share

    def predict(self, image_bytes: bytes, crop: str) -> Dict[str, Any]:
        """Same answer format as the older model."""
        validate_image_bytes(image_bytes)
        p, share = self.chances(image_bytes, crop)
        order = sorted(p, key=p.get, reverse=True)
        healthy = p["Healthy"]
        warning = None
        if share < RIGHT_CROP:
            status, sure = "Uncertain", share
            warning = f"The photo does not look like {crop}."
        elif healthy >= SURE:
            status, sure = "Healthy", healthy
        elif 1 - healthy >= SURE:
            status, sure = "Diseased", 1 - healthy
        else:
            status, sure = "Uncertain", max(healthy, 1 - healthy)
        sick = [k for k in order if k != "Healthy"]
        disease = {"Healthy": "Healthy", "Diseased": sick[0]}.get(status, "Uncertain Condition (Low Confidence Diagnosis)")
        shown = [k for k in sick if p[k] >= WORTH_NAMING][:3] or sick[:1] if status == "Diseased" else order[:3]
        advice = advice_for(crop, disease) if status == "Diseased" else get_recommendations_for_prediction(crop, disease, status)
        return {
            "success": True,
            "crop": crop,
            "disease": disease,
            "health_status": status,
            "confidence": round(sure * 100, 2),
            "severity": None,
            "confidence_threshold": SURE * 100,
            "explanation": f"Compared with the {len(p)} {crop.lower()} conditions this model knows.",
            "crop_match_warning": warning,
            "top_candidates": [{"crop": crop, "condition": k, "confidence": round(p[k] * 100, 2)} for k in shown],
            **{k: advice[k] for k in ("symptoms", "causes", "preventive_measures", "management_practices", "next_steps")},
            "source": advice.get("source"),
            "model_version": self.info["version"],
        }


field_crop_service = FieldCropService()
