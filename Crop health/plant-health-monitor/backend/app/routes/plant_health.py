"""
backend/app/routes/plant_health.py
----------------------------------
REST API endpoints for plant health scanning, inference, history, and analytics.
"""

import os
import uuid
from typing import Optional
from fastapi import APIRouter, File, UploadFile, Form, HTTPException, Query, status

from ..config import settings
from ..schemas.plant_health import (
    AnalysisResponse,
    ScanHistoryItem,
    ScanHistoryListResponse,
    DashboardStatsResponse,
    DeleteResponse,
    HealthCheckResponse
)
from ..services.field_crop_service import CROPS as FIELD_CROPS, field_crop_service
from ..services.inference_service import inference_service
from ..services.database_service import database_service
from ..utils.image_utils import save_uploaded_image

router = APIRouter(prefix="/api/plant-health", tags=["Plant Health"])


@router.get("/health", response_model=HealthCheckResponse)
async def get_health_status():
    """Health check endpoint: reports inference engine and database status."""
    return HealthCheckResponse(
        status="healthy" if inference_service.is_ready() else "degraded",
        mode=settings.MODE,
        model_loaded=inference_service.is_ready(),
        model_version=inference_service.model_version,
        classes_count=len(inference_service.class_names),
        storage_backend=database_service.db_type
    )


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_plant_image(
    file: UploadFile = File(..., description="Captured camera image or plant leaf image file"),
    crop: Optional[str] = Form(None, description="Optional crop hint from user"),
    user_id: Optional[str] = Form("farmer_guest", description="User ID for scan attribution")
):
    """
    Analyzes an uploaded or camera-captured plant leaf image.
    1. Validates format and decodes image.
    2. Runs MobileNetV2 CNN inference.
    3. Applies confidence thresholds.
    4. Enriches with ICAR-compliant agricultural management recommendations.
    5. Stores scan record in database and saves image reference.
    """
    service = field_crop_service if crop in FIELD_CROPS else inference_service
    if not service.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Plant health model is not loaded or ready. Verify model artifact exists."
        )

    # Read image bytes
    try:
        contents = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read uploaded image file: {str(e)}")

    # Execute inference
    try:
        prediction = service.predict(contents, crop)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error executing AI model inference: {str(e)}")

    # Save image for persistent reference
    try:
        image_url = save_uploaded_image(contents, settings.UPLOAD_DIR, file.filename or "scan.jpg")
    except Exception as e:
        image_url = ""

    scan_id = str(uuid.uuid4())

    # Build scan record for database
    scan_record = {
        "scan_id": scan_id,
        "user_id": user_id or "farmer_guest",
        "image_url": image_url,
        "crop": prediction["crop"],
        "disease": prediction["disease"],
        "health_status": prediction["health_status"],
        "confidence": prediction["confidence"],
        "severity": prediction["severity"],
        "symptoms": prediction["symptoms"],
        "recommendations": prediction["preventive_measures"] + prediction["management_practices"],
        "next_steps": prediction["next_steps"],
        "model_version": prediction["model_version"]
    }

    # Save to database (asynchronously)
    try:
        await database_service.save_scan(scan_record)
    except Exception as e:
        print(f"Warning: Failed to save scan to database: {e}")

    # Build response
    response_data = dict(prediction)
    response_data["scan_id"] = scan_id
    response_data["image_url"] = image_url

    return response_data


@router.get("/history", response_model=ScanHistoryListResponse)
async def get_scan_history(
    user_id: Optional[str] = Query(None, description="Optional user ID filter"),
    limit: int = Query(50, ge=1, le=200, description="Max records to retrieve"),
    skip: int = Query(0, ge=0, description="Records to skip for pagination")
):
    """Retrieves paginated scan history records."""
    try:
        scans = await database_service.get_scans(user_id=user_id, limit=limit, skip=skip)
        return ScanHistoryListResponse(
            success=True,
            total=len(scans),
            scans=scans
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query scan history: {str(e)}")


@router.get("/history/{scan_id}", response_model=ScanHistoryItem)
async def get_scan_detail(scan_id: str):
    """Retrieves details of a specific scan by ID."""
    try:
        scan = await database_service.get_scan_by_id(scan_id)
        if not scan:
            raise HTTPException(status_code=404, detail=f"Scan record with ID '{scan_id}' not found.")
        return scan
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching scan record: {str(e)}")


@router.delete("/history/{scan_id}", response_model=DeleteResponse)
async def delete_scan(scan_id: str):
    """Deletes a scan record and its photo."""
    try:
        scan = await database_service.get_scan_by_id(scan_id)
        deleted = await database_service.delete_scan(scan_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Scan record '{scan_id}' not found.")
        # The photo goes with the record. Only the file name is used, so a record cannot point outside the folder.
        name = os.path.basename((scan or {}).get("image_url") or "")
        if name:
            (settings.UPLOAD_DIR / name).unlink(missing_ok=True)
        return DeleteResponse(
            success=True,
            message="Scan record deleted successfully.",
            scan_id=scan_id
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting scan record: {str(e)}")


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_dashboard_statistics():
    """Retrieves aggregated monitoring analytics for the dashboard."""
    try:
        stats = await database_service.get_analytics_stats()
        return DashboardStatsResponse(
            success=True,
            **stats
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to compute dashboard stats: {str(e)}")

