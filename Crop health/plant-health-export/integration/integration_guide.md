# PLANT HEALTH MONITORING MODULE: INTEGRATION GUIDE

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
