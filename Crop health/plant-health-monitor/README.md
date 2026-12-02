# AI Plant Health Monitoring & Disease Detection Module

A standalone, portable, production-grade computer vision system for real-time agricultural crop disease detection and plant health monitoring using deep transfer learning with **MobileNetV2**.

---

## Key Architectural Principles & Portability Guarantee

1. **One-Time Dataset & Training Lifecycle:**
   - Dataset acquisition (`scripts/download_datasets.py`), preprocessing (`scripts/preprocess_dataset.py`), CNN model training (`scripts/train_model.py`), and evaluation (`scripts/evaluate_model.py`) are executed **ONLY during initial development**.
   - Datasets are retained locally in the development workspace.
   - When this module is transferred to another system, it runs in **`PLANT_HEALTH_MODE=inference`** using the pre-trained `artifacts/model/plant_health_model.keras`.
   - **Zero dataset downloads, zero preprocessing, and zero retraining occur on startup.**

2. **Standalone & Integration-Ready:**
   - Developed completely independently from the host Crop Yield Prediction project.
   - Exposes clean, stable REST APIs (`POST /api/plant-health/analyze`, `GET /api/plant-health/history`, `GET /api/plant-health/stats`).
   - Supports two integration modes: **Option A (Autonomous Microservice)** and **Option B (Direct In-Process Python Import)**.

3. **Database Portability:**
   - Dynamically supports **MongoDB** if `MONGODB_URI` is provided.
   - Automatically falls back to embedded persistent **SQLite** (`backend/plant_health.db`) with identical schemas and query capabilities if MongoDB is not present, guaranteeing zero runtime errors on any machine.

4. **Agricultural Recommendations Engine:**
   - Incorporates verified agricultural knowledge based on **ICAR (Indian Council of Agricultural Research)** and state agricultural university extension guidelines.
   - Focuses on biological control (*Trichoderma*, *Pseudomonas*, neem formulations), cultural sanitation, and safe preventive measures.
   - Severity detection is set to `null` to avoid unvalidated fabrication.

---

## Directory Structure

```text
plant-health-monitor/
├── data/                                 # Retained in development environment
│   ├── raw/
│   │   ├── plantvillage/                 # Curated RGB leaf images
│   │   ├── plantdoc/                     # Unconstrained real-world field images
│   │   └── icar/                         # Indian agriculture rice & maize datasets
│   ├── processed/
│   │   ├── train/                        # 70% stratified training split
│   │   ├── validation/                   # 15% validation split
│   │   └── test/                         # 15% held-out test split
│   └── metadata/
│       ├── dataset_sources.json          # Provenance, licenses, and URLs
│       ├── dataset_manifest.json         # Checksums and file index
│       ├── dataset_statistics.json       # Distribution, splits, and class weights
│       └── class_mapping.json            # Unified taxonomy mapping
├── artifacts/
│   ├── model/
│   │   ├── plant_health_model.keras      # Trained MobileNetV2 CNN model
│   │   ├── class_labels.json             # Class index to human-readable labels
│   │   ├── model_config.json             # Hyperparameters & input specification
│   │   └── model_version.json            # Version tracking & training metadata
│   └── evaluation/
│       ├── classification_report.json    # Precision, recall, and F1-score per class
│       ├── confusion_matrix.png          # Normalized confusion matrix heatmap
│       ├── training_history.png          # Accuracy and loss curves
│       └── evaluation_summary.json       # Overall performance & threshold metrics
├── backend/
│   ├── app/
│   │   ├── main.py                       # FastAPI application & lifespan management
│   │   ├── config.py                     # Environment settings
│   │   ├── routes/
│   │   │   └── plant_health.py           # REST endpoints
│   │   ├── schemas/
│   │   │   └── plant_health.py           # Pydantic request/response schemas
│   │   ├── services/
│   │   │   ├── inference_service.py      # Singleton CNN prediction engine
│   │   │   ├── recommendation_service.py # ICAR advisory knowledge base
│   │   │   └── database_service.py       # Configurable MongoDB / SQLite persistence
│   │   └── utils/
│   │       └── image_utils.py            # Image decoding, validation, and normalization
│   └── uploads/                          # Stored scan images
├── frontend/
│   ├── index.html                        # Mobile-first scanner & monitoring dashboard
│   ├── css/
│   │   └── style.css                     # Responsive agricultural styling
│   └── js/
│       ├── app.js                        # UI coordinator & data loaders
│       ├── camera.js                     # MediaDevices camera controller (rear camera)
│       └── api.js                        # REST API client
├── scripts/
│   ├── download_datasets.py              # Automated dataset acquisition (Run once)
│   ├── preprocess_dataset.py             # Validation, duplicate filter, splitting (Run once)
│   ├── train_model.py                    # MobileNetV2 transfer learning (Run once)
│   ├── evaluate_model.py                 # Test split & real-world evaluation (Run once)
│   └── export_module.py                  # Generates portable transfer zip
├── tests/                                # Automated unit, integration, and e2e test suite
├── requirements.txt                      # Complete development dependencies
├── requirements-inference.txt            # Lightweight runtime inference dependencies
├── .env.example                          # Environment variable template
└── README.md
```

---

## Execution Instructions

### Step 1: Initial Dataset Acquisition (Run Once in Development)
```bash
python scripts/download_datasets.py --samples-per-class 35
```
Downloads curated RGB images from PlantVillage, real-world field images from PlantDoc, and logs AIKosh / ICAR dataset licensing metadata.

### Step 2: Data Preprocessing (Run Once in Development)
```bash
python scripts/preprocess_dataset.py
```
Validates images, removes corrupted files and duplicates, resizes to 224x224, maps to unified taxonomy, performs 70/15/15 stratified splitting (preventing data leakage), and calculates class weights.

### Step 3: CNN Model Training (Run Once in Development)
```bash
python scripts/train_model.py
```
Trains MobileNetV2 with ImageNet transfer learning (classification head training followed by fine-tuning, early stopping, and class weighting). Saves `artifacts/model/plant_health_model.keras`.

### Step 4: Model Evaluation (Run Once in Development)
```bash
python scripts/evaluate_model.py
```
Generates confusion matrix, precision/recall/F1 metrics, and evaluates domain adaptation on real-world field images.

### Step 5: Start Backend Application & Scanner UI
```bash
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000` in any web browser or mobile device on the same local network.

### Step 6: Package for Transfer to Host System
```bash
python scripts/export_module.py
```
Packages all inference code, trained model, frontend, and integration guides into:
`plant-health-monitor-portable.zip`.

