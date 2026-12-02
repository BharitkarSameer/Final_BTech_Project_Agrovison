# Portable AI Plant Health Monitoring & Disease Detection Module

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
