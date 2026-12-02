"""
backend/app/config.py
---------------------
Environment and configuration management for Plant Health Monitor.
Supports both 'inference' mode (default for portable transfer) and 'development' mode.
"""

import os
from pathlib import Path
from pydantic import BaseModel, ConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    # Runtime mode
    MODE: str = os.getenv("PLANT_HEALTH_MODE", "inference")

    # Network
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # Model Artifacts
    MODEL_PATH: Path = Path(os.getenv("MODEL_PATH", str(BASE_DIR / "artifacts" / "model" / "plant_health_model.keras")))
    CLASS_LABELS_PATH: Path = Path(os.getenv("CLASS_LABELS_PATH", str(BASE_DIR / "artifacts" / "model" / "class_labels.json")))
    MODEL_CONFIG_PATH: Path = Path(os.getenv("MODEL_CONFIG_PATH", str(BASE_DIR / "artifacts" / "model" / "model_config.json")))
    MODEL_VERSION_PATH: Path = Path(os.getenv("MODEL_VERSION_PATH", str(BASE_DIR / "artifacts" / "model" / "model_version.json")))

    # Database
    MONGODB_URI: str = os.getenv("MONGODB_URI", "")
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "plant_health_db")
    SQLITE_PATH: Path = Path(os.getenv("SQLITE_PATH", str(BASE_DIR / "backend" / "plant_health.db")))

    # Uploads & Storage
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "backend" / "uploads")))

    # Inference decision threshold
    CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.60"))
    UNKNOWN_CLASS_NAME: str = os.getenv("UNKNOWN_CLASS_NAME", "Unknown/Unsupported Condition")



settings = Settings()
