# PLANT HEALTH MONITORING API CONTRACT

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
