"""
backend/app/schemas/plant_health.py
-----------------------------------
Pydantic data models for request validation and API responses.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class CandidatePrediction(BaseModel):
    crop: str
    condition: str
    confidence: float


class AnalysisResponse(BaseModel):
    success: bool
    scan_id: Optional[str] = None
    image_url: Optional[str] = None
    crop: str
    disease: str
    health_status: str  # "Healthy" | "Diseased" | "Uncertain"
    confidence: float
    severity: Optional[str] = None
    confidence_threshold: float
    explanation: str
    crop_match_warning: Optional[str] = None
    looks_like: Optional[str] = None
    source: Optional[Dict[str, str]] = None
    top_candidates: List[CandidatePrediction] = []
    symptoms: List[str] = []
    causes: Optional[str] = None
    preventive_measures: List[str] = []
    management_practices: List[str] = []
    next_steps: List[str] = []
    model_version: str


class ScanHistoryItem(BaseModel):
    scan_id: str
    user_id: str
    image_url: str
    crop: str
    disease: str
    health_status: str
    confidence: float
    severity: Optional[str] = None
    symptoms: List[str] = []
    recommendations: List[str] = []
    next_steps: List[str] = []
    timestamp: str
    model_version: str


class ScanHistoryListResponse(BaseModel):
    success: bool
    total: int
    scans: List[ScanHistoryItem]


class DashboardStatsResponse(BaseModel):
    success: bool
    total_scans: int
    healthy_plants: int
    diseased_plants: int
    uncertain_scans: int
    crop_distribution: Dict[str, int]
    disease_distribution: Dict[str, int]
    recent_scans: List[Dict[str, Any]]
    storage_backend: str


class DeleteResponse(BaseModel):
    success: bool
    message: str
    scan_id: str


class HealthCheckResponse(BaseModel):
    status: str
    mode: str
    model_loaded: bool
    model_version: str
    classes_count: int
    storage_backend: str

