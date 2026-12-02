"""
backend/app/utils/image_utils.py
--------------------------------
Image validation, safe loading, preprocessing for MobileNetV2,
and file saving utilities.
"""

import io
import uuid
from pathlib import Path
from PIL import Image
import numpy as np

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB
IMAGE_SIZE = (224, 224)


def validate_image_bytes(image_bytes: bytes, filename: str = "") -> None:
    """
    Validates image bytes for extension, size, and header corruption.
    Raises ValueError on invalid input.
    """
    if not image_bytes or len(image_bytes) == 0:
        raise ValueError("Uploaded file is empty.")

    if len(image_bytes) > MAX_FILE_SIZE:
        raise ValueError(f"Image file exceeds maximum permitted size of {MAX_FILE_SIZE // (1024 * 1024)}MB.")

    if filename:
        ext = Path(filename).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported image format '{ext}'. Allowed formats: {', '.join(ALLOWED_EXTENSIONS)}")

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()
    except Exception as e:
        raise ValueError(f"Invalid or corrupted image data: {str(e)}")


def preprocess_image_for_inference(image_bytes: bytes) -> np.ndarray:
    """
    Decodes image bytes, converts to RGB, resizes to (224, 224),
    and applies MobileNetV2 normalization: (pixel / 127.5) - 1.0 -> [-1.0, 1.0].
    Returns batch array with shape (1, 224, 224, 3).
    """
    with Image.open(io.BytesIO(image_bytes)) as img:
        if img.mode != "RGB":
            img = img.convert("RGB")
        resized = img.resize(IMAGE_SIZE, Image.Resampling.BILINEAR)
        img_arr = np.array(resized, dtype=np.float32)

    # MobileNetV2 preprocessing: (img / 127.5) - 1.0
    normalized = (img_arr / 127.5) - 1.0
    batched = np.expand_dims(normalized, axis=0)
    return batched


def save_uploaded_image(image_bytes: bytes, upload_dir: Path, original_filename: str = "") -> str:
    """
    Saves image bytes with a unique UUID-based filename.
    Returns relative image path string.
    """
    upload_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(original_filename).suffix.lower() if original_filename else ".jpg"
    if ext not in ALLOWED_EXTENSIONS:
        ext = ".jpg"

    unique_filename = f"scan_{uuid.uuid4().hex[:12]}{ext}"
    dest_path = upload_dir / unique_filename

    with open(dest_path, "wb") as f:
        f.write(image_bytes)

    return f"/uploads/{unique_filename}"

