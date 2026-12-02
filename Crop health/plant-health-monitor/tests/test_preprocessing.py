"""
tests/test_preprocessing.py
---------------------------
Unit tests for image preprocessing, taxonomy parsing, and input normalization.
"""

import numpy as np
from PIL import Image
from scripts.preprocess_dataset import parse_class_metadata, validate_and_process_image, IMAGE_SIZE
from backend.app.utils.image_utils import preprocess_image_for_inference, validate_image_bytes
import io


def test_parse_class_metadata():
    # 1. Diseased tomato
    m1 = parse_class_metadata("Tomato___Early_blight")
    assert m1["crop"] == "Tomato"
    assert m1["disease"] == "Early blight"
    assert m1["health_status"] == "Diseased"

    # 2. Healthy potato
    m2 = parse_class_metadata("Potato___healthy")
    assert m2["crop"] == "Potato"
    assert m2["disease"] == "Healthy"
    assert m2["health_status"] == "Healthy"

    # 3. Corn common rust
    m3 = parse_class_metadata("Corn_(maize)___Common_rust_")
    assert m3["crop"] == "Corn (Maize)"
    assert "Common rust" in m3["disease"]
    assert m3["health_status"] == "Diseased"


def test_validate_and_process_image(tmp_path):
    src = tmp_path / "raw.png"
    dst = tmp_path / "processed.jpg"

    # Create raw RGBA image
    img = Image.new("RGBA", (300, 450), color=(34, 139, 34, 255))
    img.save(src, "PNG")

    success = validate_and_process_image(src, dst)
    assert success is True
    assert dst.exists()

    with Image.open(dst) as processed_img:
        assert processed_img.size == IMAGE_SIZE
        assert processed_img.mode == "RGB"


def test_preprocess_image_for_inference():
    buf = io.BytesIO()
    img = Image.new("RGB", (150, 150), color=(128, 128, 128))
    img.save(buf, format="JPEG")
    bytes_data = buf.getvalue()

    validate_image_bytes(bytes_data)
    tensor = preprocess_image_for_inference(bytes_data)

    assert tensor.shape == (1, 224, 224, 3)
    # Normalized range should be approximately within [-1.0, 1.0]
    assert tensor.min() >= -1.1
    assert tensor.max() <= 1.1

