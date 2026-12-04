"""My farm report: the plan of the My farm page as a PDF, in English or Marathi.

It asks the same functions as the page and uses the page's own sentences (frontend/src/locales), so the two cannot disagree.
report_text.json holds only what the page does not say. Nothing is stored."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
from html import escape
from math import cos, floor, hypot, radians

from backend.config import DISTRICTS_GEOJSON, ROOT
from backend.services import farm, field, land, money, roadmap, weather
from backend.services.pages import DEEP, GREEN, H, INK, LEAF, LEFT, LINE, MUTED, RED, SOFT, SUN, W, WATER, WIDE, Book, rect, row, svg

LANGS = ("en", "mr")
BRAND = {"en": "KrishiDrishti", "mr": "कृषि दृष्टि"}
# The same lists as in farmText.ts and MoneyPlan.tsx.
SOWN_ONCE = ("mango", "orange", "mosambi", "pomegranate", "grapes")
CASH = ("cotton", "sugarcane", "onion", "tomato", "potato", "turmeric", "banana", *SOWN_ONCE)
ITEMS = ("seed", "fertiliser", "manure", "protection", "labour", "machine", "bullock", "water", "other", "family")
MONTHS = {
    "en": ("January February March April May June July August September October November December".split(), "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), "Mon Tue Wed Thu Fri Sat Sun".split()),
    "mr": ("जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split(), "जाने फेब्रु मार्च एप्रिल मे जून जुलै ऑग सप्टें ऑक्टो नोव्हें डिसें".split(), "सोम मंगळ बुध गुरु शुक्र शनि रवि".split()),
}
TOP_CROPS = 6


@lru_cache
def _site(lang: str) -> dict:
    return json.loads((ROOT / "frontend" / "src" / "locales" / lang / "translation.json").read_text(encoding="utf-8"))


@lru_cache
def _own() -> dict:
    return json.loads((ROOT / "backend" / "services" / "report_text.json").read_text(encoding="utf-8"))


def num(v: float) -> str:
    """1234567.25 as 12,34,567.3, like the page."""
    v = floor(abs(v) * 10 + 0.5) / 10 * (1 if v >= 0 else -1)
    whole, _, rest = f"{abs(v):.1f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    while head:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return ("-" if v < 0 else "") + tail + ("" if rest == "0" else "." + rest)


def whole(v: float) -> int:
    return floor(v + 0.5)


def rupees(v: float) -> str:
    return ("−" if v < 0 else "") + "₹" + num(abs(whole(v)))


class Words:
    """Text in one language. Everything that comes out is safe to put into HTML."""

    def __init__(self, lang: str):
        self.lang = lang

    def t(self, key: str, **v) -> str:
        x = _site(self.lang)
        for k in key.split("."):
            x = x[k]
        return self._fill(x, v)

    def o(self, key: str, **v) -> str:
        return self._fill(_own()[key][LANGS.index(self.lang)], v)

    @staticmethod
    def _fill(text: str, v: dict) -> str:
        return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: escape(str(v[m[1]])), escape(text, quote=False))

    def day(self, iso: str | date) -> str:
        d = iso if isinstance(iso, date) else date.fromisoformat(iso)
        return f"{d.day} {MONTHS[self.lang][1][d.month - 1]}"

    def full(self, iso: str | date) -> str:
        d = iso if isinstance(iso, date) else date.fromisoformat(iso)
        return f"{d.day} {MONTHS[self.lang][0][d.month - 1]} {d.year}"

    def month_day(self, md: str) -> str:
        return f"{int(md[3:])} {MONTHS[self.lang][0][int(md[:2]) - 1]}"

    def week(self, iso: str) -> str:
        return MONTHS[self.lang][2][date.fromisoformat(iso).weekday()]


class Sources:
    """Numbers the sources in the order they are used."""

    def __init__(self):
        self.list: list[dict] = []

    def __call__(self, *sources: dict | None) -> str:
        marks = []
        for s in sources:
            if not s:
                continue
            found = next((i for i, x in enumerate(self.list) if x["url"] == s["url"]), None)
            if found is None:
                self.list.append(s)
                found = len(self.list) - 1
            marks.append(found + 1)
        return f' <span class="m s">[{", ".join(map(str, sorted(set(marks))))}]</span>' if marks else ""


def gather(b: dict, place: tuple[float, float], today: date) -> dict | None:
    """Everything the page shows. Parts that a service did not answer stay None and the report says so."""
    r = farm.my_farm(b, today)
    if r is None:
        return None

    def quiet(work):
        try:
            return work()
        except Exception as e:  # a missing part must not cost the farmer the whole report
            print(f"Report part failed: {type(e).__name__}")
            return None

    corners = b.get("corners") or []
    with ThreadPoolExecutor(3) as ex:
        sky = ex.submit(quiet, lambda: weather.report(*place, b["sowing"], today))
        road = ex.submit(quiet, lambda: roadmap.roadmap(b, *place, today)) if roadmap.supported(b["crop"]) else None
        about = ex.submit(quiet, lambda: field.whole.submit(land.kept, corners).result()) if corners else None
        return {
            "r": r, "weather": sky.result(), "road": road.result() if road else None, "road_ok": road is not None, "land": about.result() if about else None,
            "past": land.known(corners) if corners else None,  # only if the page has read it, as it takes up to a minute
            "choices": farm.choices(b["district"], b["season"], b["water"], b["soil"].get("ph")),
            "plan": money.money(b, b.get("target"), b.get("machine")),
        }


@lru_cache
def _shapes() -> list[tuple[str, list]]:
    out = []
    for f in json.loads(DISTRICTS_GEOJSON.read_text(encoding="utf-8"))["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        out.append((f["properties"]["district"], [p[0] for p in polys]))
    return out


def district_map(district: str, place: tuple[float, float], w: float) -> tuple[str, float]:
    """Maharashtra with the farmer's district filled in."""
    points = [p for _, rings in _shapes() for ring in rings for p in ring]
    x0, x1 = min(p[0] for p in points), max(p[0] for p in points)
    y0, y1 = min(p[1] for p in points), max(p[1] for p in points)
    kx = w / (x1 - x0)
    ky = kx / cos(radians((y0 + y1) / 2))
    h = ky * (y1 - y0)
    at = lambda lon, lat: (kx * (lon - x0), ky * (y1 - lat))

    def path(ring):
        line = [f"{x:.1f} {y:.1f}" for x, y in (at(*p[:2]) for p in ring)]
        return "M" + "L".join(a for i, a in enumerate(line) if not i or a != line[i - 1]) + "Z"

    shapes = sorted(_shapes(), key=lambda s: s[0] == district)
    body = "".join(f'<path d="{"".join(path(r) for r in rings)}" fill="{GREEN if name == district else SOFT}" stroke="#ffffff" stroke-width="0.8"/>' for name, rings in shapes)
    x, y = at(place[1], place[0])
    return svg(w, h, body + f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{SUN}" stroke="#ffffff" stroke-width="1.4"/>'), h


def field_shape(corners: list[tuple[float, float]], size: float) -> tuple[str, float, list[int]]:
    """The field as drawn, north up, and the length of each side in metres."""
    lat = sum(c[0] for c in corners) / len(corners)
    m = [((c[1] - corners[0][1]) * 111320 * cos(radians(lat)), (c[0] - corners[0][0]) * 110574) for c in corners]
    sides = [whole(hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(m, m[1:] + m[:1])]
    x0, y1 = min(p[0] for p in m), max(p[1] for p in m)
    wide, tall = max(p[0] for p in m) - x0, y1 - min(p[1] for p in m)
    k = (size - 16) / max(wide, tall, 1)
    h = k * tall + 16
    pts = " ".join(f"{8 + k * (x - x0):.1f},{8 + k * (y1 - y):.1f}" for x, y in m)
    dots = "".join(f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="3" fill="{SUN}"/>' for p in pts.split())
    return svg(size, h, f'<polygon points="{pts}" fill="{SOFT}" stroke="{GREEN}" stroke-width="2"/>{dots}'), h, sides


def make(b: dict, place: tuple[float, float], lang: str, who: dict | None = None, today: date | None = None, g: dict | None = None) -> bytes | None:
    today = today or date.today()
    g = g or gather(b, place, today)
    return Report(b, place, lang, who or {}, today, g).pdf() if g else None


class Report:
    def __init__(self, b: dict, place, lang: str, who: dict, today: date, g: dict):
        self.b, self.place, self.who, self.today, self.g = b, place, who, today, g
        self.r, self.road, self.plan = g["r"], g["road"], g["plan"]
        self.w = Words(lang)
        self.t, self.o = self.w.t, self.w.o
        self.book, self.src = Book(), Sources()
        self.crop = self.t(f"crops.{b['crop']}")
        self.district = self.t(f"districts.{b['district']}")
        self.per = 10 if b["crop"] == "sugarcane" else 1  # quintals in the unit it is sold by
        self.unit_key = "t" if self.per == 10 else "q"
        self.unit = self.t(f"farm.unit.{self.unit_key}")
        self.sold = self.t(f"farm.unit.{b['crop']}") if b["crop"] in ("cotton", "rice") else self.unit
        self.acres = num(b["acres"])
        self.cane = (self.r["official_price"] or {}).get("kind") == "frp"

    # Small helpers

    def amount(self, quintals: float) -> str:
        v = quintals / self.per
        return num(whole(v) if v >= 20 else v)

    def per_acre(self, kg_ha: float) -> str:
        return self.amount(kg_ha * self.r["sold_factor"] / 247.105)

    def kind(self, k: str) -> str:
        """Says what sort of figure it is."""
        return f'<span class="g s">{self.o(f"kind.{k}")}</span>'

    def names(self, crops: list[str]) -> str:
        return ", ".join(self.t(f"crops.{c}") for c in crops)

    def bags(self, products: dict | None) -> str:
        return ", ".join(f'{self.t(f"farm.products.{k}")} {num(v["kg"])} {self.t("farm.kg")} ({self.t("farm.bags", n=num(v["bags"]))})' for k, v in (products or {}).items() if v["kg"] > 0)

    def pdf(self) -> bytes:
        for part in (self.farm, self.choice, self.seven_days, self.season, self.water, self.feed, self.money, self.machines, self.risk, self.next, self.sources):
            part()
        title = f'{self.o("title")}: {self.o("subtitle", crop=self.crop, season=self.t("seasons." + self.b["season"]), district=self.district)}'
        return self.book.pdf(self.cover, self.foot, title, self.w.lang)

    # Cover and page frame

    def foot(self, n: int, of: int) -> list:
        line = svg(WIDE, 0.7, "", LINE)
        text = self.o("footer", date=self.w.full(self.today))
        return [(f'<p class="s m">{self.o("title")}: {self.crop}, {self.district}</p>', LEFT, 24, WIDE), (line, LEFT, 40, WIDE), (line, LEFT, H - 40, WIDE),
                (row([text, self.o("pageOf", n=n, of=of)], [78, 22], "s m", (1,)), LEFT - 6, H - 37, WIDE + 12)]

    def cover(self, at: dict[str, int]) -> list:
        o, t, r = self.o, self.t, self.r
        band = 232
        leaf = ('<g transform="translate(34 26) scale(1.5)" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
                '<path d="M12 20V10"/><path d="M12 14c-3-1-5-3.5-5-6 2.5.2 4.2 1.6 5 3.2C13 9.6 14.6 8.2 17 8c0 2.5-2 5-5 6z"/></g>')
        out = [(svg(W, band, rect(0, 0, W, band, DEEP) + rect(0, band - 6, W, 6, SUN) + leaf, sharp=2), 0, 0, W), ('<p class="white big">' + BRAND[self.w.lang] + '</p>', 78, 33, 300)]
        sub = o("subtitle", crop=self.crop, season=t(f"seasons.{self.b['season']}"), district=self.district)
        out += [(f'<p class="white h1">{o("title")}</p>', LEFT, 88, WIDE), (f'<p class="white big">{sub}</p>', LEFT, 134, WIDE)]
        who = escape(self.who.get("name") or "")
        home = ", ".join(escape(self.who[k]) for k in ("village", "taluka") if self.who.get(k))
        lines = [o("for", name=self.who["name"]) + (f", {home}" if home else "")] if who else [home] if home else []
        lines.append(o("made", date=self.w.full(self.today)))
        out.append((f'<p class="white">{"<br/>".join(lines)}</p>', LEFT, 166, WIDE))

        i, left = r["income"], (self.road or {}).get("water") and self.road["water"]["left"]
        facts = [(o("big.harvest"), f'{t("results.range", low=self.amount(r["quintals"]["low"]), high=self.amount(r["quintals"]["high"]))} {self.sold}')]
        facts.append((o("big.left" if i and i["net"] else "big.sales"), rupees((i["net"] or i["gross"])["mid"]) if i else o("big.none")))
        if self.road:
            facts.append((o("big.span"), f'{self.w.day(self.road["sowing"])} – {self.w.full(self.road["harvest"])}'))
            if self.road["irrigated"] and left:
                facts.append((o("big.water"), o("big.litres", l=num(left["litres"])) if left["count"] else o("big.enough")))
        y = band + 22
        for k, v in facts:
            out.append((f'<p class="m">{k}</p><p class="big">{v}</p>', LEFT, y, 236))
            y += 50
        shape, h = district_map(self.b["district"], self.place, 252)
        out += [(shape, W - LEFT - 252, band + 24, 252), (f'<p class="s m">{o("mapNote")}</p>', W - LEFT - 252, band + 30 + h, 252)]
        y = max(y + 8, band + 62 + h)
        out.append((f'<h3>{o("contents")}</h3>', LEFT, y, WIDE))
        y += 20
        cells = [(title, str(page)) for title, page in at.items()] + [("", "")]
        half = len(cells) // 2
        for n in range(half):
            (a, p), (b, q) = cells[n], cells[n + half]
            out.append((row([a, p, "", b, q], [40, 7, 6, 40, 7], "line" if b else "plain", (1, 4)), LEFT, y + n * 23, WIDE))
        out.append((row([o("promise")], [1], "note"), LEFT, H - 66, WIDE))
        return out

    # The parts

    def farm(self):
        o, t, b, w, book = self.o, self.t, self.b, self.w, self.book
        corners, about = b.get("corners") or [], self.g["land"]
        book.part(o("part.farm"), new=True)
        you = self.kind("you")
        rows = [[o(f"f.{k}"), escape(self.who[k]), you] for k in ("name", "village", "taluka") if self.who.get(k)]
        rows += [[o("f.district"), self.district, you], [o("f.acres"), o("f.acresV", n=self.acres), you], [o("f.crop"), f'{self.crop}, {t("seasons." + b["season"])}', you]]
        if self.road:
            rows.append([o("f.sowing"), o("f.sowingNone", date=w.full(self.road["sowing"])) if self.road["assumed_sowing"] else w.full(self.road["sowing"]), self.kind("estimate" if self.road["assumed_sowing"] else "you")])
        rows.append([o("f.water"), f'{t("waters." + b["water"])} ({t("waters." + b["water"] + "Note")})', you])
        if self.road and b["water"] != "rainfed":
            rows.append([o("f.method"), f'{t("road.methods." + b["method"])} ({t("road.methods." + b["method"] + "Note")})', you])
        if self.road:
            rows.append([o("f.soil"), f'{t("road.soils." + b["soil_type"])} ({t("road.soils." + b["soil_type"] + "Note")})', you])
        s = b["soil"]
        card = [f"pH {num(s['ph'])}"] if s.get("ph") else []
        card += [f'{t("soil." + k.upper())} {num(s[k])} {t("units.kgHa")} ({t("soil." + self.r["fertiliser"]["ratings"][k])})' for k in "npk" if s.get(k)]
        rows.append([o("f.card"), ", ".join(card) if card else o("f.cardNone"), you if card else self.kind("none")])
        if corners:
            rows.append([o("f.place"), o("f.placeV", lat=f"{sum(c[0] for c in corners) / len(corners):.4f}°", lon=f"{sum(c[1] for c in corners) / len(corners):.4f}°"), you])
            measured, none = self.kind("measured"), self.kind("none")
            slope, water, rain = (about or {}).get("slope"), (about or {}).get("water"), (about or {}).get("rain")
            cite = lambda k: self.src(about["sources"][k])
            far = lambda m: t("land.km", n=num(whole(m / 100) / 10)) if m >= 1000 else t("land.m", n=m)
            if slope:
                text = t(f"land.slope.{slope['class']}", pct=num(slope["pct"])) + (" " + t("land.falls", to=t(f"land.dir.{slope['falls']}")) if slope["falls"] else "") + " " + t(f"land.slopeDo.{slope['class']}")
                rows.append([o("f.slope"), text + cite("land_dem"), measured])
            if rain:
                d, x = rain["driest"], rain["wettest"]
                rows.append([o("f.rain"), o("f.rainV", mm=num(rain["usual"]), dry=num(d["mm"]), dryYear=d["year"], wet=num(x["mm"]), wetYear=x["year"], years=rain["years"]) + cite("land_rain"), measured])
                rows.append([o("f.spell"), t("land.spells" if rain["spells"] else "land.noSpells", n=rain["spells"], of=rain["years"], days=rain["spell_days"]), measured])
            if water:
                text = t("land.waterAll", far=far(water["all_year"]["m"]), to=t(f"land.dir.{water['all_year']['to']}")) if water["all_year"] else t("land.waterNoAll" if water["some"] else "land.waterNone", far=far(water["within_m"]))
                if water["some"] and (not water["all_year"] or water["some"]["m"] < water["all_year"]["m"]):
                    text += " " + t("land.waterSome", far=far(water["some"]["m"]), to=t(f"land.dir.{water['some']['to']}"))
                rows.append([o("f.river"), text + cite("land_water"), measured])
            rows += [[o(f"f.{k}"), o("f.unread"), none] for k, v in (("slope", slope), ("rain", rain), ("river", water)) if not v]
        book.table(None, [[f'<span class="m">{a}</span>', v, k] for a, v, k in rows], [23, 60, 17])
        if not corners:
            book.note(o("noField"))
            return
        shape, h, sides = field_shape(corners, 150)
        text = f'<p>{o("shapeNote")}</p>'
        if len(sides) <= 8:
            text += f'<p class="m">{o("f.sides")}: {", ".join(t("land.m", n=n) for n in sides)}</p>'
        book.put(row([shape, text], [34, 66], "plain"), gap=10)
        self.past()

    def past(self):
        """What stood here, if the page has already read it."""
        o, t, book, p = self.o, self.t, self.book, self.g["past"]
        if not p or not p["rows"]:
            return
        book.h3(o("pastTitle"))
        if p["finding"]:
            book.p(f'<b>{t("land.find." + p["finding"] + ".say")}</b> {t("land.find." + p["finding"] + ".do")} {self.kind("measured")}', keep=True)
        seen = [r["year"] for r in p["rows"]]
        years = list(range(min(seen), max(seen) + 1))
        color = {"green": GREEN, "thin": "#a9cdb1", "bare": "#d9c49a"}
        box = lambda c: svg(13, 13, rect(0, 2, 11, 11, c, 2) if c else f'<rect x="0.5" y="2.5" width="10" height="10" rx="2" fill="none" stroke="{LINE}"/>')
        rows = []
        for s in ("summer", "monsoon", "winter"):
            states = {r["year"]: r["state"] for r in p["rows"] if r["season"] == s}
            rows.append([t(f"land.season.{s}"), *(box(color.get(states.get(y))) for y in years)])
        book.table(["", *map(str, years)], rows, [20, *[80 / len(years)] * len(years)])
        book.put(row([x for k in ("green", "thin", "bare", "none") for x in (box(color.get(k)), t(f"land.state.{k}"))], [4, 21] * 4, "plain"), gap=2)
        book.p(t("land.pastLimit"), "m s")

    def choice(self):
        o, t, book, cs = self.o, self.t, self.book, self.g["choices"]
        n = next((i for i, c in enumerate(cs, 1) if c["crop"] == self.b["crop"]), None)
        if n is None:
            return
        book.part(o("part.crop"))
        book.p(f'<b>{self.rank(n)}</b> {self.kind("estimate")}', keep=True)
        if self.r["ph_check"]:
            book.p(t(f"why.ph.{self.r['ph_check']}") + ".")
        if self.r["standing"]:
            book.p(t("why.standing") + ".")
        shown = [(i, c) for i, c in enumerate(cs, 1) if i <= TOP_CROPS or i == n]
        rows = []
        for i, c in shown:
            kg = c["yield"] * farm.SOLD.get(c["crop"], 1.0)
            heavy = c["yield"] >= 8000  # as on the district page
            v = kg / 247.105 / (10 if heavy else 1)
            cells = [f"{i}. {t('crops.' + c['crop'])}", t(f"fit.{c['fit']}"), f'{num(whole(v) if v >= 20 else v)} {t("farm.unit." + ("t" if heavy else "q"))}',
                     o("steadyV", n=c["good_years"], of=c["years_10"]) if c["tier"] == "field" and not c["standing"] and c["years_10"] else "–", rupees(c["value_per_acre"]) if c["value_per_acre"] else f'<span class="m s">{o("noValue")}</span>']
            rows.append(("on" if i == n else "line", cells))
        book.table([o(f"h.{k}") for k in ("crop", "fit", "yield", "steady", "value")], rows, [25, 17, 20, 15, 23], (2, 3, 4))
        book.p(f'{o("rankHow")} {o("valueNote")}', "m s")

    def rank(self, n: int) -> str:
        of = len(self.g["choices"])
        return self.o("rank", crop=self.crop, n=n, of=of) if of > 1 else self.o("rankOnly", crop=self.crop)

    def seven_days(self):
        o, t, w, book, sky = self.o, self.t, self.w, self.book, self.g["weather"]
        book.part(o("part.week"))
        if not sky or not sky["days"]:
            book.p(o("noWeather"), "m")
            return
        open_meteo = {"title": "Weather forecast and historical weather", "publisher": "Open-Meteo.com (CC BY 4.0)", "url": "https://open-meteo.com/"}
        book.p(f'{o("weatherOld", date=w.full(self.today))} {self.kind("forecast")}{self.src(open_meteo)}', keep=True)
        book.table([o(f"h.{k}") for k in ("day", "rain", "heat", "spray")],
                   [[f'<b>{w.week(d["date"])}</b> {w.day(d["date"])}', str(whole(d["rain"])), f'{whole(d["max"])}° / {whole(d["min"])}°', t("farm.sprayYes" if d["spray"] else "farm.sprayNo")] for d in sky["days"]], [28, 20, 26, 26], (1, 2))
        for a in sky["alerts"]:
            book.note(t(f"farm.alerts.{a['key']}", date=w.day(a["date"]) if a["date"] else "", v=a["value"]))
        x = sky["rain"]
        if x:
            text = t("farm.rainSown" if x["since_sowing"] else "farm.rainMonth", mm=x["mm"], normal=x["normal_mm"], years=x["years"])
            if x["pct"] is not None:
                text += " " + t("farm.rainLess" if x["pct"] <= -20 else "farm.rainMore" if x["pct"] >= 20 else "farm.rainUsual", pct=abs(x["pct"]))
            book.p(f'{text} {self.kind("measured")}')
        book.p(t("farm.sprayNote"), "m s")

    def job(self, j: dict) -> str:
        t, w = self.t, self.w
        kg = lambda v: num(whole(v) if v >= 10 else v)
        out = [f'<b>{t("road.jobs." + ("treatPulse" if j["kind"] == "treat" and j.get("legume") else j["kind"]), n=j.get("round", ""))}</b>']
        if j["state"] in ("late", "missed"):
            out[0] += f' <span class="late s">{t("road.state." + j["state"])}</span>'
        if j["kind"] == "seed" and j.get("kg"):
            a, z = map(kg, j["kg"])
            out.append(t("road.seedKg", kg=a if a == z else f"{a}–{z}"))
        if j.get("spacing"):
            out.append(t("road.spacing", cm=j["spacing"]))
        if j.get("stage"):
            out.append(t(f"farm.stages.{j['stage']}"))
        dap, plain = self.bags(j.get("with_dap")), self.bags(j.get("plain"))
        if dap:
            out.append(dap if dap == plain else f'{t("farm.withDap")}: {dap}')
        if plain and dap != plain:
            out.append(f'{t("farm.noDap")}: {plain}')
        if j["state"] == "late":
            out.append(t("road.lateHelp", date=w.day(j["dates"][1])))
        if j["state"] == "missed":
            out.append(t("road.missedHelp"))
        return out[0] + "".join(f'<br/><span class="s">{x}</span>' for x in out[1:])

    def season(self):
        o, t, w, book, road, c = self.o, self.t, self.w, self.book, self.road, self.r["calendar"]
        book.part(o("part.road"))
        if not road:
            book.p(o("roadFailed" if self.g["road_ok"] else "roadNone"))
            return
        days = t("farm.dayBefore" if road["state"] == "before" else "road.over" if road["state"] == "over" else "farm.dayN", n=abs(road["day"]))
        book.p(f'<b>{t("road.span", a=w.full(road["sowing"]), b=w.full(road["harvest"]), n=road["days"])}</b> {days} {self.kind("estimate")}{self.src(c["source"], (self.r["fertiliser"]["dose"] or {}).get("source"))}')
        if c["window"]:
            book.p(" ".join(x for x in (t("farm.window", a=w.month_day(c["window"][0]), b=w.month_day(c["window"][1])), t("farm.lateLimit", d=w.month_day(c["late"])) if c["late"] else "", t(f"farm.timing.{c['timing']}") if c["timing"] else "") if x) + " " + self.kind("official"))
        if road["assumed_sowing"]:
            book.note(o("roadAssumed", date=w.full(road["sowing"])))
        # The stages as one bar.
        total = sum(s["days"] for s in road["stages"])
        tone, x, bar = ("#a9cdb1", LEAF, GREEN, SUN), 0.0, ""
        for s, fill in zip(road["stages"], tone):
            bar += rect(x, 0, WIDE * s["days"] / total - 2, 12, fill, 2)
            x += WIDE * s["days"] / total
        if road["state"] == "growing":
            bar += rect(WIDE * road["day"] / total - 1.5, 0, 3, 18, RED)
        book.put(svg(WIDE, 18, bar), gap=10, keep=True)
        share = [max(s["days"] / total, 0.17) for s in road["stages"]]
        book.put(row([f'<b>{t("road.stage." + s["key"])}</b><br/><span class="m s">{w.day(s["from"])} – {w.day(s["to"])}</span>' for s in road["stages"]], share, "plain"), gap=-4)

        before = [j for j in road["before"] if j["state"] != "done"] if road["state"] == "before" else []
        weeks = [x for x in road["weeks"] if x["state"] != "past"]
        if len(weeks) < len(road["weeks"]):
            book.p(o("roadPast"), "m s")
        tick = svg(11, 13, f'<rect x="0.5" y="2.5" width="9.5" height="9.5" rx="2" fill="none" stroke="{LEAF}"/>')
        rows = [[f'<b>{t("road.stage.before")}</b><br/><span class="m s">{w.day(j["dates"][0])} – {w.day(j["dates"][1])}</span>' if not i else "", self.job(j), "", tick] for i, j in enumerate(before)]
        for x in self.joined(weeks):
            if x.get("quiet"):
                a, z = x["quiet"][0], x["quiet"][-1]
                many = a is not z
                when = t("road.week", n=f"{a['n']}–{z['n']}" if many else a["n"])
                rows.append([f'<b>{when}</b><br/><span class="m s">{w.day(a["from"])} – {w.day(z["to"])}</span>', f'<span class="m">{o("quiet") if many else t("road.nothing")}</span>', "", ""])
                continue
            jobs = [j for j in x["jobs"] if (j["kind"] != "water" or not x["waterings"]) and j["state"] != "done"]
            work = "<br/>".join(map(self.job, jobs)) or (f'<b>{o("giveWater")}</b>' if x["waterings"] else f'<span class="m">{t("road.nothing")}</span>')
            if (x.get("dry_years") or 0) >= 4 and x["stage"] != "ripening":
                work += f'<br/><span class="late s">{t("road.dryWeek", n=x["dry_years"], of=road["water"]["years"])}</span>'
            drops = "<br/>".join(f'<span class="w">{o("waterOn" if d["forecast"] else "waterAbout", date=w.day(d["date"]), l=num(d["litres"]))}</span>' for d in x["waterings"])
            when = f'<b>{t("road.week", n=x["n"])}</b><br/><span class="m s">{w.day(x["from"])} – {w.day(x["to"])}</span>'
            rows.append(("on" if x["state"] == "now" else "line", [when, work, drops, tick if jobs or drops else ""]))
        if rows:
            book.table([o(f"h.{k}") for k in ("week", "work", "water", "done")], rows, [17, 50, 24, 9])
        book.p(o("dates"), "m s")

    @staticmethod
    def joined(weeks: list[dict]) -> list[dict]:
        """Weeks in a row without anything to do become one."""
        out: list[dict] = []
        for x in weeks:
            if x["state"] == "now" or x["waterings"] or any(j["state"] != "done" for j in x["jobs"]) or ((x.get("dry_years") or 0) >= 4 and x["stage"] != "ripening"):
                out.append(x)
            elif out and out[-1].get("quiet"):
                out[-1]["quiet"].append(x)
            else:
                out.append({"quiet": [x]})
        return out

    def water(self):
        o, t, w, book, road = self.o, self.t, self.w, self.book, self.road
        if not road:
            return
        book.part(o("part.water"))
        if road["ponded"]:
            book.p(t("road.ponded"))
            return
        x = road["water"]
        if not x:
            book.p(t("road.noWeather"))
            return
        n, left, cite = x["now"], x["left"], self.src(*[s for s in road["sources"] if "fao.org" in s["url"]])
        if n:
            state = n["state"]
            text = f'<b>{t("road.now.title")}: {t("road.now." + state + ("" if road["irrigated"] or state == "late" else "Rain"))}.</b> {t("road.now.missing", mm=num(n["used"]), easy=num(n["easy"]))}'
            if n["litres"] is not None and state in ("soon", "dry"):
                text += " " + t("road.now.litres", l=num(n["litres"]))
            text += " " + (o("waterAssumed") if n["basis"] == "assumed" else t(f"road.now.{n['basis']}"))
            book.put(row([text], [1], "card"), gap=7)
        if not road["irrigated"]:
            book.p(o("rainOnly"))
        elif left["count"]:
            text = t("road.total", n=left["count"], l=num(left["litres"]), acre=num(whole(left["litres"] / self.b["acres"] / 1000) * 1000))
            if left["wet_litres"] < left["dry_litres"]:
                text += " " + t("road.totalRange", a=num(left["wet_litres"]), b=num(left["dry_litres"]))
            book.p(f'<b>{t("road.totalSeason" if road["state"] == "before" else "road.totalLeft")}.</b> {text} {self.kind("estimate")}{cite}')
            book.p(t("road.totalNote", method=t(f"road.methods.{road['method']}")) + (" " + t("road.drip") if road["method"] == "drip" else ""), "m")
        elif not n or n["state"] != "late":
            book.p(t("road.noWater") + f' {self.kind("estimate")}{cite}')
        if x["dry"]:
            book.note(t("road.dryTime", a=w.day(x["dry"][0]), b=w.day(x["dry"][1])))
        if road["few"]:
            book.p(t("road.few") + " " + self.kind("official"), keep=True)
            book.bullets([t("road.fewRow", n=k, days=", ".join(f"{a}–{b}" for a, b in v)) for k, v in road["few"].items()])
        weeks = [k for k in road["weeks"] if k.get("need") is not None]
        if weeks:
            book.put(f'<h3>{o("chartTitle")}</h3>', gap=12, keep=True)
            key = lambda c: svg(11, 12, rect(0, 2, 10, 10, c, 2))
            book.put(row([key(LEAF), o("chartNeed"), key(WATER), o("chartRain")], [4, 24, 4, 68], "plain"), gap=2, keep=True)
            book.put(self.weeks_chart(weeks), gap=4, keep=True)
            book.p(o("chartAxis"), "m s c", gap=0)
        book.p(t("road.notes.balance") + " " + t("road.notes.soil", soil=t(f"road.soils.{road['soil_type']}")) + " " + t("road.notes.ahead", n=x["years"], year=x["typical_year"]), "m s")

    @staticmethod
    def weeks_chart(weeks: list[dict]) -> str:
        h, base, x0 = 130, 112, 26
        top = max(1, *(max(k["need"], k.get("rain") or 0) for k in weeks))
        step = next(s for s in (10, 20, 25, 50, 100, 200, 500) if top / s <= 5)
        top = step * -(-top // step)
        y = lambda v: base - (base - 8) * v / top
        label = lambda a, b, s, end="middle": f'<text x="{a:.1f}" y="{b:.1f}" font-size="7.5" font-family="Helvetica" text-anchor="{end}" fill="{MUTED}">{s}</text>'
        body = "".join(rect(x0, y(v), WIDE - x0, 0.5, LINE) + label(x0 - 4, y(v) + 2.5, v, "end") for v in range(0, int(top) + 1, step))
        each = (WIDE - x0) / len(weeks)
        bar = min(each * 0.38, 11)
        for i, k in enumerate(weeks):
            mid = x0 + each * (i + 0.5)
            body += rect(mid - bar - 0.5, y(k["need"]), bar, base - y(k["need"]), LEAF, 1) + rect(mid + 0.5, y(k.get("rain") or 0), bar, base - y(k.get("rain") or 0), WATER, 1)
            if len(weeks) <= 26 or k["n"] % 4 == 0:
                body += label(mid, base + 11, k["n"])
        return svg(WIDE, h, body)

    def feed(self):
        o, t, book, f = self.o, self.t, self.book, self.r["fertiliser"]
        book.part(o("part.feed"))
        if not f["dose"]:
            book.p(t("farm.noDose"))
        else:
            d = f["dose"]
            span = lambda v: num(v[0]) if v[0] == v[1] else f"{num(v[0])}–{num(v[1])}"
            book.p(f'{t("farm.doseTested", acres=self.acres) if f["tested"] else o("doseGeneral", acres=self.acres)} {self.kind("official")}{self.src(d["source"])}')
            if not d["own_region"]:
                book.note(t("farm.otherRegion", **{"from": t(f"farm.regions.{d['region']}")}))
            both = list(dict.fromkeys([*f["with_dap"], *f["plain"]]))
            cell = lambda p, k: o("bagsV", kg=num(p[k]["kg"]), bags=t("farm.bags", n=num(p[k]["bags"]))) if p.get(k) and p[k]["kg"] > 0 else "–"
            book.table([o("h.product"), t("farm.withDap"), t("farm.noDap")], [[t(f"farm.products.{k}"), cell(f["with_dap"], k), cell(f["plain"], k)] for k in both], [34, 33, 33], (1, 2))
            text = t("farm.doseHa", **{k: span(d["adjusted"][k]) for k in "npk"})
            if f["tested"]:
                text += " " + t("farm.doseRule", **{k: span(d["general"][k]) for k in "npk"})
            book.p(text + (" " + (o("feedWhen") if d["split"] else t("road.jobs.feed_total")) if self.road else ""), "m s")
        book.note(t("farm.cardFirst"))

    def money(self):
        o, t, book, r, i, plan = self.o, self.t, self.book, self.r, self.r["income"], self.plan
        y, kinds = r["yield"], ("low", "mid", "high")
        book.part(o("part.money"))
        big = f'{t("results.range", low=self.amount(r["quintals"]["low"]), high=self.amount(r["quintals"]["high"]))} {self.sold}'
        size = t("farm.perAcreYield" if r["tier"] == "field" else "farm.perAcreState", v=self.per_acre(y["mid"]), d=self.per_acre(r["district_yield"]["yield"]), unit=self.unit)
        book.put(row([f'<span class="m">{t("farm.expect", acres=self.acres)}</span><br/><span class="big">{big}</span><br/>{size} {self.kind("estimate")}'], [1], "card"), gap=7)
        if y["n"]:
            book.p(t("farm.movedUp" if y["pct"] > 0 else "farm.movedDown" if y["pct"] < 0 else "farm.movedNone", pct=abs(y["pct"])) + " " + t("farm.movedWhy"))
        else:
            book.p(o("yieldDistrict" if r["tier"] == "field" else "yieldState"))
        if not i:
            book.p(o("noPrice"))
        else:
            row_ = lambda name, v, cls="line": (cls, [name, *(f'<span class="loss">{rupees(v[k])}</span>' if v[k] < 0 else rupees(v[k]) for k in kinds)])
            gov = i["at_official"]
            rows = [row_(t("farm.salesOwn" if gov else "farm.sales"), i["gross"])]
            if gov:
                rows.append(row_(t("farm.salesGov"), gov["gross"]))
            if i["net"]:
                rows += [row_(t("farm.costs"), dict.fromkeys(kinds, i["cost"])), row_(t("farm.leftOwn" if gov else "farm.left"), i["net"], "sum")]
            if gov and gov["net"]:
                rows.append(row_(t("farm.leftGov"), gov["net"]))
            book.table(["", *(t(f"farm.{k}") for k in kinds)], rows, [40, 20, 20, 20], (1, 2, 3))
            p, off = i["price"] * self.per, r["official_price"]
            text = t("farm.atOwn" if i["own_price"] else f"farm.atOfficial.{off['kind']}", price=rupees(p), unit=t(f"farm.unitShort.{self.unit_key}"), year=(off or {}).get("year"))
            if i["break_even_quintals"] is not None:
                text += " " + t("farm.breakEven", v=self.amount(i["break_even_quintals"]), unit=self.unit)
            book.p(f'{text} {self.kind("you" if i["own_price"] else "official")}{self.src(off["source"] if off and (gov or not i["own_price"]) else None)}')
            if gov:
                book.p(t("farm.priceAbove" if gov["pct"] > 0 else "farm.priceBelow" if gov["pct"] < 0 else "farm.priceSame", pct=abs(gov["pct"]), price=rupees(off["rs"] * self.per), year=off["year"]))
            if not i["own_price"]:
                book.note(t(f"farm.priceWarn.{off['kind']}"))
            if not i["net"]:
                book.note(o("noCost"))
        self.costs()
        self.target()

    def costs(self):
        o, t, book, g = self.o, self.t, self.book, self.plan["guide"]
        mine = {k: v for k, v in (self.b.get("sheet") or {}).items() if v}
        typed = self.b.get("cost_per_acre")
        if not g and not mine:
            if typed is not None:
                book.h3(o("costTitle"))
                book.p(o("costOne", v=rupees(typed)) + " " + self.kind("you"))
            return
        book.h3(o("costTitle"))
        total = sum(mine.values())
        rows = [[t(f"cash.item.{k}"), rupees(mine[k]) if k in mine else "", *([rupees(g["items"][k]) if g["items"].get(k) else "–"] if g else [])] for k in ITEMS]
        rows.append(("sum", [t("cash.total"), rupees(total) if mine else "", *([rupees(sum(g["items"].get(k) or 0 for k in ITEMS))] if g else [])]))
        book.table([t("cash.itemHead"), o("costMine"), *([t("cash.survey", year=g["year"])] if g else [])], rows, [50, 25, 25] if g else [70, 30], (1, 2))
        if typed is not None and abs(typed - total) >= 1:
            book.p(o("costOne", v=rupees(typed)) + " " + self.kind("you"))
        elif not mine:
            book.p(o("costBlank"))
        if g:
            book.p(f'{t("cash.surveyText", farms=g["farms"], year=g["year"])} {t("cash.surveyYield", theirs=self.amount(g["quintals"]), mine=self.amount(self.plan["usual_acre"]), unit=self.unit)}{self.src(g["source"])}', "m s")

    def target(self):
        o, t, book, x = self.o, self.t, self.book, self.plan["target"]
        if not x:
            return
        book.h3(o("targetTitle", want=rupees(x["want"])))
        book.p(f'<b>{t("cash.met" if x["met"] else "cash.notMet", now=rupees(x["now"]), acres=self.acres, want=rupees(x["want"]))}</b> {self.kind("estimate")}', keep=not x["met"])
        if not x["met"]:
            rows = [[t("cash.lever.harvest"), t("cash.needHarvest", need=self.amount(x["quintals_acre"]), usual=self.amount(x["usual_acre"]), unit=self.unit, pct=x["more_pct"])],
                    [t("cash.lever.land"), t("cash.needLandNever") if x["acres"] is None else t("cash.needLand", n=num(x["acres"]), acres=self.acres)],
                    [t("cash.lever.price"), t("cash.needPrice", need=rupees(x["price"] * self.per), now=rupees(x["price_now"] * self.per), unit=t(f"farm.unitShort.{self.unit_key}"))]]
            if x["with_cost"]:
                rows.append([t("cash.lever.cost"), t("cash.needCostNever") if x["cost_acre"] is None else t("cash.needCost", need=rupees(x["cost_acre"]))])
            book.table(None, rows, [20, 80])
        if x["reached"] is not None:
            reach = "most" if x["reached"] * 2 >= x["years"] else "few" if x["reached"] else "none"
            book.p(t(f"cash.reach.{reach}", n=x["reached"], of=x["years"]) + " " + t("cash.reachNote"))

    def machines(self):
        o, t, book, plan, x = self.o, self.t, self.book, self.plan, self.plan["machine"]
        book.part(o("part.machine"))
        cite = self.src(*plan["machine_sources"][:2])
        book.table(None, [[f'<b>{t("cash.level." + k)}</b>', t(f"cash.levelText.{k}") + (cite if k == "own" else "")] for k in ("rent", "share", "own")], [28, 72])
        if plan["guide"] and plan["guide"]["items"]["machine"] > 0:
            book.p(t("cash.machineSurvey", v=rupees(plan["guide"]["items"]["machine"]), year=plan["guide"]["year"]) + self.src(plan["guide"]["source"]))
        book.note(t("cash.beforeBuy"))
        if not x:
            book.p(o("machineText"), "m s")
            return
        book.h3(o("machineMine"))
        text = t("cash.evenNever") if x["even_acres"] is None else t("cash.even", n=num(whole(x["even_acres"])))
        if x["farms"] is not None:
            text += " " + t("cash.share", n=x["farms"])
        book.p(f'<b>{t("cash.better." + x["better"], own=rupees(x["own"]), rent=rupees(x["rent"]))}</b> {text} {self.kind("estimate")}', keep=True)
        rows = [[t(f"cash.part.{k}", n=x["life"] if k == "wear" else num(x["interest_pct"])), rupees(x["fixed"][k])] for k in ("wear", "interest", "keep", "repair")]
        book.table([t("cash.year"), ""], [*rows, [t("cash.part.run"), rupees(x["run"])], ("sum", [t("cash.total"), rupees(x["own"])])], [70, 30], (1,))
        book.p(t("cash.calcHow") + self.src(plan["machine_sources"][2]), "m s")

    def risk(self):
        o, t, book, plan, r = self.o, self.t, self.book, self.plan, self.r
        cases, past, s = plan["cases"], plan["seasons"], plan["steps"]
        any_ = len(cases) > 1
        book.part(o("part.risk"))
        if any_:
            book.p(f'{t("cash.riskText", acres=self.acres, district=self.district)} {self.kind("estimate")}{self.src(plan["weather_source"] if past else None)}', keep=True)
        if not past:
            book.p(t("cash.riskNone"), "m")
        if any_:
            kind = "net" if cases[0]["net"] is not None else "gross"
            top = max(1, *(abs(c[kind] or 0) for c in cases))
            rows = []
            for c in cases:
                cells = [t(f"cash.case.{c['kind']}", pct=plan["fall_pct"]), self.amount(c["quintals"])]
                if plan["price"]:
                    v = c[kind]
                    cells += [f'<span class="loss">{rupees(v)}</span>' if v < 0 else rupees(v), svg(130, 10, rect(0, 2, 130 * abs(v) / top, 8, RED if v < 0 else GREEN, 1.5), SOFT if c["kind"] == "usual" else "#ffffff")]
                rows.append(("on" if c["kind"] == "usual" else "line", cells))
            book.table([t("cash.caseHead"), t("cash.harvestHead", unit=self.unit), *([t(f"cash.moneyHead.{kind}"), ""] if plan["price"] else [])], rows, [33, 19, 20, 28] if plan["price"] else [70, 30], (1, 2))
            if plan["price"] and any(c["net"] is not None and c["net"] < 0 for c in cases):
                book.note(t("cash.loss"))
            elif plan["price"] and kind == "gross":
                book.note(o("noCost"))
            if past and plan["mostly_rain"]:
                book.p(t("cash.mostlyRain"))
            small = [t("cash.asUsual")] if past and any(k["pct"] >= 0 for k in past["kinds"].values()) else []
            small += [t("cash.badNote", bad=plan["bad_years"], years=plan["years"])] if plan["years"] else []
            small += [t("cash.fallNote")] if any(c["kind"] == "price" for c in cases) else []
            if small:
                book.p(" ".join(small), "m s")
            book.note(t("cash.riskCaution"))

        book.h3(t("cash.todoTitle"))
        cite = self.src(s["source"])
        dry, steps = s["dry"], lambda ks: [t(f"cash.step.{k}") for k in ks]
        todo = {"dry": [], "late": [], "wet": steps(s["wet"]["steps"]) + ([t("cash.feedAgain")] if s["wet"]["feed"] else []), "heat": steps((s["heat"] or {}).get("steps", []))}
        if dry:
            todo["dry"] = steps(dry["steps"]) + ([t("cash.resow", pct=dry["resow"])] if dry["resow"] else []) + ([t("cash.fodder")] if dry["fodder"] else [])
            if dry["then"]:
                todo["dry"].append(t("cash.then" if r["season"] == "Kharif" else "cash.instead", list=self.names(dry["then"])))
        if not todo["dry"]:
            todo["dry"] = [t("cash.noDry")]
        if not todo["heat"]:
            todo["heat"] = [t("cash.noHeatRain" if r["water"] == "rainfed" else "cash.noHeat")]
        if s["late"]:
            about = "konkan" if s["region"] == "konkan" else "main"
            for x in s["late"]["weeks"]:
                do = ("keepOr" if x.get("or") else "early" if x.get("early") else "keep") if x["do"] == "keep" else x["do"]
                todo["late"].append(f'{t("cash.weeks", n=x["weeks"])} ({t("cash.about." + about + ".w" + str(x["weeks"]))}): {t(f"cash.do.{do}", crop=self.crop, list=self.names(x.get("with") or x.get("to") or x.get("or") or []))}')
            if s["late"]["rare"]:
                todo["late"].append(t("cash.rare"))
        elif r["season"] == "Kharif":
            todo["late"] = [t("cash.noLate", crop=self.crop)]
        rows = []
        for k in ("dry", "late", "wet", "heat"):
            if not todo[k]:
                continue
            x = past and past["kinds"].get(k)
            name = f'<b>{t("cash.case." + k)}</b>' + (f'<br/><span class="m s">{t("cash.less", pct=-x["pct"]) if x["pct"] < 0 else t("cash.noless")}</span>' if x else "")
            rows.append([name, "<br/>".join(("• " if len(todo[k]) > 1 else "") + v for v in todo[k]) + (cite if s.get(k) else "")])
        if plan["price"]:
            rows.append([f'<b>{t("cash.canePrice") if self.cane else t("cash.case.price", pct=plan["fall_pct"])}</b>',
                         t("cash.caneText") if self.cane else t("cash.priceSteps.check") + (" " + t("cash.priceSteps.gov") if (r["official_price"] or {}).get("kind") == "msp" else "")])
        book.table(None, rows, [24, 76], split=True)
        book.p(t("cash.planFrom", district=t(f"districts.{s['district']}")), "m s")
        book.h3(t("cash.coverTitle"))
        book.bullets([self.insure(), *([o("spread")] if self.b["crop"] not in SOWN_ONCE else [])])

    def insure(self) -> str:
        return self.t("cash.insure", pct=5 if self.b["crop"] in CASH else 1.5 if self.b["season"] == "Rabi" else 2)

    def short(self) -> list[str]:
        """The decision in a few lines."""
        o, r, i, plan, road = self.o, self.r, self.r["income"], self.plan, self.road
        out = []
        cs = self.g["choices"]
        n = next((k for k, c in enumerate(cs, 1) if c["crop"] == self.b["crop"]), None)
        if n:
            out.append(self.rank(n))
        bad = next((c for c in plan["cases"] if c["kind"] == "bad"), None)
        if i and i["net"]:
            v = i["net"]["mid"]
            out.append(o("short.net" if v >= 0 else "short.netLoss", v=rupees(abs(v))))
            if bad:
                out.append(o("short.bad" if bad["net"] >= 0 else "short.badLoss", v=rupees(abs(bad["net"]))))
        elif i:
            out.append(o("short.gross", v=rupees(i["gross"]["mid"])))
            if bad:
                out.append(o("short.badGross", v=rupees(bad["gross"])))
        if road and road["water"] and road["irrigated"] and road["state"] != "over":
            left = road["water"]["left"]
            if left["count"]:
                out.append(o("short.water", l=num(left["litres"])))
            elif road["state"] == "before":
                out.append(o("short.rain"))
        x = plan["target"]
        if x and not x["met"] and x["reached"] == 0:
            out.append(o("short.target", want=rupees(x["want"])))
        return out

    def steps(self) -> list[tuple[str, str]]:
        """Five things to do, the dated ones first. The rest only where it applies to this farm."""
        o, t, w, road, b = self.o, self.t, self.w, self.road, self.b
        dated = []
        if road and road["state"] != "over":
            now = self.today.isoformat()
            jobs = [j for j in [*road["before"], *(j for x in road["weeks"] for j in x["jobs"])] if j["state"] in ("late", "now", "later") and j["kind"] != "water"]
            for j in jobs:
                a, z = j["dates"]
                when = o("stepSoon") if j["state"] == "late" or a <= now <= z else o("stepOn", a=w.day(a)) if a == z else o("stepBy", a=w.day(a), b=w.day(z))
                name = t("road.jobs." + ("treatPulse" if j["kind"] == "treat" and j.get("legume") else j["kind"]), n=j.get("round", ""))
                dated.append((now if j["state"] == "late" else a, when, name))
            drops = [d for x in road["weeks"] for d in x["waterings"] if d["date"] >= now]
            if drops:
                d = drops[0]
                dated.append((d["date"], o("stepOn", a=w.day(d["date"])), o("step.water", l=num(d["litres"]))))
            dated.sort(key=lambda x: x[0])
        before = not road or road["state"] == "before"
        rest = []
        if before and not any(b["soil"].get(k) for k in "npk") and not road:  # the roadmap has its own soil test
            rest.append((o("stepSoon"), o("step.soil")))
        if not road:
            rest.append((o("stepSoon"), o("step.kvk")))
        if before:
            rest.append((o("stepSowing") if road else o("stepSoon"), self.insure()))
        if b.get("cost_per_acre") is None:
            rest.append((o("stepSoon"), o("step.cost")))
        msp = (self.r["official_price"] or {}).get("kind") == "msp"
        rest.append((o("stepSowing") if self.cane and before else o("stepHarvest"), o("step.mill" if self.cane else "step.price" if msp else "step.priceFree")))
        rest.append((o("stepWeekly"), o("step.follow")))
        lead = 5 - min(len(rest), 3)
        out = [(a, c) for _, a, c in dated[:lead]]
        out += rest[: 5 - len(out)]
        out += [(a, c) for _, a, c in dated[lead:][: 5 - len(out)]]
        soon, when = o("stepSoon"), [a for _, a, _ in dated]
        return sorted(out, key=lambda x: 0 if x[0] == soon else 1 if x[0] in when else 2)

    def next(self):
        o, book = self.o, self.book
        book.part(o("part.next"))
        book.h3(o("shortTitle"))
        book.bullets(self.short())
        for n, (when, what) in enumerate(self.steps(), 1):
            book.put(row([f'<span class="g big">{n}</span>', f'<span class="g"><b>{when}</b></span><br/>{what}'], [8, 92], "card"), gap=10 if n == 1 else 6, keep=n < 5)
        book.p(o("keep"), gap=12)

    def sources(self):
        o, t, book = self.o, self.t, self.book
        book.part(o("part.sources"))
        book.h3(o("kindTitle"))
        book.table(None, [[self.kind(k), o(f"kindText.{k}")] for k in ("you", "measured", "forecast", "official", "estimate")], [20, 80])
        book.h3(o("limitsTitle"))
        book.bullets([escape(x[LANGS.index(self.w.lang)]) for x in _own()["limits"]])
        book.h3(o("sourcesTitle"))
        book.p(o("sourcesText"), keep=True)
        for n, s in enumerate(self.src.list, 1):
            book.put(row([f"[{n}]", f'<a href="{escape(s["url"])}"><span class="g">{escape(s["title"])}</span></a><br/><span class="m s">{escape(s["publisher"])}</span>'], [7, 93], "plain"), gap=-2)
        book.p(o("records"), "m s")


def file_name(b: dict, lang: str, today: date) -> str:
    return f"KrishiDrishti_{b['district'].replace(' ', '_')}_{b['crop']}_{today.isoformat()}_{lang}.pdf"
