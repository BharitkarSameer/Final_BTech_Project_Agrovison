"""
backend/app/main.py
-------------------
Main entry point for Plant Health Monitoring and Disease Detection API.
Provides:
- Startup model loading and warming up (singleton)
- Asynchronous database initialization (MongoDB or local SQLite)
- Static file serving for uploads and frontend application
- CORS middleware for multi-origin microservice and embedded use
"""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .config import settings
from .routes.plant_health import router as plant_health_router
from .services.inference_service import inference_service
from .services.database_service import database_service

BASE_DIR = Path(__file__).resolve().parent.parent.parent
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager: loads AI model and initializes DB once at startup."""
    print("=============================================================")
    print("      STARTING PLANT HEALTH MONITORING MICROSERVICE          ")
    print(f"      Mode: {settings.MODE.upper()}                          ")
    print("=============================================================")

    # Ensure upload directory exists
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    # Initialize Database
    await database_service.initialize()

    # Initialize and warm up Inference Model
    inference_service.initialize()

    yield

    print("Shutting down Plant Health Monitoring Service...")
    if database_service.mongo_client:
        database_service.mongo_client.close()


app = FastAPI(
    title="AI Plant Health Monitoring & Disease Detection API",
    description="Production-ready REST API for camera/image plant disease diagnostics using MobileNetV2.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Middleware (supports friend's project domain, localhost, mobile web)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Routes
app.include_router(plant_health_router)

# Mount Uploads directory for static image retrieval
if settings.UPLOAD_DIR.exists():
    app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")

# Mount Frontend directory
frontend_dir = BASE_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_frontend_index():
        index_file = frontend_dir / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "Plant Health API active. Visit /docs for Swagger documentation."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=False)
