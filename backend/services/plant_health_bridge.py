"""Load the Crop health monitor without colliding with this project's packages.

The monitor lives in ``Crop health/plant-health-monitor`` and its Python package
is also named ``app``. It is imported only after that folder is placed first on
``sys.path``, and only when it is not already a loaded non-package module.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PH_BACKEND = ROOT / "Crop health" / "plant-health-monitor" / "backend"

settings = None
router = None
inference_service = None
database_service = None
load_error: str | None = None
_attempted = False


def ensure_loaded() -> bool:
    """Import the plant-health router and services. Safe to call more than once."""
    global settings, router, inference_service, database_service, load_error, _attempted

    if _attempted:
        return router is not None
    _attempted = True

    if not (PH_BACKEND / "app").is_dir():
        load_error = f"Plant health module not found at {PH_BACKEND}"
        return False

    backend_path = str(PH_BACKEND)
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)

    existing = sys.modules.get("app")
    if existing is not None and not hasattr(existing, "__path__"):
        del sys.modules["app"]

    try:
        from app.config import settings as _settings
        from app.routes.plant_health import router as _router
        from app.services.database_service import database_service as _db
        from app.services.inference_service import inference_service as _inference
    except Exception as exc:
        load_error = f"{type(exc).__name__}: {exc}"
        return False

    settings = _settings
    router = _router
    inference_service = _inference
    database_service = _db
    load_error = None
    return True


ensure_loaded()
