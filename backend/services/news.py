"""Farm news from the Maharashtra government's own news site, and the main schemes a farmer can apply to.

Headlines come from Mahasamvad (Directorate General of Information and Public Relations). Gemini only translates and
shortens them; a summary with a number the article does not contain is thrown away and the headline stands alone.
"""
from __future__ import annotations

import html
import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import requests

from backend.config import ROOT
from backend.services.llm import _WRONG_SCRIPT, LIGHT_MODELS, gemini, llm_configured

API = "https://mahasamvad.in/wp-json/wp/v2/posts"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; KrishiDrishti farm news)"}
KEEP = ROOT / "data" / "cache" / "news.json"
SCHEMES = ROOT / "data" / "product" / "schemes.json"
FRESH_S = 3 * 3600
DAYS, SHOWN, BATCH = 45, 36, 4
LOAN, DROUGHT = 18129, 19347  # the site's own sections for the 2026 loan waiver and the 2026 drought
DISTRICTS = {244: "Ahilyanagar", 256: "Akola", 254: "Amravati", 241: "Beed", 265: "Bhandara", 258: "Buldhana", 263: "Chandrapur",
             238: "Chhatrapati Sambhajinagar", 251: "Dharashiv", 245: "Dhule", 264: "Gadchiroli", 266: "Gondia", 275: "Hingoli", 246: "Jalgaon",
             240: "Jalna", 230: "Kolhapur", 249: "Latur", 261: "Nagpur", 250: "Nanded", 247: "Nandurbar", 243: "Nashik", 225: "Palghar",
             252: "Parbhani", 235: "Pune", 226: "Raigad", 227: "Ratnagiri", 232: "Sangli", 234: "Satara", 231: "Sindhudurg", 236: "Solapur",
             224: "Thane", 262: "Wardha", 257: "Washim", 255: "Yavatmal"}
# A headline must be about farming, not only mention a minister.
FARM = re.compile("शेतकर|शेती|शेततळ|कृषी|कृषि|पीक|पिका|पिकां|दुष्काळ|चारा|हमीभाव|खरेदी केंद्र|धान|कापूस|कापस|सोयाबीन|कांदा|ऊस|बियाण|खत|सिंचन|फळबाग|"
                  "कर्जमुक्ती|कर्जमाफी|आवर्तन|दूध|पशुधन|गोमात|फार्मर|ॲग्री|अॅग्री|अतिवृष्टी|गारपीट")
TOPICS = ("money", "loan", "insurance", "water", "market", "advice", "other")
SYSTEM = (
    "You prepare official government news for farmers in Maharashtra, India. You get a list of press releases in Marathi. "
    "For each, return its id and: useful (true only if a farmer can act on it or will be affected by it: money, loans, insurance, dates, rules, "
    "water releases, buying centres, sowing or pest advice; false for visits, speeches, reviews and praise of politicians), "
    f"topic (one of {', '.join(TOPICS)}), "
    "title as an object with en, hi and mr: a plain headline under 90 characters that says what changed, without names of politicians, "
    "and text as an object with en, hi and mr: one or two short sentences saying what it means for a farmer and what to do, if the release says so. "
    "Use only facts in the release. Never add a date, amount, condition or web address that is not there. Say if something is only announced and not yet decided. "
    "Write every number in digits 0-9 in the same unit as the release, for example 4.87 lakh. Copy the unit exactly: 1 कोटी 44 लाख is 1 crore 44 lakh, not 1.44 lakh. Do not add up numbers. "
    "Hindi and Marathi must be natural and simple, in Devanagari. "
    'Return JSON only: {"items": [{"id": 1, "useful": true, "topic": "loan", "title": {"en": "", "hi": "", "mr": ""}, "text": {"en": "", "hi": "", "mr": ""}}]}'
)
_lock = threading.Lock()
_working = threading.Event()


def plain(markup: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", markup, flags=re.S))).strip()


_UNIT = {1e2: "शे|hundred", 1e3: "हजार|हज़ार|हज़ार|thousand", 1e5: "लाखां|लाखों|लाख|लक्ष|lakhs|lakh|lacs|lac",
         1e7: "कोटीं|कोटी|कोटि|करोड़|करोड़|crores|crore"}
_SIZE = {w: size for size, words in _UNIT.items() for w in words.split("|")}
_PART = re.compile(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*(" + "|".join(sorted(_SIZE, key=len, reverse=True)) + ")?", re.I)


def amounts(text: str, every_part: bool = False) -> set[float]:
    """Numbers with their units worked out, in three languages: ४ हजार ७६४ कोटी and 4,764 crore are the same amount.

    Checking digits alone is not enough: 1.44 lakh and 1.44 crore share them. `every_part` also keeps the pieces of a joined amount."""
    t = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    out, run, end, last = set(), None, -9, 0.0
    for m in _PART.finditer(t):
        v, unit = float(m[1].replace(",", "")), _SIZE.get((m[2] or "").lower(), 1)
        near = run is not None and last > 1 and t[end:m.start()].strip() == ""
        if near and unit < last:
            whole = run + v * unit
        elif near and last == 1e3 and unit > last:
            whole = (run + v) * unit
        else:
            if run is not None:
                out.add(run)
            whole = v * unit
        if every_part:
            out |= {v * unit, whole}
        run, end, last = whole, m.end(), unit
    return out | ({run} if run is not None else set())


def backed(text: str, known: set[float]) -> bool:
    """Every amount is in the release. Large ones may be rounded a little, as in 17.67 crore for 17,67,87,000."""
    return all(x in known or (x >= 10000 and any(abs(x - k) <= 0.005 * k for k in known)) for x in amounts(text))


def clean(item: dict, source: str) -> dict | None:
    """Only the parts of the model's answer that can be shown."""
    if not isinstance(item.get("useful"), bool):
        return None
    out = {"useful": item["useful"], "topic": item.get("topic") if item.get("topic") in TOPICS else "other", "title": {}, "text": {}}
    known = amounts(source, every_part=True)
    for part, longest in (("title", 160), ("text", 600)):
        got = item.get(part) or {}
        for lang in ("en", "hi", "mr"):
            v = str(got.get(lang) or "").strip()
            if v and len(v) <= longest and not _WRONG_SCRIPT.search(v) and "http" not in v and backed(v, known):
                out[part][lang] = v
    return out


def _load() -> dict:
    try:
        return json.loads(KEEP.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"at": 0, "items": []}


def _save(data: dict) -> None:
    KEEP.parent.mkdir(parents=True, exist_ok=True)
    part = KEEP.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    part.replace(KEEP)


def fetch() -> list[dict]:
    after = (datetime.now(timezone.utc) - timedelta(DAYS)).strftime("%Y-%m-%dT00:00:00")
    asks = [{"categories": LOAN, "per_page": 12}, {"categories": DROUGHT, "per_page": 30}, {"search": "शेतकरी", "per_page": 50},
            {"search": "कृषी", "per_page": 40}, {"search": "पीक", "per_page": 30}]
    seen, worked = {}, False
    for ask in asks:
        try:
            r = requests.get(API, params={**ask, "after": after, "_fields": "id,date,link,title,content,categories"}, headers=HEADERS, timeout=25)
            r.raise_for_status()
            rows = r.json()
            worked = True
        except (requests.RequestException, ValueError):
            continue
        for p in rows:
            title = plain(p["title"]["rendered"])
            if FARM.search(title) and str(p["link"]).startswith("https://mahasamvad.in/"):
                seen[p["id"]] = {"id": p["id"], "date": p["date"][:10], "link": p["link"], "original": title, "body": plain(p["content"]["rendered"])[:3500],
                                 "districts": sorted({DISTRICTS[c] for c in p["categories"] if c in DISTRICTS})}
    if not worked:
        raise requests.ConnectionError("news site did not answer")
    return sorted(seen.values(), key=lambda p: (p["date"], p["id"]), reverse=True)[:60]


def summarise(batch: list[dict]) -> dict[int, dict]:
    ask = json.dumps([{"id": p["id"], "date": p["date"], "headline": p["original"], "release": p["body"]} for p in batch], ensure_ascii=False)
    text = gemini(SYSTEM, [{"role": "user", "parts": [{"text": ask}]}], as_json=True, tokens=8192, timeout=90, models=LIGHT_MODELS)
    by_id = {p["id"]: p for p in batch}
    out = {}
    answer = json.loads(text)
    for item in answer if isinstance(answer, list) else answer.get("items", []):  # some models leave out the outer object
        p = by_id.get(item.get("id"))
        done = p and clean(item, p["original"] + " " + p["date"] + " " + p["body"])
        if done:
            out[p["id"]] = done
    return out


def refresh() -> None:
    """Runs in the background. Each release is sent to the model once and the result is kept."""
    try:
        old = _load()
        notes = {p["id"]: p["note"] for p in old["items"] if p.get("note")}
        items = fetch()
        data = {"at": time.time(), "items": [{**p, "note": notes.get(p["id"])} for p in items]}
        _save(data)
        if not llm_configured():
            return
        todo = [p for p in data["items"] if not p["note"]]
        for i in range(0, len(todo), BATCH):
            try:
                got = summarise(todo[i:i + BATCH])
            except (RuntimeError, ValueError, AttributeError) as e:
                print(f"News summaries stopped: {e}")
                data["at"] = time.time() - FRESH_S + 900  # ask again in fifteen minutes
                _save(data)
                break  # the rest keep their original headline until the next refresh
            for p in todo[i:i + BATCH]:
                p["note"] = got.get(p["id"])
            _save(data)
    except requests.RequestException as e:
        print(f"News refresh failed: {e}")
        data = _load()
        data["at"] = time.time() - FRESH_S + 600  # try again in ten minutes, not on every visit
        _save(data)
    finally:
        _working.clear()


def ensure_fresh() -> None:
    with _lock:
        if _working.is_set() or time.time() - _load()["at"] < FRESH_S:
            return
        _working.set()
    threading.Thread(target=refresh, daemon=True).start()


@lru_cache(maxsize=1)
def schemes() -> dict:
    return json.loads(SCHEMES.read_text(encoding="utf-8"))


def latest(district: str | None = None) -> dict:
    ensure_fresh()
    data = _load()
    out = []
    read = sum(bool(p.get("note")) for p in data["items"])
    for p in data["items"]:
        n = p.get("note")
        if (n and not n["useful"]) or (not n and read >= 12):  # an unread headline may be only a speech
            continue
        if district and p["districts"] and district not in p["districts"]:
            continue
        out.append({"id": p["id"], "date": p["date"], "link": p["link"], "original": p["original"], "districts": p["districts"],
                    "topic": n["topic"] if n else "other", "title": n["title"] if n else {}, "text": n["text"] if n else {}})
    return {"items": out[:SHOWN], "updated": data["at"] or None, "working": _working.is_set()}
