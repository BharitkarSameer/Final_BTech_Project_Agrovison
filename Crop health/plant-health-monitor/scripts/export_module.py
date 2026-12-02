#!/usr/bin/env python3
"""
scripts/export_module.py
------------------------
Packages the Plant Health Monitoring module into an ultra-portable, self-contained,
inference-only transfer package for integration with the friend's Crop Yield Prediction project.

Verification & Packaging Steps:
1. Verifies that plant_health_model.keras, class_labels.json, model_config.json,
   and model_version.json exist and are intact.
2. Copies only inference-essential code: backend, frontend, model artifacts.
3. Generates integration guide, API contract, and Docker deployment manifests.
4. Strips training datasets, intermediate caches, and heavy training tools.
5. Creates package_manifest.json with integrity hashes.
6. Generates plant-health-monitor-portable.zip archive.
"""

import os
import sys
import shutil
import json
import time
import zipfile
import hashlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
EXPORT_DIR = BASE_DIR.parent / "plant-health-export"
ZIP_OUTPUT_PATH = BASE_DIR.parent / "plant-health-monitor-portable.zip"


def compute_file_sha256(filepath: Path) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_model_artifacts(base_dir: Path):
    """Ensures all essential model artifacts exist prior to export packaging."""
    model_dir = base_dir / "artifacts" / "model"
    required_files = [
        model_dir / "plant_health_model.keras",
        model_dir / "class_labels.json",
        model_dir / "model_config.json",
        model_dir / "model_version.json"
    ]

    missing = [f.name for f in required_files if not f.exists() or f.stat().st_size == 0]
    if missing:
        raise FileNotFoundError(
            f"Cannot package inference module! Missing required trained model artifacts: {', '.join(missing)}. "
            "Please run scripts/train_model.py before export."
        )

    print("All required model artifacts verified successfully:")
    for f in required_files:
        print(f"  [OK] {f.name} ({f.stat().st_size / (1024 * 1024):.2f} MB)")


def copy_directory_tree(src: Path, dst: Path, ignore_patterns=None):
    """Copies directory recursively, omitting ignored cache patterns."""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*(ignore_patterns or [
        "__pycache__", "*.pyc", "*.pyo", ".git", ".pytest_cache", ".keras", "uploads/*"
    ])))


def create_integration_documents(export_dir: Path):
    """Generates integration guide, API contract, and environment templates."""
    integ_dir = export_dir / "integration"
    integ_dir.mkdir(parents=True, exist_ok=True)

    # 1. Integration Guide
    guide_content = """# PLANT HEALTH MONITORING MODULE: INTEGRATION GUIDE

This document guides the integration of this module into the host Crop Yield Prediction System.

## Architectural Portability Guarantee
This package is pre-trained and self-contained.
- **NO DATASET DOWNLOADS:** Datasets were downloaded and preprocessed during initial development only.
- **NO MODEL RETRAINING:** The trained MobileNetV2 model (`artifacts/model/plant_health_model.keras`) is bundled.
- **DEFAULT RUNTIME MODE:** `PLANT_HEALTH_MODE=inference`.

---

## INTEGRATION OPTION A: Independent Microservice (Recommended)
Run this module as an autonomous REST API on the target system alongside the Crop Yield backend.

1. **Unzip package:**
   ```bash
   unzip plant-health-monitor-portable.zip -d plant-health-service
   cd plant-health-service
   ```
2. **Install Inference Dependencies:**
   ```bash
   pip install -r requirements-inference.txt
   ```
3. **Configure Environment:**
   Copy `.env.example` to `.env`. If your Crop Yield Prediction system uses MongoDB:
   ```env
   MONGODB_URI=mongodb://localhost:27017
   DATABASE_NAME=crop_yield_system_db
   PORT=8001
   PLANT_HEALTH_MODE=inference
   ```
   *(If MongoDB is omitted, the service automatically uses its embedded local SQLite database with zero errors!)*

4. **Launch the Service:**
   ```bash
   python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8001
   ```
5. **Connect from Host Frontend / Backend:**
   - Scanner UI available at: `http://localhost:8001/`
   - API Documentation (Swagger): `http://localhost:8001/docs`
   - Diagnostic Endpoint: `POST http://localhost:8001/api/plant-health/analyze`

---

## INTEGRATION OPTION B: Direct Python Import
If the host Crop Yield project uses Python:

1. Copy `backend/app/` and `artifacts/model/` into the host project:
   ```text
   crop-yield-system/
   ├── plant_health/
   │   ├── app/
   │   └── artifacts/model/
   ```
2. Call the inference singleton directly in your Python routes:
   ```python
   from plant_health.app.services.inference_service import inference_service

   # Initialize once at startup
   inference_service.initialize()

   # Predict on raw uploaded image bytes
   result = inference_service.predict(image_bytes, crop_hint="Tomato")
   print(result["crop"], result["disease"], result["health_status"], result["confidence"])
   ```

---

## Embedding the Camera Scanner in Host React / Web Dashboard
The frontend files in `frontend/` are modular:
- Camera logic: `frontend/js/camera.js` (uses browser `getUserMedia` with rear-camera preference).
- API client: `frontend/js/api.js` (point `API_BASE` to the backend URL).
- Or iframe embed: `<iframe src="http://localhost:8001" width="100%" height="800px" frameborder="0"></iframe>`
"""
    with open(integ_dir / "integration_guide.md", "w") as f:
        f.write(guide_content)

    # 2. API Contract
    contract_content = """# PLANT HEALTH MONITORING API CONTRACT

## 1. POST /api/plant-health/analyze
Analyzes an image and returns disease diagnosis and agricultural recommendations.

### Request:
- Content-Type: `multipart/form-data`
- Body Parameters:
  - `file`: (binary file, JPEG/PNG/WEBP, max 15MB)
  - `crop`: (string, optional, e.g. "Tomato", "Potato", "Corn (Maize)")
  - `user_id`: (string, optional, default "farmer_guest")

### Success Response (200 OK):
```json
{
  "success": true,
  "scan_id": "4b68e920-...",
  "image_url": "/uploads/scan_abc123.jpg",
  "crop": "Tomato",
  "disease": "Early blight",
  "health_status": "Diseased",
  "confidence": 94.62,
  "severity": null,
  "confidence_threshold": 60.0,
  "explanation": "Detected Early blight on Tomato with 94.62% confidence...",
  "top_candidates": [
    { "crop": "Tomato", "condition": "Early blight", "confidence": 94.62 },
    { "crop": "Tomato", "condition": "Late blight", "confidence": 3.14 }
  ],
  "symptoms": ["Concentric dark rings on older lower leaves..."],
  "causes": "Fungal pathogen Alternaria solani...",
  "preventive_measures": ["Use certified disease-free seeds..."],
  "management_practices": ["Prune and destroy infected lower leaves..."],
  "next_steps": ["Isolate or prune visibly infected lower foliage..."],
  "model_version": "v1.0.0-..."
}
```

## 2. GET /api/plant-health/history
Query historical plant scans. Query params: `user_id`, `limit`, `skip`.

## 3. GET /api/plant-health/history/{scan_id}
Get full diagnostic report for a specific scan.

## 4. DELETE /api/plant-health/history/{scan_id}
Delete a scan record.

## 5. GET /api/plant-health/stats
Get aggregated monitoring analytics: total scans, healthy, diseased, crop distribution.

## 6. GET /api/plant-health/health
Health check endpoint reporting model status and version.
"""
    with open(integ_dir / "api_contract.md", "w") as f:
        f.write(contract_content)

    # 3. Environment Template
    with open(integ_dir / "environment_template.env", "w") as f:
        f.write("""PLANT_HEALTH_MODE=inference
HOST=0.0.0.0
PORT=8000
MODEL_PATH=artifacts/model/plant_health_model.keras
CLASS_LABELS_PATH=artifacts/model/class_labels.json
MODEL_CONFIG_PATH=artifacts/model/model_config.json
MODEL_VERSION_PATH=artifacts/model/model_version.json
MONGODB_URI=
DATABASE_NAME=plant_health_db
UPLOAD_DIR=backend/uploads
CONFIDENCE_THRESHOLD=0.60
""")


def create_deployment_files(export_dir: Path):
    """Generates Dockerfile and docker-compose.yml for container deployment."""
    deploy_dir = export_dir / "deployment"
    deploy_dir.mkdir(parents=True, exist_ok=True)

    dockerfile_content = """FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \\
    PYTHONDONTWRITEBYTECODE=1 \\
    PLANT_HEALTH_MODE=inference \\
    TF_ENABLE_ONEDNN_OPTS=0

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \\
    libgl1-mesa-glx \\
    libglib2.0-0 \\
    curl \\
    && rm -rf /var/lib/apt/lists/*

# Copy inference requirements
COPY requirements-inference.txt .
RUN pip install --no-cache-dir -r requirements-inference.txt

# Copy application artifacts
COPY backend /app/backend
COPY frontend /app/frontend
COPY artifacts/model /app/artifacts/model

# Expose port
EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \\
    CMD curl -f http://localhost:8000/api/plant-health/health || exit 1

# Run API server
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
"""
    with open(deploy_dir / "Dockerfile", "w") as f:
        f.write(dockerfile_content)

    compose_content = """version: '3.8'

services:
  plant-health-service:
    build:
      context: ..
      dockerfile: deployment/Dockerfile
    container_name: plant_health_ai_service
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      - PLANT_HEALTH_MODE=inference
      - CONFIDENCE_THRESHOLD=0.60
      - MONGODB_URI=mongodb://mongo:27017
      - DATABASE_NAME=plant_health_db
    volumes:
      - scan_uploads:/app/backend/uploads
    depends_on:
      - mongo

  mongo:
    image: mongo:6.0
    container_name: plant_health_mongodb
    restart: unless-stopped
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db

volumes:
  scan_uploads:
  mongo_data:
"""
    with open(deploy_dir / "docker-compose.yml", "w") as f:
        f.write(compose_content)


def generate_package_manifest(export_dir: Path):
    """Computes SHA256 checksums of all exported files and saves package_manifest.json."""
    manifest = {
        "package_name": "plant-health-monitor-portable",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "inference_only",
        "model_architecture": "MobileNetV2 Transfer Learning",
        "files": []
    }

    for p in export_dir.rglob("*"):
        if p.is_file():
            rel = str(p.relative_to(export_dir)).replace("\\", "/")
            sha = compute_file_sha256(p)
            manifest["files"].append({
                "path": rel,
                "size_bytes": p.stat().st_size,
                "sha256": sha
            })

    manifest_file = export_dir / "package_manifest.json"
    with open(manifest_file, "w") as f:
        json.dump(manifest, f, indent=2)

    return manifest


def create_portable_zip(export_dir: Path, zip_dest: Path):
    """Packages export directory into a portable zip file."""
    if zip_dest.exists():
        zip_dest.unlink()

    print(f"\nCompressing into portable ZIP archive: {zip_dest}")
    with zipfile.ZipFile(zip_dest, "w", zipfile.ZIP_DEFLATED) as zipf:
        for p in export_dir.rglob("*"):
            if p.is_file():
                rel_path = p.relative_to(export_dir)
                zipf.write(p, arcname=rel_path)

    zip_size_mb = zip_dest.stat().st_size / (1024 * 1024)
    print(f"Archive successfully generated: {zip_dest.name} ({zip_size_mb:.2f} MB)")


def export():
    print("=============================================================")
    print("       PLANT HEALTH MONITORING: PORTABLE EXPORT MODULE       ")
    print("=============================================================")

    # 1. Verify model artifacts exist
    verify_model_artifacts(BASE_DIR)

    # 2. Reset export directory
    if EXPORT_DIR.exists():
        shutil.rmtree(EXPORT_DIR)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    # 3. Copy Backend (clean)
    print("Copying backend application...")
    copy_directory_tree(BASE_DIR / "backend", EXPORT_DIR / "backend")

    # 4. Copy Frontend
    print("Copying frontend application...")
    copy_directory_tree(BASE_DIR / "frontend", EXPORT_DIR / "frontend")

    # 5. Copy Trained Model Artifacts (Inference only)
    print("Copying trained CNN model artifacts...")
    model_dst = EXPORT_DIR / "artifacts" / "model"
    model_dst.mkdir(parents=True, exist_ok=True)
    for fname in ["plant_health_model.keras", "class_labels.json", "model_config.json", "model_version.json"]:
        src_f = BASE_DIR / "artifacts" / "model" / fname
        if src_f.exists():
            shutil.copy2(src_f, model_dst / fname)

    # 6. Copy Requirements & Configuration
    shutil.copy2(BASE_DIR / "requirements-inference.txt", EXPORT_DIR / "requirements-inference.txt")
    shutil.copy2(BASE_DIR / ".env.example", EXPORT_DIR / ".env.example")

    # 7. Generate Integration Documentation & Deployment manifests
    print("Generating integration guides, API contract, and Docker deployment configs...")
    create_integration_documents(EXPORT_DIR)
    create_deployment_files(EXPORT_DIR)

    # 8. Export Readme
    readme_content = """# Portable AI Plant Health Monitoring & Disease Detection Module

This standalone, integration-ready module provides end-to-end plant disease diagnosis using a fine-tuned MobileNetV2 CNN.

## Quick Start on Host Computer
```bash
# 1. Install lightweight inference dependencies
pip install -r requirements-inference.txt

# 2. Run the application
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000` in your browser.

## Features
- **Inference-Only:** Operates completely without training datasets.
- **Trained MobileNetV2 Model:** Pre-bundled in `artifacts/model/plant_health_model.keras`.
- **Camera Scanning:** Mobile-first rear camera capture and image upload.
- **Agricultural Recommendations:** Aligned with ICAR management practices.
- **Database Portability:** Uses MongoDB if configured; automatically falls back to local SQLite if not.
- **Integration Documentation:** See `integration/integration_guide.md`.
"""
    with open(EXPORT_DIR / "README.md", "w") as f:
        f.write(readme_content)

    # 9. Generate Package Manifest
    manifest = generate_package_manifest(EXPORT_DIR)
    print(f"Package manifest generated: {len(manifest['files'])} files included.")

    # 10. Generate Portable ZIP Archive
    create_portable_zip(EXPORT_DIR, ZIP_OUTPUT_PATH)

    print("\n=============================================================")
    print("              EXPORT PACKAGING COMPLETED                     ")
    print("=============================================================")
    print(f"Export Folder:  {EXPORT_DIR.resolve()}")
    print(f"Portable ZIP:   {ZIP_OUTPUT_PATH.resolve()}")
    print("=============================================================")


if __name__ == "__main__":
    export()

