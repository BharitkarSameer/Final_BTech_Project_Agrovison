"""
tests/test_api.py
-----------------
API tests using FastAPI TestClient:
- Health check
- Stats endpoint
- History listing and deletion
- Error validation
"""

import io
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_check_endpoint(client):
    resp = client.get("/api/plant-health/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "mode" in data
    assert "storage_backend" in data


def test_stats_endpoint(client):
    resp = client.get("/api/plant-health/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "total_scans" in data
    assert "healthy_plants" in data
    assert "diseased_plants" in data


def test_history_endpoint(client):
    resp = client.get("/api/plant-health/history")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert isinstance(data["scans"], list)


def test_analyze_invalid_file(client):
    # Sending invalid text file instead of image
    resp = client.post(
        "/api/plant-health/analyze",
        files={"file": ("test.txt", b"This is not a picture", "text/plain")}
    )
    assert resp.status_code == 400


def test_analyze_valid_leaf_image(client):
    # Create test image
    img = Image.new("RGB", (224, 224), color=(34, 139, 34))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    resp = client.post(
        "/api/plant-health/analyze",
        files={"file": ("leaf.jpg", buf.getvalue(), "image/jpeg")},
        data={"crop": "Tomato", "user_id": "test_farmer"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "crop" in data
    assert "disease" in data
    assert data["health_status"] in ["Healthy", "Diseased", "Uncertain"]
    assert "confidence" in data
    assert "symptoms" in data
    assert "preventive_measures" in data
    assert data["scan_id"] is not None
