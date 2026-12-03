"""
backend/app/services/inference_service.py
-----------------------------------------
Singleton AI inference engine for Plant Health Monitoring and Disease Detection.
Requirements:
1. Loads MobileNetV2 CNN model (.keras) and class labels ONCE at startup.
2. Does NOT reload the model for every request.
3. Operates entirely without raw or processed datasets (pure inference mode).
4. Applies confidence thresholds to catch uncertain or unsupported samples.
5. Employs verified agricultural recommendation knowledge base.
"""

import os
import json
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional

# Workspace cache configuration
BASE_DIR = Path(__file__).resolve().parent.parent.parent
keras_cache_dir = BASE_DIR / ".keras"
keras_cache_dir.mkdir(parents=True, exist_ok=True)
os.environ["KERAS_HOME"] = str(keras_cache_dir)
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

tf = None
keras = None

def _import_tensorflow():
    """Import TensorFlow on first model load so the host API can start without it."""
    global tf, keras
    if keras is not None:
        return
    import tensorflow as _tf
    from tensorflow import keras as _keras
    tf = _tf
    keras = _keras

from ..config import settings
from ..utils.image_utils import validate_image_bytes, preprocess_image_for_inference
from .recommendation_service import get_recommendations_for_prediction


def parse_class_string(raw_class_name: str) -> dict:
    """Parses raw class name like 'Tomato___Early_blight' into human-readable components."""
    if "___" in raw_class_name:
        crop_part, disease_part = raw_class_name.split("___", 1)
    else:
        parts = raw_class_name.split("_", 1)
        crop_part = parts[0]
        disease_part = parts[1] if len(parts) > 1 else "Unknown"

    crop = crop_part.replace("Corn_(maize)", "Corn (Maize)")
    crop = crop.replace("Pepper,_bell", "Bell Pepper")
    crop = crop.replace("_", " ").strip()

    is_healthy = "healthy" in disease_part.lower()
    if is_healthy:
        disease = "Healthy"
        health_status = "Healthy"
    else:
        disease = disease_part.replace("_", " ").strip()
        if disease.endswith("."):
            disease = disease[:-1]
        health_status = "Diseased"

    return {
        "crop": crop,
        "disease": disease,
        "health_status": health_status
    }


class PlantHealthInferenceService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(PlantHealthInferenceService, cls).__new__(cls)
            cls._instance._initialized = False
            cls._instance.model = None
            cls._instance.class_names = []
            cls._instance.class_metadata = {}
            cls._instance.model_version = "v1.0.0"
        return cls._instance

    def initialize(self):
        """Loads model and class labels into memory once."""
        if self._initialized:
            return

        self.model = None
        self.class_names = []
        self.class_metadata = {}
        self.model_version = "v1.0.0"

        # 1. Load Class Labels
        if settings.CLASS_LABELS_PATH.exists():
            with open(settings.CLASS_LABELS_PATH) as f:
                labels_data = json.load(f)
            self.class_names = labels_data.get("classes", [])
            print(f"Loaded {len(self.class_names)} class labels from {settings.CLASS_LABELS_PATH}")

        # 2. Load Model Version
        if settings.MODEL_VERSION_PATH.exists():
            try:
                with open(settings.MODEL_VERSION_PATH) as f:
                    v_data = json.load(f)
                self.model_version = v_data.get("version", "v1.0.0")
            except Exception:
                pass

        # 3. Load Trained Model
        if settings.MODEL_PATH.exists():
            print(f"Loading trained CNN model from: {settings.MODEL_PATH}")
            _import_tensorflow()
            self.model = keras.models.load_model(str(settings.MODEL_PATH))
            print("Plant health CNN model loaded and warmed up successfully.")
        else:
            print(f"Warning: Model file not found at {settings.MODEL_PATH}. Inference will not be available until model is placed.")

        self._initialized = True

    def is_ready(self) -> bool:
        return self.model is not None and len(self.class_names) > 0

    def predict(self, image_bytes: bytes, crop_hint: Optional[str] = None) -> Dict[str, Any]:
        """
        Executes end-to-end inference on raw image bytes.
        Returns complete diagnostic and recommendation result.
        """
        if not self.is_ready():
            raise RuntimeError("Plant health model is not loaded or initialized.")

        # 1. Validate image
        validate_image_bytes(image_bytes)

        # 2. Preprocess
        preprocessed = preprocess_image_for_inference(image_bytes)

        # 3. Predict probabilities
        predictions = self.model(preprocessed, training=False).numpy()[0]

        # When the farmer picked a crop this model knows, only compare the conditions of that crop.
        # If the photo clearly looks like another crop, say so as well.
        crops = [parse_class_string(c)["crop"] for c in self.class_names]
        looks_like = crops[int(np.argmax(predictions))] if float(np.max(predictions)) >= settings.CONFIDENCE_THRESHOLD else None
        picked = np.array([c == crop_hint for c in crops])
        if picked.any():
            predictions = np.where(picked, predictions, 0.0)
            predictions = predictions / max(float(predictions.sum()), 1e-9)

        # Top prediction
        top_idx = int(np.argmax(predictions))
        top_confidence = float(predictions[top_idx])
        confidence_percent = round(top_confidence * 100.0, 2)

        raw_class_name = self.class_names[top_idx]
        parsed = parse_class_string(raw_class_name)

        # All top probabilities for transparency
        top_indices = [i for i in np.argsort(predictions)[::-1][:3] if predictions[i] > 0]
        top_candidates = []
        for idx in top_indices:
            p = parse_class_string(self.class_names[idx])
            top_candidates.append({
                "crop": p["crop"],
                "condition": p["disease"],
                "confidence": round(float(predictions[idx]) * 100.0, 2)
            })

        # 4. Confidence Threshold Check
        is_uncertain = top_confidence < settings.CONFIDENCE_THRESHOLD

        if is_uncertain:
            health_status = "Uncertain"
            crop = parsed["crop"] if parsed else "Crop / Plant"
            disease = "Uncertain Condition (Low Confidence Diagnosis)"
            explanation = (
                f"The model's highest prediction confidence ({confidence_percent}%) fell below the "
                f"reliability threshold ({int(settings.CONFIDENCE_THRESHOLD * 100)}%). "
                "The image may feature an unsupported plant species, multiple diseases, unusual lighting, or motion blur."
            )
        else:
            health_status = parsed["health_status"]
            crop = parsed["crop"]
            disease = parsed["disease"]
            explanation = (
                f"Detected {disease} on {crop} with {confidence_percent}% confidence based on distinctive foliar symptom patterns."
                if health_status == "Diseased"
                else f"Foliage shows healthy characteristics with {confidence_percent}% confidence."
            )

        # 5. Crop hint consistency check
        crop_match_warning = None
        if picked.any():
            if looks_like and looks_like != crop_hint:
                crop_match_warning = f"Selected crop was '{crop_hint}', but model detected visual features resembling '{looks_like}'."
        elif crop_hint and crop_hint.lower() not in crop.lower() and crop.lower() not in crop_hint.lower():
            crop_match_warning = f"Selected crop was '{crop_hint}', but model detected visual features resembling '{crop}'."

        # 6. Retrieve verified agricultural recommendations
        advisory = get_recommendations_for_prediction(crop, disease, health_status)

        return {
            "success": True,
            "crop": crop,
            "disease": disease,
            "health_status": health_status,
            "confidence": confidence_percent,
            "severity": None,  # Strictly None as per specification until dedicated severity model is trained
            "confidence_threshold": settings.CONFIDENCE_THRESHOLD * 100.0,
            "explanation": explanation,
            "crop_match_warning": crop_match_warning,
            "looks_like": (looks_like if picked.any() else crop) if crop_match_warning else None,
            "top_candidates": top_candidates,
            "symptoms": advisory["symptoms"],
            "causes": advisory["causes"],
            "preventive_measures": advisory["preventive_measures"],
            "management_practices": advisory["management_practices"],
            "next_steps": advisory["next_steps"],
            "model_version": self.model_version
        }


inference_service = PlantHealthInferenceService()
