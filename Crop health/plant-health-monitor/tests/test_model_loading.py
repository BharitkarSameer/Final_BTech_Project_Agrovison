"""
tests/test_model_loading.py
---------------------------
Tests model artifact existence and structure.
"""

import os
import json
import pytest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
keras_cache_dir = BASE_DIR / ".keras"
keras_cache_dir.mkdir(parents=True, exist_ok=True)
os.environ["KERAS_HOME"] = str(keras_cache_dir)
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"


def test_model_artifact_files():
    model_dir = BASE_DIR / "artifacts" / "model"
    model_file = model_dir / "plant_health_model.keras"
    labels_file = model_dir / "class_labels.json"
    config_file = model_dir / "model_config.json"
    version_file = model_dir / "model_version.json"

    # Only run full assertions if model has been trained
    if model_file.exists():
        assert model_file.stat().st_size > 1000
        assert labels_file.exists()
        assert config_file.exists()
        assert version_file.exists()

        with open(labels_file) as f:
            labels_data = json.load(f)
            assert "classes" in labels_data
            assert len(labels_data["classes"]) > 0

        with open(config_file) as f:
            cfg = json.load(f)
            assert cfg["architecture"] == "MobileNetV2"
            assert cfg["input_shape"] == [224, 224, 3]


def test_model_loading_and_inference():
    model_dir = BASE_DIR / "artifacts" / "model"
    model_file = model_dir / "plant_health_model.keras"

    if model_file.exists():
        import tensorflow as tf
        from tensorflow import keras
        import numpy as np

        model = keras.models.load_model(str(model_file))
        assert model is not None

        # Test dummy input tensor of shape (1, 224, 224, 3)
        dummy_input = np.zeros((1, 224, 224, 3), dtype=np.float32)
        preds = model(dummy_input, training=False).numpy()

        assert preds.shape[0] == 1
        assert np.isclose(np.sum(preds), 1.0, atol=1e-3)

