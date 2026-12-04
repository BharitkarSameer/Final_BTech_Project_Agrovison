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
from backend.services import advisor, assistant, farm, field, field_deep, land, money, news, report, roadmap, two_crops, weather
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


class Watering(BaseModel):
    date: date
    light: bool = False


class Check(BaseModel):
    """One weekly check. None means the farmer did not know or was not asked."""

    date: date
    watered: bool | None = None
    rain: float | None = Field(None, ge=0, le=700)  # mm at the farm in the seven days before
    look: Literal["good", "yellow", "wilted", "patchy"] = "good"
    pests: Literal["none", "few", "many"] = "none"
    flowering: bool | None = None


class Seen(BaseModel):
    """The satellite reading the page already has."""

    model_config = {"populate_by_name": True}
    date: date
    kind: Literal["weaker", "similar", "greener"] = Field(alias="class")
    bare: bool
    weak_pct: float = Field(ge=0, le=100)


class RoadmapBody(FarmBody):
    soil_type: Literal["light", "medium", "heavy"] = "medium"
    method: Literal["flood", "sprinkler", "drip"] = "flood"
    season_days: int | None = Field(None, ge=45, le=600)  # for the farmer's own variety
    last_water: date | None = None
    fed: int | None = Field(None, ge=0, le=6)  # fertiliser rounds already given
    done: dict[str, date] = Field(default={}, max_length=60)  # jobs the farmer ticked
    waterings: list[Watering] = Field(default=[], max_length=120)
    checks: list[Check] = Field(default=[], max_length=90)
    flowered: date | None = None
    seen: Seen | None = None
    scan: bool = False  # our leaf scan knows this crop


class TwoBody(BaseModel):
    """Two crops on one field. The field, the season and the water come from the first."""

    first: RoadmapBody
    second: RoadmapBody
    way: Literal["rows", "parts"]
    share: float | None = Field(None, ge=0.1, le=0.9)  # land of the first crop, for separate parts


class Machine(BaseModel):
    """One machine the farmer thinks of buying. All prices are the farmer's own."""

    kind: Literal["tractor", "other"] = "tractor"
    price: float = Field(gt=0, le=20000000)
    rent: float = Field(gt=0, le=100000)  # rupees for one acre
    run: float = Field(0, ge=0, le=100000)  # fuel and driver for one acre
    acres: float = Field(gt=0, le=20000)  # work in a year: land times rounds
    interest: float | None = Field(None, ge=0, le=40)


class MoneyBody(FarmBody):
    target: float | None = Field(None, gt=0, le=100000000)
    machine: Machine | None = None


class Who(BaseModel):
    """Printed on the cover if the farmer wants it. Not stored."""

    name: str = Field("", max_length=60)
    village: str = Field("", max_length=60)
    taluka: str = Field("", max_length=60)


class ReportBody(RoadmapBody):
    language: Literal["en", "mr"] = "en"
    corners: list[Point] = Field(default=[], max_length=20)
    target: float | None = Field(None, gt=0, le=100000000)
    machine: Machine | None = None
    sheet: dict[Literal["seed", "fertiliser", "manure", "protection", "labour", "machine", "bullock", "water", "other", "family"], float] = {}
    who: Who = Who()

    @model_validator(mode="after")
    def whole_field(self):
        if 0 < len(self.corners) < 3:
            raise ValueError("A field has at least three corners.")
        if any(not 0 <= v <= 2000000 for v in self.sheet.values()):
            raise ValueError("A cost must be between 0 and 2000000.")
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
    return {**advisor.about(), "farm_sources": {**farm.guide()["sources"], **roadmap.guide()["sources"], **land.SOURCES, **two_crops.guide()["sources"], **money.plans()["sources"]}}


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


def _place(body: FarmBody) -> tuple[float, float]:
    return (body.place.lat, body.place.lon) if body.place else advisor.centre(body.district)


def _weather(body: FarmBody) -> dict:
    lat, lon = _place(body)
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


@api.post("/farm/roadmap")
def farm_roadmap(body: RoadmapBody):
    _district(body.district)
    if not roadmap.supported(body.crop):
        return {"available": False}
    out = roadmap.roadmap(body.model_dump(), *_place(body))
    if out is None:
        raise HTTPException(404, "No official record for this crop in this district and season")
    return {"available": True, **out}


@api.get("/farm/pairs")
def farm_pairs(district: str, season: Season):
    return {"pairs": two_crops.pairs(_district(district), season)}


@api.post("/farm/two")
def farm_two(body: TwoBody):
    _district(body.first.district)
    out = two_crops.two(body.first.model_dump(), body.second.model_dump(), body.way, body.share, *_place(body.first))
    if out is None:
        raise HTTPException(404, "No plan for these two crops together in this district and season")
    return out


def _field(read, body: FieldBody):
    try:
        return field.whole.submit(read, [(c.lat, c.lon) for c in body.corners]).result()
    except field.FieldError as e:
        raise HTTPException(422, f"field.{e}") from e
    except ImportError as e:
        raise HTTPException(503, "field.missing") from e
    except Exception as e:  # the image service fails in many ways; none of them should look like a result
        print(f"Field reading failed: {type(e).__name__}: {e}")
        raise HTTPException(502, "field.failed") from e


@api.post("/farm/money")
def farm_money(body: MoneyBody):
    _district(body.district)
    f = body.model_dump(exclude={"target", "machine"})
    out = money.money(f, body.target, body.machine.model_dump() if body.machine else None)
    if out is None:
        raise HTTPException(404, "No record for this crop, district and season.")
    return out


@api.post("/farm/report")
def farm_report(body: ReportBody):
    """The plan as a PDF. It is made in memory and not kept."""
    _district(body.district)
    b = body.model_dump(exclude={"who", "language"})
    b["corners"] = [(c.lat, c.lon) for c in body.corners]
    who = {k: " ".join(v.split()) for k, v in body.who.model_dump().items()}
    try:
        out = report.make(b, _place(body), body.language, who)
    except ImportError as e:
        raise HTTPException(503, "report.missing") from e
    if out is None:
        raise HTTPException(404, "No official record for this crop in this district and season")
    name = report.file_name(b, body.language, date.today())
    return Response(out, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@api.post("/farm/field")
def farm_field(body: FieldBody):
    return _field(field.look, body)


@api.post("/farm/field/deep")
def farm_field_deep(body: FieldBody):
    return _field(field_deep.deep, body)


@api.post("/farm/land")
def farm_land(body: FieldBody):
    return _field(land.kept, body)


@api.post("/farm/land/years")
def farm_land_years(body: FieldBody):
    return _field(land.past, body)


@api.post("/farm/land/progress")
def farm_land_progress(body: FieldBody):
    return land.progress([(c.lat, c.lon) for c in body.corners])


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
