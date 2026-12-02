"""
tests/test_dataset_pipeline.py
------------------------------
Unit tests for dataset acquisition and verification logic.
"""

import io
import pytest
from pathlib import Path
from PIL import Image

from scripts.download_datasets import validate_image_file, compute_file_hash


def test_validate_image_file(tmp_path):
    # 1. Valid image
    valid_file = tmp_path / "valid.jpg"
    img = Image.new("RGB", (100, 100), color="green")
    img.save(valid_file, "JPEG")
    assert validate_image_file(valid_file) is True

    # 2. Corrupted file (random bytes)
    corrupt_file = tmp_path / "corrupt.jpg"
    with open(corrupt_file, "wb") as f:
        f.write(b"NOT_A_VALID_IMAGE_HEADER_XYZ")
    assert validate_image_file(corrupt_file) is False

    # 3. Zero byte file
    empty_file = tmp_path / "empty.jpg"
    empty_file.touch()
    assert validate_image_file(empty_file) is False


def test_compute_file_hash(tmp_path):
    test_file = tmp_path / "hash_test.txt"
    test_file.write_text("CropHealthTestBytes")
    h1 = compute_file_hash(test_file)
    assert len(h1) == 32
    assert isinstance(h1, str)

