"""
backend/app/services/database_service.py
----------------------------------------
Configurable, portable persistence layer for Plant Health Monitoring.
Supports:
1. MongoDB (via Motor async driver) when MONGODB_URI is provided.
2. Local Persistent SQLite fallback (embedded zero-config) when MongoDB is not present.
Ensures zero runtime errors on any machine regardless of external database installation.
"""

import os
import json
import sqlite3
import datetime
from pathlib import Path
from typing import List, Dict, Optional, Any
from ..config import settings


class DatabaseService:
    def __init__(self):
        self.db_type = "sqlite"
        self.mongo_client = None
        self.mongo_db = None
        self.sqlite_path = settings.SQLITE_PATH

    async def initialize(self):
        """Initializes database connection (MongoDB if available, else SQLite)."""
        if settings.MONGODB_URI:
            try:
                import motor.motor_asyncio
                self.mongo_client = motor.motor_asyncio.AsyncIOMotorClient(
                    settings.MONGODB_URI,
                    serverSelectionTimeoutMS=3000
                )
                # Verify connection
                await self.mongo_client.admin.command('ping')
                self.mongo_db = self.mongo_client[settings.DATABASE_NAME]
                self.db_type = "mongodb"
                print(f"Connected successfully to MongoDB: {settings.DATABASE_NAME}")
                return
            except Exception as e:
                print(f"MongoDB connection failed ({e}). Falling back to local embedded SQLite database.")
                self.mongo_client = None
                self.mongo_db = None

        # Fallback: SQLite
        self.db_type = "sqlite"
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_sqlite_schema()
        print(f"Initialized local persistent SQLite storage: {self.sqlite_path}")

    def _init_sqlite_schema(self):
        """Creates SQLite tables if they do not exist."""
        conn = sqlite3.connect(self.sqlite_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS plant_health_scans (
                scan_id TEXT PRIMARY KEY,
                user_id TEXT,
                image_url TEXT,
                crop TEXT,
                disease TEXT,
                health_status TEXT,
                confidence REAL,
                severity TEXT,
                symptoms TEXT,
                recommendations TEXT,
                next_steps TEXT,
                timestamp TEXT,
                model_version TEXT
            )
        """)
        conn.commit()
        conn.close()

    async def save_scan(self, scan_data: Dict[str, Any]) -> Dict[str, Any]:
        """Saves a new scan record."""
        # Ensure timestamp
        if "timestamp" not in scan_data or not scan_data["timestamp"]:
            scan_data["timestamp"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

        if self.db_type == "mongodb" and self.mongo_db is not None:
            doc = dict(scan_data)
            await self.mongo_db.plant_health_scans.insert_one(doc)
            doc.pop("_id", None)
            return doc

        # SQLite implementation
        conn = sqlite3.connect(self.sqlite_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO plant_health_scans (
                scan_id, user_id, image_url, crop, disease, health_status,
                confidence, severity, symptoms, recommendations, next_steps,
                timestamp, model_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            scan_data.get("scan_id"),
            scan_data.get("user_id", "farmer_guest"),
            scan_data.get("image_url", ""),
            scan_data.get("crop", ""),
            scan_data.get("disease", ""),
            scan_data.get("health_status", ""),
            float(scan_data.get("confidence", 0.0)),
            scan_data.get("severity") or None,
            json.dumps(scan_data.get("symptoms", [])),
            json.dumps(scan_data.get("recommendations", [])),
            json.dumps(scan_data.get("next_steps", [])),
            scan_data.get("timestamp"),
            scan_data.get("model_version", "v1.0.0")
        ))
        conn.commit()
        conn.close()
        return scan_data

    async def get_scans(self, user_id: Optional[str] = None, limit: int = 50, skip: int = 0) -> List[Dict[str, Any]]:
        """Retrieves scan history with pagination."""
        if self.db_type == "mongodb" and self.mongo_db is not None:
            query = {}
            if user_id:
                query["user_id"] = user_id
            cursor = self.mongo_db.plant_health_scans.find(query).sort("timestamp", -1).skip(skip).limit(limit)
            results = []
            async for doc in cursor:
                doc.pop("_id", None)
                results.append(doc)
            return results

        # SQLite
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if user_id:
            cursor.execute("""
                SELECT * FROM plant_health_scans WHERE user_id = ?
                ORDER BY timestamp DESC LIMIT ? OFFSET ?
            """, (user_id, limit, skip))
        else:
            cursor.execute("""
                SELECT * FROM plant_health_scans
                ORDER BY timestamp DESC LIMIT ? OFFSET ?
            """, (limit, skip))

        rows = cursor.fetchall()
        results = []
        for r in rows:
            results.append({
                "scan_id": r["scan_id"],
                "user_id": r["user_id"],
                "image_url": r["image_url"],
                "crop": r["crop"],
                "disease": r["disease"],
                "health_status": r["health_status"],
                "confidence": r["confidence"],
                "severity": r["severity"],
                "symptoms": json.loads(r["symptoms"]) if r["symptoms"] else [],
                "recommendations": json.loads(r["recommendations"]) if r["recommendations"] else [],
                "next_steps": json.loads(r["next_steps"]) if r["next_steps"] else [],
                "timestamp": r["timestamp"],
                "model_version": r["model_version"]
            })
        conn.close()
        return results

    async def get_scan_by_id(self, scan_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single scan by scan_id."""
        if self.db_type == "mongodb" and self.mongo_db is not None:
            doc = await self.mongo_db.plant_health_scans.find_one({"scan_id": scan_id})
            if doc:
                doc.pop("_id", None)
            return doc

        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM plant_health_scans WHERE scan_id = ?", (scan_id,))
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None

        return {
            "scan_id": row["scan_id"],
            "user_id": row["user_id"],
            "image_url": row["image_url"],
            "crop": row["crop"],
            "disease": row["disease"],
            "health_status": row["health_status"],
            "confidence": row["confidence"],
            "severity": row["severity"],
            "symptoms": json.loads(row["symptoms"]) if row["symptoms"] else [],
            "recommendations": json.loads(row["recommendations"]) if row["recommendations"] else [],
            "next_steps": json.loads(row["next_steps"]) if row["next_steps"] else [],
            "timestamp": row["timestamp"],
            "model_version": row["model_version"]
        }

    async def delete_scan(self, scan_id: str) -> bool:
        """Deletes a scan record by scan_id."""
        if self.db_type == "mongodb" and self.mongo_db is not None:
            res = await self.mongo_db.plant_health_scans.delete_one({"scan_id": scan_id})
            return res.deleted_count > 0

        conn = sqlite3.connect(self.sqlite_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM plant_health_scans WHERE scan_id = ?", (scan_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    async def get_analytics_stats(self) -> Dict[str, Any]:
        """Calculates dashboard metrics and aggregate health statistics."""
        all_scans = await self.get_scans(limit=1000)
        total_scans = len(all_scans)
        healthy_count = sum(1 for s in all_scans if s.get("health_status") == "Healthy")
        diseased_count = sum(1 for s in all_scans if s.get("health_status") == "Diseased")
        uncertain_count = sum(1 for s in all_scans if s.get("health_status") == "Uncertain")

        crop_counts = {}
        disease_counts = {}
        for s in all_scans:
            c = s.get("crop", "Unknown")
            crop_counts[c] = crop_counts.get(c, 0) + 1
            if s.get("health_status") == "Diseased":
                d = f"{c} - {s.get('disease', 'Unknown')}"
                disease_counts[d] = disease_counts.get(d, 0) + 1

        recent_scans = all_scans[:5]

        return {
            "total_scans": total_scans,
            "healthy_plants": healthy_count,
            "diseased_plants": diseased_count,
            "uncertain_scans": uncertain_count,
            "crop_distribution": crop_counts,
            "disease_distribution": disease_counts,
            "recent_scans": recent_scans,
            "storage_backend": self.db_type
        }

database_service = DatabaseService()
