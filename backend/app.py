from __future__ import annotations

import os
import re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
import requests

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from backend.config import DISTRICTS_GEOJSON, ROOT
from backend.services import advisor, assistant, farm, field, field_deep, news, weather
from backend.services import plant_health_bridge as plant_health
from backend.services.llm import analyze_farm, farm_plan, lang_error, llm_configured, normalize_lang

Season = Literal["Kharif", "Rabi", "Summer", "Annual"]
Water = Literal["rainfed", "limited", "assured"]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    advisor.product()  # fail at start, not on the first farmer's request, if the data file is missing
    if plant_health.database_service is not None and plant_health.inference_service is not None:
        try:
            await plant_health.database_service.initialize()
            plant_health.inference_service.initialize()
        except Exception as exc:
            print(f"Leaf scan startup failed: {exc}")
    elif plant_health.load_error:
        print(f"Leaf scan unavailable: {plant_health.load_error}")
    yield
    db = plant_health.database_service
    if db is not None and getattr(db, "mongo_client", None):
        db.mongo_client.close()


app = FastAPI(title="CropSense Maharashtra", version="2.0.0", lifespan=lifespan)
api = APIRouter(prefix="/api")


class AnalyzeBody(BaseModel):
    district: str
    crop: str
    season: Season
    water: Water = "limited"
    ph: float | None = Field(None, ge=3, le=11)
    language: str | None = None


class Harvest(BaseModel):
    year: str = Field(pattern=r"^20\d\d-\d\d$")
    quintals: float = Field(ge=0, le=100000)
    acres: float = Field(gt=0, le=1000)


class SoilTest(BaseModel):
    ph: float | None = Field(None, ge=3, le=11)
    n: float | None = Field(None, ge=0, le=2000)
    p: float | None = Field(None, ge=0, le=500)
    k: float | None = Field(None, ge=0, le=5000)


class Point(BaseModel):
    lat: float = Field(ge=15, le=23)
    lon: float = Field(ge=72, le=81.5)


class FarmBody(BaseModel):
    """Sent in the body, not the address, so a farm's details do not end up in access logs. Nothing is stored."""

    district: str
    crop: str
    season: Season
    water: Water = "limited"
    acres: float = Field(gt=0, le=1000)
    sowing: date | None = None
    price: float | None = Field(None, gt=0, le=200000)
    cost_per_acre: float | None = Field(None, ge=0, le=2000000)
    soil: SoilTest = SoilTest()
    harvests: list[Harvest] = Field(default=[], max_length=5)
    place: Point | None = None
    language: str | None = None

    @model_validator(mode="after")
    def near_now(self):
        if self.sowing and not date.today() - timedelta(550) <= self.sowing <= date.today() + timedelta(370):
            raise ValueError("The sowing date must be within the last 18 months or the next 12.")
        return self


class Turn(BaseModel):
    who: Literal["farmer", "helper"]
    text: str = Field(min_length=1, max_length=2000)


class AskBody(BaseModel):
    turns: list[Turn] = Field(min_length=1, max_length=12)
    language: str | None = None
    farm: FarmBody | None = None

    @model_validator(mode="after")
    def question_last(self):
        if self.turns[-1].who != "farmer":
            raise ValueError("The last turn must be the farmer's question.")
        return self


class SpeakBody(BaseModel):
    text: str = Field(min_length=1, max_length=1800)
    language: str | None = None


class FieldBody(BaseModel):
    corners: list[Point] = Field(min_length=3, max_length=20)


def _district(name: str) -> str:
    if name not in advisor.product()["districts"]:
        raise HTTPException(404, f"Unknown district: {name}")
    return name


def _crop(district: str, crop: str, season: str) -> dict:
    detail = advisor.crop_detail(_district(district), crop, season)
    if detail is None:
        raise HTTPException(404, "No official record for this crop in this district and season")
    return detail


@api.get("/health")
def health():
    engine = plant_health.inference_service
    p = advisor.product()
    return {
        "ok": True,
        "data_built": p["built"],
        "districts": len(p["districts"]),
        "crops": len(p["crops"]),
        "llm_configured": llm_configured(),
        "leaf_scan": bool(engine and engine.is_ready()),
    }


@api.get("/meta")
def meta():
    p = advisor.product()
    return {
        "districts": p["districts"],
        "crops": list(p["crops"].values()),
        "latest_year": p["latest_year"],
        "window_years": p["window_years"],
        "advice": llm_configured(),
    }


@api.get("/districts.geojson")
def districts_geojson():
    return FileResponse(DISTRICTS_GEOJSON, media_type="application/geo+json", headers={"Cache-Control": "public, max-age=86400"})


@api.get("/recommend")
def recommend(district: str, season: Season, water: Water = "limited", ph: float | None = Query(None, ge=3, le=11)):
    """GET, so the installed app can show the last answer again without a connection."""
    return advisor.recommend(_district(district), season, water, ph)


@api.get("/crop")
def crop(district: str = Query(...), crop: str = Query(...), season: Season = Query(...)):
    return _crop(district, crop, season)


@api.get("/about")
def about():
    return {**advisor.about(), "farm_sources": farm.guide()["sources"]}


@api.get("/news")
def farm_news(district: str | None = None):
    return {**news.latest(_district(district) if district else None), **news.schemes()}


@api.post("/analyze")
def analyze(body: AnalyzeBody):
    lang = normalize_lang(body.language)
    _crop(body.district, body.crop, body.season)
    if not llm_configured():
        raise HTTPException(503, lang_error("missing_key", lang))
    # The figures are looked up here, so the text can only be about numbers this product publishes.
    result = advisor.recommend(body.district, body.season, body.water, body.ph)
    item = next((c for c in result["crops"] if c["crop"] == body.crop), None)
    if item is None:
        raise HTTPException(400, "This crop normally needs irrigation in this district")
    facts = {
        "district": body.district,
        "season": "long-duration or perennial crop" if body.season == "Annual" else body.season,
        "crop": advisor.product()["crops"][body.crop]["name"],
        "farmer_water_source": body.water,
        "soil_ph_from_farmer": body.ph,
        "soil_ph_check": item["ph_check"],
        "typical_yield_kg_per_ha": item["yield"],
        "yield_range_kg_per_ha": [item["low"], item["high"]],
        "yield_is": "an assumed district figure repeated in the official table, not measured harvests" if item["standing"] else "district average from official statistics" if item["tier"] == "field" else "Maharashtra state average, no district figure exists",
        "state_average_kg_per_ha": item["state_yield"],
        "share_of_local_crop_area_irrigated": item["irr_share"],
        "evidence": item["evidence"],
    }
    try:
        text = analyze_farm({**facts, "language": lang})
    except Exception as e:
        raise HTTPException(502, str(e)) from e
    return {"analysis": text, "language": lang, "model": os.environ.get("LLM_MODEL", "gemini-3.6-flash")}


def _farm(body: FarmBody) -> dict:
    _district(body.district)
    out = farm.my_farm(body.model_dump())
    if out is None:
        raise HTTPException(404, "No official record for this crop in this district and season")
    return out


def _weather(body: FarmBody) -> dict:
    if body.place:
        lat, lon = body.place.lat, body.place.lon
    else:
        lat, lon = advisor.centre(body.district)
    return {**weather.report(lat, lon, body.sowing), "from_field": body.place is not None}


@api.get("/farm/choices")
def farm_choices(district: str, season: Season, water: Water = "limited", ph: float | None = Query(None, ge=3, le=11)):
    return {"crops": farm.choices(_district(district), season, water, ph)}


@api.post("/farm")
def my_farm(body: FarmBody):
    return _farm(body)


@api.post("/farm/weather")
def farm_weather(body: FarmBody):
    _district(body.district)
    try:
        return _weather(body)
    except requests.RequestException as e:
        raise HTTPException(502, "The weather service did not answer") from e


def _field(read, body: FieldBody):
    try:
        return read([(c.lat, c.lon) for c in body.corners])
    except field.FieldError as e:
        raise HTTPException(422, f"field.{e}") from e
    except ImportError as e:
        raise HTTPException(503, "field.missing") from e
    except Exception as e:  # the image service fails in many ways; none of them should look like a result
        print(f"Field reading failed: {type(e).__name__}: {e}")
        raise HTTPException(502, "field.failed") from e


@api.post("/farm/field")
def farm_field(body: FieldBody):
    return _field(field.look, body)


@api.post("/farm/field/deep")
def farm_field_deep(body: FieldBody):
    return _field(field_deep.deep, body)


def _readable(v):
    """2026-12-10 as 10 December 2026, so the model has no date format to copy or misread."""
    if isinstance(v, dict):
        return {k: _readable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_readable(x) for x in v]
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        d = date.fromisoformat(v)
        return f"{d.day} {d:%B %Y}"
    if isinstance(v, str) and re.fullmatch(r"\d\d-\d\d", v):
        d = date.fromisoformat(f"2024-{v}")
        return f"{d.day} {d:%B}"
    return v


def _plan_facts(body: FarmBody, r: dict, w: dict | None) -> dict:
    """Only what the page itself shows, in words a language model cannot misread."""
    sold = "quintals of " + {"cotton": "seed cotton (kapas)", "rice": "paddy"}.get(body.crop, "produce")
    feed = r["fertiliser"]
    named = {"nitrogen": feed["ratings"]["n"], "phosphorus": feed["ratings"]["p"], "potassium": feed["ratings"]["k"], "pH for this crop": r["ph_check"]}
    facts = {
        "today": date.today().isoformat(),
        "farm": {"district": body.district, "crop": advisor.product()["crops"][body.crop]["name"], "season": body.season,
                 "field_acres": body.acres, "water_source": {"rainfed": "rain only", "limited": "a few waterings", "assured": "water all season"}[body.water]},
        "sowing_date": r["calendar"]["sowing"] or "not decided",
        "days_since_sowing": r["calendar"]["day"],
        "advised_sowing_window": r["calendar"]["window"],
        "sowing_timing": r["calendar"]["timing"],
        "expected_harvest": {"unit": f"{sold} from the whole field", "low": r["quintals"]["low"], "high": r["quintals"]["high"],
                             "based_on": "the farmer's own past harvests and the district record" if r["yield"]["n"] else "the district average only"},
        "steps": [{k: v for k, v in s.items() if v is not None} for s in r["calendar"]["steps"] if s.get("state") != "past"],
        "soil_test": {"done": "yes, do not advise another test", "ratings": {k: v for k, v in named.items() if v}} if any(named.values()) else "not done",
    }
    if feed["dose"]:
        facts["fertiliser_for_whole_field"] = {"option_with_DAP": feed["with_dap"], "option_without_DAP": feed["plain"],
                                               "recommended_for_this_region": feed["dose"]["own_region"]}
    else:
        facts["fertiliser_for_whole_field"] = "no official dose found; follow the Soil Health Card or ask the KVK"
    if w:
        facts["weather_next_7_days"] = [{"date": d["date"], "rain_mm": round(d["rain"]), "max_c": round(d["max"]), "min_c": round(d["min"]),
                                         "dry_and_calm": d["spray"]} for d in w["days"]]
        facts["weather_warnings"] = w["alerts"]
        facts["rain_against_normal"] = w["rain"]
    return _readable(facts)


@api.post("/farm/notes")
def farm_notes(body: FarmBody):
    lang = normalize_lang(body.language)
    if not llm_configured():
        raise HTTPException(503, lang_error("missing_key", lang))
    r = _farm(body)
    if r["too_dry"]:
        raise HTTPException(400, "This crop normally needs irrigation in this district")
    try:
        w = _weather(body)
    except requests.RequestException:
        w = None
    try:
        return {"analysis": farm_plan(_plan_facts(body, r, w), lang), "language": lang}
    except Exception as e:
        raise HTTPException(502, str(e)) from e


MAX_AUDIO = 4_000_000  # about two minutes


def _guard(request: Request) -> None:
    if not assistant.allowed(request.client.host if request.client else "?"):
        raise HTTPException(429, "assistant.slow")


@api.post("/assistant/ask")
def assistant_ask(body: AskBody, request: Request):
    """The conversation lives in the browser and is sent each time. Nothing is stored here."""
    _guard(request)
    lang = normalize_lang(body.language)
    facts = None
    if body.farm:
        try:
            r = _farm(body.farm)
            try:
                w = _weather(body.farm)
            except requests.RequestException:
                w = None
            facts = _plan_facts(body.farm, r, w)
        except HTTPException:
            pass  # an old saved farm should not stop a general question
    try:
        return {"answer": assistant.ask([t.model_dump() for t in body.turns], lang, facts)}
    except RuntimeError as e:
        raise HTTPException(503, f"assistant.{e}") from e


@api.post("/assistant/hear")
async def assistant_hear(request: Request, language: str = "mr"):
    _guard(request)
    audio = bytearray()
    async for part in request.stream():
        audio += part
        if len(audio) > MAX_AUDIO:
            raise HTTPException(413, "assistant.long")
    if audio[:4] != b"RIFF":
        raise HTTPException(415, "assistant.failed")
    try:
        return {"heard": await run_in_threadpool(assistant.hear, bytes(audio), normalize_lang(language))}
    except (RuntimeError, ValueError) as e:
        raise HTTPException(503, f"assistant.{e}" if isinstance(e, RuntimeError) else "assistant.failed") from e


@api.post("/assistant/speak")
def assistant_speak(body: SpeakBody, request: Request):
    _guard(request)
    try:
        return Response(assistant.speak(body.text, normalize_lang(body.language)), media_type="audio/wav")
    except RuntimeError as e:
        raise HTTPException(503, f"assistant.{e}") from e


app.include_router(api)

if plant_health.router is not None and plant_health.settings is not None:
    app.include_router(plant_health.router)
    upload_dir = plant_health.settings.UPLOAD_DIR
    upload_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="plant-uploads")

DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404)
        target = (DIST / full_path).resolve()
        if full_path and target.is_relative_to(DIST.resolve()) and target.is_file():
            return FileResponse(target)
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
