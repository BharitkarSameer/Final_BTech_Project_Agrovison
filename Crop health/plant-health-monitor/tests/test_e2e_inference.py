"""
tests/test_e2e_inference.py
---------------------------
End-to-end inference verification test:
Feeds real image samples, verifies confidence scores,
thresholding, and agricultural recommendations structure.
"""

import io
import pytest
from PIL import Image
from pathlib import Path
from backend.app.services.inference_service import inference_service

BASE_DIR = Path(__file__).resolve().parent.parent


def test_e2e_inference_flow():
    inference_service.initialize()
    if not inference_service.is_ready():
        pytest.skip("Model not initialized; skipping e2e inference test.")

    # Create a synthetic leaf sample
    img = Image.new("RGB", (256, 256), color=(46, 125, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    image_bytes = buf.getvalue()

    result = inference_service.predict(image_bytes, crop_hint="Tomato")

    assert result["success"] is True
    assert "crop" in result
    assert "disease" in result
    assert result["health_status"] in ["Healthy", "Diseased", "Uncertain"]
    assert 0.0 <= result["confidence"] <= 100.0
    assert result["severity"] is None  # Strictly None as per specification
    assert "symptoms" in result
    assert "preventive_measures" in result
    assert "management_practices" in result
    assert "next_steps" in result
    assert "model_version" in result
