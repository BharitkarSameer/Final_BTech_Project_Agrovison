"""Build docs/CropSense_Project_Report.docx. Every figure comes from the files the website uses.

Run from the project root:  python docs/make_report.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.services import farm  # noqa: E402  the same code the website runs
FIG = ROOT / "docs" / "report_figures"
OUT = ROOT / "docs" / "CropSense_Project_Report.docx"
P = json.loads((ROOT / "data/product/cropsense.json").read_text(encoding="utf8"))
M = json.loads((ROOT / "data/official/manifest.json").read_text(encoding="utf8"))
SHAPES = json.loads((ROOT / "data/official/districts.geojson").read_text(encoding="utf8"))["features"]
G = farm.guide()
EV, RK, RECS, CROPS = P["evaluation"], P["ranking_check"], P["records"], P["crops"]
GREEN, PALE, INK, MUTED, LINE = "#315c45", "#b9cdb8", "#202a23", "#5f695f", "#e1e7e0"
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "text.color": INK, "axes.edgecolor": LINE,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def n(v) -> str:
    return f"{v:,.0f}"


def p0(v) -> str:
    return f"{v:.0f}%"


def p1(v) -> str:
    return f"{v:.1f}%"


# ---------- charts ----------
def fig_methods():
    names = {"mean": "Seven-year average (used)", "shrunk": "Average pulled to the state", "ml": "Machine learning (LightGBM)",
             "median": "Seven-year median", "last": "Last known harvest", "state": "State average"}
    rows = sorted(((EV["methods"][k]["median_ape"], v, k) for k, v in names.items()), reverse=True)
    fig, ax = plt.subplots(figsize=(6.3, 2.5))
    ax.barh([r[1] for r in rows], [r[0] for r in rows], height=0.55, color=[GREEN if r[2] == "mean" else PALE for r in rows])
    for i, r in enumerate(rows):
        ax.text(r[0] + 0.4, i, p1(r[0]), va="center")
    ax.set_xlim(0, 36)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(left=False)
    save(fig, "methods")


def fig_range():
    by = EV["range"]["by_year"]
    fig, ax = plt.subplots(figsize=(6.3, 2.6))
    low = min(by, key=by.get)
    ax.bar([k[2:] for k in by], list(by.values()), width=0.55, color=[GREEN if k == low else PALE for k in by], zorder=2)
    ax.axhline(80, color=MUTED, lw=1, zorder=3)
    ax.text(len(by) - 0.4, 80, "Target\n80%", va="center", color=MUTED, fontsize=9)
    ax.set_xlim(-0.6, len(by) - 0.5)
    ax.text(0, by[low] + 2, p0(by[low]), ha="center")
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.yaxis.grid(True, color=LINE, zorder=0)
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False, bottom=False, labelsize=9)
    save(fig, "range")


def fig_map():
    cover = {d: len({r["crop"] for r in RECS if r["district"] == d}) for d in P["districts"]}
    lo, hi = min(cover.values()), max(cover.values())
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("g", ["#dfe9de", "#8fae8f", GREEN])
    fig, ax = plt.subplots(figsize=(6.3, 4.4))
    for f in SHAPES:
        d, g = f["properties"]["district"], shape(f["geometry"])
        c = cmap((cover[d] - lo) / (hi - lo))
        for poly in getattr(g, "geoms", [g]):
            ax.fill(*poly.exterior.xy, facecolor=c, edgecolor="white", lw=1)
        pt = g.representative_point()
        dark = (cover[d] - lo) / (hi - lo) > 0.62
        ax.text(pt.x, pt.y, str(cover[d]), ha="center", va="center", fontsize=9, color="white" if dark else INK)
    ax.set_aspect(1.06)
    ax.axis("off")
    save(fig, "coverage_map")
    return cover


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------- document helpers ----------
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.4)
sec.top_margin = sec.bottom_margin = Cm(2.2)
WIDTH = 16.2


def style(name, size, bold=False, color=INK, before=0, after=6, keep=False, line=None):
    s = doc.styles[name]
    s.font.name, s.font.size, s.font.bold = "Calibri", Pt(size), bold
    s.font.color.rgb = RGBColor.from_string(color.strip("#"))
    rf = s.element.get_or_add_rPr().get_or_add_rFonts()
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(a), None)
    rf.set(qn("w:hAnsi"), "Calibri")
    f = s.paragraph_format
    f.space_before, f.space_after, f.keep_with_next = Pt(before), Pt(after), keep
    if line:
        f.line_spacing = line
    return s


style("Normal", 11, after=7, line=1.12)
style("Title", 28, True, GREEN, after=4)
style("Heading 1", 17, True, GREEN, before=20, after=7, keep=True)
style("Heading 2", 13, True, INK, before=12, after=4, keep=True)
style("List Bullet", 11, after=4, line=1.1)
style("List Number", 11, after=4, line=1.1)
style("Caption", 9.5, False, MUTED, before=2, after=11)
bdr = doc.styles["Title"].element.find(".//" + qn("w:pBdr"))
if bdr is not None:
    bdr.getparent().remove(bdr)


def para(text, style_name=None):
    """**bold** marks the only inline formatting used."""
    q = doc.add_paragraph(style=style_name)
    for i, part in enumerate(text.split("**")):
        if part:
            q.add_run(part).bold = bool(i % 2) or None
    return q


def bullets(*items):
    for i in items:
        para(i, "List Bullet")


def field(q, code):
    for kind, txt in (("begin", None), (None, code), ("end", None)):
        r = q.add_run()
        if kind:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), kind)
        else:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = txt
        r._r.append(e)


count = Counter()


def caption(kind, text):
    count[kind] += 1
    q = doc.add_paragraph(style="Caption")
    q.add_run(f"{kind} {count[kind]}. ").bold = True
    q.add_run(text)
    return q


def picture(name, text, width=WIDTH, alt=None):
    q = doc.add_paragraph()
    q.paragraph_format.keep_with_next = True
    q.paragraph_format.space_after = Pt(3)
    q.add_run().add_picture(str(FIG / name), width=Cm(width))
    q._p.find(".//" + qn("wp:docPr")).set("descr", alt or text)
    caption("Figure", text)


def table(head, rows, widths, text, right=()):
    q = caption("Table", text)
    q.paragraph_format.keep_with_next = True
    q.paragraph_format.space_before, q.paragraph_format.space_after = Pt(8), Pt(3)
    t = doc.add_table(rows=1, cols=len(head))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.LEFT, False
    pr = t._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "bottom", "insideH"):
        e = OxmlElement(f"w:{side}")
        for k, v in (("val", "single"), ("sz", "4"), ("color", "C9D3C8")):
            e.set(qn(f"w:{k}"), v)
        b.append(e)
    pr.append(b)

    def fill(cells, vals, bold=False):
        for i, (c, v) in enumerate(zip(cells, vals)):
            c.width = Cm(widths[i])
            q = c.paragraphs[0]
            q.paragraph_format.space_before = q.paragraph_format.space_after = Pt(2.5)
            q.paragraph_format.line_spacing = 1
            if i in right:
                q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = q.add_run(str(v))
            r.font.size, r.bold = Pt(9.5), bold
            if bold:
                sh = OxmlElement("w:shd")
                for k, x in (("val", "clear"), ("color", "auto"), ("fill", "EAF1E8")):
                    sh.set(qn(f"w:{k}"), x)
                c._tc.get_or_add_tcPr().append(sh)

    fill(t.rows[0].cells, head, True)
    trp = t.rows[0]._tr.get_or_add_trPr()
    trp.append(OxmlElement("w:tblHeader"))
    for r in rows:
        row = t.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        fill(row.cells, r)
    if len(rows) < 12:  # short tables stay on one page
        for row in t.rows[:-1]:
            for c in row.cells:
                c.paragraphs[0].paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


H1 = lambda s: doc.add_heading(s, 1)
H2 = lambda s: doc.add_heading(s, 2)

# ---------- numbers ----------
FIG.mkdir(parents=True, exist_ok=True)
fig_methods()
fig_range()
cover = fig_map()
met, rng, sat = EV["methods"], EV["range"], EV["satellite_test"]
field_crops = [c for c in CROPS.values() if c["tier"] == "field"]
hort = [c for c in CROPS.values() if c["tier"] == "horticulture"]
frecs = [r for r in RECS if r["tier"] == "field"]
standing = [r for r in frecs if r["standing"]]
bad_year = min(rng["by_year"], key=rng["by_year"].get)
top5, rest = RK["backcheck"]["top5"], RK["backcheck"]["rest"]
sat_cls = Counter(s["class"] for s in P["satellite"].values())
years = P["window_years"]
err = {(e["crop"], e["season"]): e for e in EV["per_crop"]}


def share(test):
    """Share of district, crop and season combinations for which My farm has something to show."""
    return p0(100 * sum(map(test, RECS)) / len(RECS))


feed = {id(r): farm.fertiliser(r["crop"], r["season"], "limited", r["district"], 1, {})["dose"] for r in RECS}
has = {
    "price": share(lambda r: bool(farm.price_for(r["crop"], r["season"]))),
    "dose": share(lambda r: bool(feed[id(r)])),
    "own": share(lambda r: bool(feed[id(r)] and feed[id(r)]["own_region"])),
    "dates": share(lambda r: bool(farm.calendar(r["crop"], r["season"], "limited", r["district"], None, feed[id(r)] and feed[id(r)]["split"], farm.date.today())["steps"])),
}


def crop_names(ids):
    return ", ".join(CROPS[i]["name"].split(" (")[0].lower() for i in ids)


# ---------- cover ----------
q = para("B.Tech project report")
q.paragraph_format.space_before = Pt(150)
doc.add_paragraph("CropSense", style="Title")
q = para("District crop records and a season plan for one farm in Maharashtra, from official data")
q.runs[0].font.size = Pt(15)
q.paragraph_format.space_after = Pt(120)
para("**Project team**\nMayank Aher, Kaustubh Athanikar, Sameer Bharitkar, Yash Bhutada")
para("**Guide**\nDr. P. H. Selmokar")
para("COEP Technological University, Pune\nDecember 2026")
doc.add_page_break()

# ---------- summary ----------
doc.add_heading("Summary", 1).paragraph_format.space_before = Pt(0)
para(f"CropSense is a website for farmers in Maharashtra with two main parts. **My district** shows which crops are established in a district, how much they usually yield and how steady they have been. **My farm** turns that into a plan for one field: the likely harvest and income, fertiliser in bags, dates for the season, weather alerts and a satellite check. The site covers **{len(P['districts'])} districts and {len(CROPS)} crops** in English, Hindi and Marathi.")
para(f"For {len(field_crops)} field crops the yields are official district harvests published by the Ministry of Agriculture and Farmers Welfare, up to {P['latest_year']}. For {len(hort)} fruit, vegetable and spice crops only a Maharashtra average is available, and the site says so. No Kaggle data and no invented data are used. Every source file is stored with its origin, date and checksum.")
para("The main results are:")
bullets(
    f"**The estimates are useful but not precise.** Tested on {n(EV['cases'])} past harvests the method had not seen, the typical error was {p1(met['mean']['median_ape'])}. About half of the estimates ({p0(met['mean']['within_25pct'])}) were within 25% of the real harvest. This is why the site shows a range.",
    f"**A seven-year average did as well as machine learning.** The machine-learning model had a typical error of {p1(met['ml']['median_ape'])}. We use the average because it is no less accurate and anyone can check it.",
    f"**The range is too narrow in a severe drought.** It is meant to contain {rng['target_pct']}% of harvests. It contained {p0(rng['measured_pct'])} in testing, but only {p0(rng['by_year'][bad_year])} in the {bad_year} drought.",
    "**Satellite images did not improve the yield estimate enough to rely on.** The site uses them only to show how green a district or a field is.",
    "**The farm step is not tested.** My farm shifts the district figure using the farmer's own past harvests. No public farm records exist to test this on, so the site gives a wide range and says that its width is our judgement.",
)
para("CropSense does not promise a harvest or a price. Income uses the government's support price unless the farmer enters their own.")

# ---------- 1 ----------
H1("1. The problem and the users")
para("A farmer choosing a crop needs to know which crops do well nearby, how much they usually yield, how often they fail and whether they need irrigation. The government publishes much of this, but in large tables that are hard to use in a village.")
para("They also need figures for their own field. Two farms in one district can differ a great deal, and a district average alone does not say how many bags of urea three acres need or whether to spray on Friday.")
para("CropSense is meant for farmers, and for the extension officers and Krishi Vigyan Kendra (KVK) staff who advise them. It is a starting point for a conversation about crops, not a replacement for local advice.")

# ---------- 2 ----------
H1("2. The product")
H2("My district: finding crops")
para("The farmer answers three questions and can add a fourth:")
bullets(
    "**District.** From a list, by tapping the map, or by using the phone's location. The district is worked out inside the phone, so the position is never sent to our server.",
    "**Season.** Kharif, rabi, summer, or year-round for sugarcane, fruit and turmeric.",
    "**Water.** Rain only, some irrigation, or assured irrigation.",
    "**Soil pH, optional.** It is printed on the farmer's Soil Health Card.",
)
picture("screen_choose.png", "Choosing a district and reading the crop list. Each crop shows its yield range and the reasons for its place, good and bad.", 13.5)
para("With rain only, crops that farmers in that district normally irrigate are moved out of the list and shown separately. If no crop can be supported by the records, the site says so and does not fill the space.")
H2("My district: one crop in detail")
para("Each crop opens to its full record: the range, how it was worked out, every official harvest on a chart, the change in area, the irrigated share and the suitable soil pH. The same figures are available as a table.")
picture("screen_crop.png", "Soybean in Latur. The shaded band is the expected range and the dashed line is the average it is built on.", 13)
H2("My farm: a plan for one field")
para("The farmer enters the district, the acres and a crop, and gets a plan at once. Everything else is optional and makes the plan fit the field better: the sowing date, up to three past harvests, the expected price, the costs, and the values on the Soil Health Card. The answers are saved only on the farmer's phone. The examples below use made-up farm details.")
picture("farm_form.png", "Choosing a field and a crop. The money is the usual harvest at the government price, before costs.", 14)
bullets(
    "**This week.** The work that is due, a seven-day forecast, days that are dry and calm enough to spray, and alerts for heavy rain, dry spells, heat and cold. Rain since sowing is compared with the same dates in the last ten years.",
    "**Harvest and income.** A range for the whole field, moved up or down by the farmer's own harvests. Sales are shown for a poor, middle and good harvest, with the costs taken off and the harvest needed to cover them.",
    "**Fertiliser.** The published dose for the crop and region, adjusted to the soil test, as kilograms and bags for the farmer's acres. One option uses DAP and one does not.",
    "**Season dates.** Official timings for sowing, fertiliser, watering and weeding, turned into calendar dates.",
    "**My field from space.** The farmer taps the corners of the field on a satellite picture. The site compares its greenness with farmland within about a kilometre and colours weaker patches.",
    "**Plan in plain words.** Google's Gemini rewrites these figures as a short plan in the farmer's language.",
)
picture("farm_money.png", "Harvest and income for an example gram field in Latur with two past harvests entered.", 14)
picture("farm_field.png", "The satellite check on an example plot near Latur. The dashed line is nearby farmland.", 10.5)
H2("Extra parts")
bullets(
    "**Season signal.** How green the district's farmland looked from space in the last monsoon, against the ten years before.",
    "**Soil test results.** For eight districts, the share of Soil Health Card samples that were low, medium or high in nitrogen, phosphorus, potassium and organic carbon.",
    "**Growing notes, optional.** On a crop's district page, short advice written by Google's Gemini from the figures on the page. It is told not to give doses or add numbers. Text with letters from the wrong script is rejected. The rest of the site works without it.",
    "**Leaf scan, trial only.** A photo classifier from the first version of the project, for five crops. It now says whether a leaf looks sick, healthy or unclear, and lists possible diseases instead of naming one. Section 5 explains why.",
)
H2("Language, phones and weak connections")
para("All pages work in English, Hindi and Marathi and fit a phone screen. The site can be installed like an app. Crop lists already opened can be seen again without a connection.")
t = doc.add_table(rows=1, cols=2)
for c, f, w in zip(t.rows[0].cells, ("phone_results.jpg", "phone_farm_now.jpg"), (5.6, 5.6)):
    q = c.paragraphs[0]
    q.paragraph_format.keep_with_next = True
    q.add_run().add_picture(str(FIG / f), width=Cm(w))
    q._p.find(".//" + qn("wp:docPr")).set("descr", "CropSense in Marathi on a phone")
caption("Figure", "The site in Marathi on a phone: the crop list for Nashik, and this week's work and weather for an example farm in Latur.")

# ---------- 3 ----------
H1("3. Data sources and provenance")
para("We used government tables first, and scientific sources for what the government does not publish. Table 1 lists the tables behind the district figures, and Table 2 the sources behind My farm.")


def yrs(k):
    y = M[k].get("years")
    return f"{y[0]} to {y[1]}" if y else "2021" if k == "boundaries" else "-"


SRC = [
    ("apy_des", "District yields to 2012-13", "Crop Wise Area Production Yield. Directorate of Economics and Statistics (DES), Ministry of Agriculture"),
    ("apy_upag", "District yields from 2013-14", "Crop-wise Area, Production and Yield. DES, through the Unified Portal for Agricultural Statistics (UPAg)"),
    ("horticulture_state", "Fruit, vegetable and turmeric yields", "Horticulture Area and Production Statistics, state level. Department of Agriculture"),
    ("agcensus", "Irrigated share; area of horticulture crops", "Agriculture Census, district crop area, irrigated and unirrigated"),
    ("irrigated_area", "Irrigated share of tur and sesamum", "Land Use Statistics, crop-wise irrigated area. DES"),
    ("ecocrop", "Soil pH limits", "ECOCROP. Food and Agriculture Organization (FAO)"),
    ("modis_ndvi", "Season signal", "MODIS MOD13A1 vegetation index (NASA), limited to farmland with WorldCover (ESA)"),
    ("soil_health", "Soil test results, 8 districts", "Soil Health Card nutrient status. Ministry of Agriculture; table compiled by the team"),
    ("boundaries", "District map", "geoBoundaries India, district level"),
]
table(["Used for", "Dataset and publisher", "Years", "Rows"],
      [(use, name, yrs(k), n(M[k]["rows"])) for k, use, name in SRC], [4.0, 7.7, 2.9, 1.6],
      "Sources used by the website. Rows are for Maharashtra after filtering.", right=(3,))
def titles(*keys):
    return ". ".join(f"{G['sources'][k]['title']}, {G['sources'][k]['publisher'].split(',')[0]}" for k in keys)


table(["Used for", "Source"], [
    ("Support prices", titles("msp_kharif", "msp_rabi", "frp")),
    ("Fertiliser doses", titles("icar_kharif", "icar_rabi", "cotton_state") + ". Research recommendations of PDKV Akola (2017 to 2023) and MPKV Rahuri (2021-22)"),
    ("Dates for the season", titles("icar_kharif", "icar_rabi")),
    ("Reading a soil test", titles("iiss", "soil_adjust")),
    ("Weather and past rain", "Open-Meteo forecast and archive, read when the page is opened"),
    ("Satellite view of a field", "Copernicus Sentinel-2, 10-metre detail, and the ESA WorldCover 2021 farmland map, read through Microsoft Planetary Computer"),
    ("Map to mark the field", "Esri World Imagery"),
], [4.0, 12.2], "Sources used by My farm.")
H2("How a figure can be traced")
para("The Maharashtra rows of each table are saved in data/official/raw, before any cleaning. The file data/official/manifest.json records the publisher, web page, row count, years, download time and SHA-256 checksum of each one. The scripts in the pipeline folder download the tables and rebuild the product file, and the district pages read only that file. Support prices, doses and dates were typed in by hand from the official documents into data/official/farm_guide.json, with the source of each entry and the page number where there is one. The site shows the source under each figure.")
H2("What to know about the sources")
bullets(
    "The ministry, census and horticulture tables were downloaded from the India Data Portal of the Indian School of Business, which republishes government tables under an open licence. We did not download them from the ministry's own site.",
    "We compared the two yield tables where they overlap, about 6,700 rows. They agree exactly. DES records cotton in bales of 170 kg, so we convert it.",
    "The ECOCROP values come from a copy kept by the OpenCLIM research project.",
    "The Soil Health Card table was compiled by the team in the first version of the project. We have not checked it again against the portal.",
    "Two more tables are stored but not used on the site: NASA POWER rainfall, used only in the tests, and the government's Cost of Cultivation data, which ends in 2021-22 and is too old to stand in for a farmer's own costs.",
)

# ---------- 4 ----------
H1("4. Method")
H2("Cleaning the harvest records")
c = P["cleaning"]
bullets(
    f"We keep records of at least {c['min_area_ha']} hectares. This leaves {n(c['rows'])} yearly records, one for each district, crop and season.",
    f"**Impossibly high values are left out.** {c['outliers']} records are more than four times the usual state yield and are excluded from the averages.",
    "**Very low values are kept.** Our first rule removed them too. They cluster in drought years, above all 2015-16, so they are crop failures and not mistakes. Removing them made the averages too hopeful.",
    f"**Repeated values are marked.** In {n(c['copied'])} records the yield is the same as the year before to the kilogram. These are carried forward, not measured, so we do not test against them. Where one figure fills most of the recent record, the site shows it as a rough guide without a range. This affects {len(standing)} of {len(frecs)} field-crop entries, nearly all in summer.",
)
H2("Estimating the yield")
para(f"For the {len(field_crops)} field crops, the estimate is the plain average of the district's harvests from {years[0]} to {years[1]}. A crop appears only if it has at least three harvests in those seven years and one since 2022-23.")
para("The range comes from the test described below. For each crop and season we look at how far real harvests strayed from the same kind of average, and take the span that held the middle 80%. A crop with fewer than 60 tested cases uses the figure for all crops in that season.")
para(f"For the {len(hort)} horticulture crops ({crop_names([x['id'] for x in hort])}) no recent district yield is published. The site shows the five-year Maharashtra average, says so, and gives no district range.")
H2("Ranking the crops")
para("Each crop gets a score out of 100 from four things:")
table(["Part", "Weight", "What it measures"], [
    ("Established locally", "40%", "Share of the season's crop area in the district, on a scale where 20% or more scores full marks"),
    ("Yield", "25%", "District yield against the Maharashtra average"),
    ("Steadiness", "20%", "Share of the last ten recorded years with at least 75% of the usual yield"),
    ("Water fit", "15%", "Whether the share of the crop that farmers irrigate suits the water the farmer has"),
], [3.6, 1.8, 10.8], "The four parts of the score.", right=(1,))
para("A soil pH outside the FAO limits halves the score. Where a crop has no district yield or no measured harvests, the missing parts score a neutral half. A score of 70 or more is called a strong match, and 50 or more a good match.")
para("We chose these weights by judgement. Section 5 shows how much the list depends on them.")

H2("Working out a farm's harvest")
para("Each harvest the farmer enters is compared with the district's harvest in the same year, so a drought year does not count against the farm. Where that year has no district figure yet, the average is used. The estimate then moves part of the way towards the farm's own level: about 66% with one harvest, 80% with two and 85% with three. One season can be luck, so it never moves all the way.")
para("A total failure counts as a quarter of the district figure. An entry of more than four times the district yield is left out, and the farmer is asked to check it.")
para("The range is wider than the district's, because one farm varies more than a whole district. We assumed that farms differ from their district by about 35% and that one farm's luck moves its harvest by about 25% from year to year. **These two values are our judgement, not a measurement.**")
H2("Income, fertiliser and dates")
bullets(
    "**Income** is the harvest times the price, minus the costs the farmer enters. Cotton is counted as seed cotton, three times the official lint weight, and rice as paddy, one and a half times the milled weight.",
    "**Price** is the Minimum Support Price for the current season, or the Fair and Remunerative Price for sugarcane. The farmer can replace it.",
    "**Fertiliser** starts from the published dose for the crop, season and water source. The farmer's own region is used first, then a dose for the whole state, then one for another region, which is clearly marked. The dose is raised by 30% for a nutrient that tests low and cut by 30% for one that tests high.",
    "**Dates** are counted from the sowing date. Steps tied to a growth stage, such as flowering, are shown without a date.",
)
H2("Weather, field view and the AI plan")
bullets(
    "**Weather** is read for a point rounded to about 10 km. Alerts follow fixed rules. For example, the heavy rain alert starts at 64.5 mm in a day, the India Meteorological Department's limit.",
    "**Field view** uses clear Sentinel-2 images from the last 75 days. Pixels with cloud or shadow are dropped. The field is called weaker if it is less green than three quarters of nearby farmland, and greener if it is greener than three quarters.",
    "**AI plan.** Gemini receives only the figures shown on the page, not the farmer's name or field position. An answer containing a number we did not supply, or letters from the wrong script, is rejected. The rest of the page does not depend on it.",
)

# ---------- 5 ----------
H1("5. Results")
H2("How accurate are the yield estimates?")
para(f"We tested the method as if we had used it in the past. For each year from {EV['years'][0]} to {EV['years'][1]} we used only harvests from at least {EV['lag_years']} years earlier, because official figures arrive late. We then compared the estimate with the real harvest. This gave {n(EV['cases'])} cases.")
picture("methods.png", "Typical error of each method on harvests it had not seen. For each crop we take the middle error, then average over the crops. Shorter is better.",
        alt="Bar chart of typical error by method. The seven-year average is lowest.")
para(f"The seven-year average had the lowest error. The machine-learning model, given the same past yields plus area and normal rainfall, did not beat it. With about one harvest a year for each district and crop, there is little more to learn from these tables.")
good = sorted([e for e in EV["per_crop"] if e["cases"] >= 100], key=lambda e: e["median_ape"])
fmt = lambda e: f"{CROPS[e['crop']]['name'].split(' (')[0].lower()} ({e['season'].lower() if e['season'] != 'Annual' else 'year-round'}, {p0(e['median_ape'])})"
para(f"Accuracy differs by crop. Among crops with at least 100 cases, the most predictable are {fmt(good[0])}, {fmt(good[1])} and {fmt(good[2])}. The least predictable are {fmt(good[-1])}, {fmt(good[-2])} and {fmt(good[-3])}. The appendix lists them all.")
H2("Does the range hold?")
para(f"We rebuilt the range for each year from earlier years only, and counted how many harvests fell inside. The result was {p1(rng['measured_pct'])} of {n(rng['cases'])} cases, against a target of {rng['target_pct']}%.")
picture("range.png", "Share of harvests that fell inside the range, by harvest year (15-16 is 2015-16).", alt="Column chart by year with a line at the 80% target. 2015-16 is far below it.")
para(f"In the {bad_year} drought only {p0(rng['by_year'][bad_year])} of harvests fell inside. The range describes ordinary variation, not a disaster year.")
H2("Is the ranking stable and sensible?")
bullets(
    f"**Changing the weights.** We changed each weight at random by up to half, {RK['weight_trials']} times, for {RK['season_lists']} kharif and rabi lists. The top crop stayed the same {p0(RK['top1_unchanged_pct'])} of the time, and the top three overlapped by {p0(RK['top3_overlap_pct'])}.",
    f"**Looking back.** We ranked crops using only harvests up to 2017-18 and checked what happened next. Of the top five crops in each list, {p0(top5['still_grown_pct'])} were still being grown in 2022-23 to 2024-25, against {p0(rest['still_grown_pct'])} of the others. {p0(top5['yield_at_or_above_state_pct'])} yielded at least the state average, against {p0(rest['yield_at_or_above_state_pct'])} of the others.",
)
para("The second check is partly circular, because the score rewards crops that are already widely grown. It shows that the list agrees with what farmers do. It does not show that following the list raises income.")
H2("Can satellite images improve the estimate?")
para("We measured the greenness of farmland (NDVI) in every district from NASA's MODIS satellite data for 2000 to 2026. We then adjusted each estimate by how green the season was, with the adjustment learned only from earlier years.")
table(["Season", "Cases", "No adjustment", "With rainfall", "With satellite", "With both"],
      [(s, n(sat[s]["cases"]), *[p1(sat[s][k]["median_ape"]) for k in ("mean", "rain", "ndvi", "both")]) for s in ("Kharif", "Rabi")],
      [2.7, 2.3, 2.9, 2.8, 2.8, 2.7], "Typical error with and without season readings, 2012-13 to 2024-25.", right=(1, 2, 3, 4, 5))
g = {s: sat[s]["ndvi_gain_log_err"] for s in ("Kharif", "Rabi")}
para(f"The gain from satellite data was small. On the log scale it was {g['Kharif'][0]:.3f} in kharif (95% interval {g['Kharif'][1]:.3f} to {g['Kharif'][2]:.3f}) and {g['Rabi'][0]:.3f} in rabi ({g['Rabi'][1]:.3f} to {g['Rabi'][2]:.3f}). Both intervals include zero, so we cannot say that it helps. A reading taken during the season also comes too late to help a farmer choose what to sow.")
para(f"We therefore keep satellite data out of the yield estimates. On the district pages it only tells the farmer how the last monsoon season looked. In 2026, {sat_cls['above']} districts were greener than usual, {sat_cls['normal']} were about normal and {sat_cls['below'] or 'none'} were below normal. Ratnagiri and Sindhudurg have too little mapped farmland for a fair reading.")

H2("How much of My farm is covered?")
para(f"We looked for official prices, doses and dates for all {len(RECS)} combinations of district, crop and season. Where none was found, the page says so and points to the Soil Health Card or the KVK.")
table(["My farm can show", "Share of combinations"], [
    ("Likely harvest", "100%"),
    ("A government price", has["price"]),
    ("A published fertiliser dose, from any region", has["dose"]),
    ("A dose for the farmer's own region or the whole state", has["own"]),
    ("At least one dated or staged step", has["dates"]),
], [10.0, 4.4], "Coverage of My farm for a farmer with some irrigation.", right=(1,))
H2("How far can the leaf scan be trusted?")
para("We ran the model on the 55 field photos in its stored test set, 46 of sick leaves and 9 of healthy ones.")
table(["", "All photos", "Clear answer given"], [
    ("Photos", "55", "27"),
    ("Sick leaves called sick", "43 of 46", "24 of 25"),
    ("Healthy leaves called healthy", "7 of 9", "2 of 2"),
    ("Right disease, first choice", "21 of 46", "12 of 25"),
    ("Right disease among the first three", "36 of 46", "19 of 25"),
], [7.4, 3.2, 4.2], "Leaf scan on field photos. An answer is clear when the model's confidence is 60% or more.", right=(1, 2))
para("It separates sick leaves from healthy ones well, but names the right disease only about half the time, even when it is confident. The page therefore reports sick, healthy or not sure, lists up to three possible diseases, and tells the farmer to show the leaf to an officer before spraying. With so few healthy photos, the healthy result is the least certain.")

# ---------- 6 ----------
H1("6. Coverage")
para(f"The site covers every district except Mumbai City and Mumbai Suburban, which have almost no farming. It holds {len(RECS)} combinations of district, crop and season.")
lowest = sorted(cover.items(), key=lambda x: x[1])
para(f"Coverage is thinnest in the Konkan and the far east: {lowest[0][0]} has {lowest[0][1]} crops and {lowest[1][0]} has {lowest[1][1]}. Fewer crops are widely grown there, and the records are thinner. A crop is left out when the records cannot support it, so a missing crop is not proof that it cannot grow.")
picture("coverage_map.png", "Number of crops shown in each district. Darker means more.", 13.5, alt="Map of Maharashtra with the number of crops in each district")

# ---------- 7 ----------
H1("7. Assumptions")
bullets(
    "The next few years will look broadly like the last seven. Climate change, new varieties or new irrigation can break this.",
    "A crop that many farmers in a district grow, year after year, suits that district.",
    "A crop's irrigated share shows how much it depends on irrigation there. Crops with 60% or more irrigated count as high need, and so do all summer crops.",
    "The census gives one yearly area for onion, tomato and potato. We split it evenly over the seasons in which each is grown.",
    "The seasons for horticulture crops were assigned by us, because the state table does not give them.",
    "The farmer remembers past harvests and acres correctly, and enters bad years as well as good ones.",
    "Seed cotton weighs three times its lint, and paddy one and a half times its milled rice. Varieties differ.",
    "A dose or date published for a region suits the whole region.",
)

# ---------- 8 ----------
H1("8. Limitations")
bullets(
    "**District figures are tested, farm figures are not.** Soil, seed, sowing date and care can put one field far from the average. My farm adjusts for this with the farmer's own harvests, but we have no farm records to check the result.",
    "**Horticulture is less certain.** These ten crops use a state yield, and their district area is from 2015-16.",
    "**Irrigation figures are old.** Most are from 2015-16. Those for tur and sesamum are from 2002-03, because later figures in that table look filled in. The census also shows only a small part of gram as irrigated, which may be too low.",
    "**Support prices, not market prices.** The market may pay less, and not every farmer can sell to a government centre. Horticulture crops have no support price. Income does not change the order of the crops, so a crop high in the list may not be the one that pays best.",
    f"**Gaps in the advice.** Only {has['own']} of combinations have a fertiliser dose for the farmer's own region or the whole state. Some doses and dates are several years old.",
    "**The field view shows greenness only.** It does not say why a patch is weak. Neighbours may grow another crop, and monsoon cloud can hide a field for weeks.",
    "**The AI plan can word things badly.** The number check does not catch a wrong sentence with correct numbers. In our trials the larger Gemini models were often busy, and a smaller one answered.",
    "**The ranking favours what is already grown.** It will not discover a promising new crop.",
    "**Seven days of weather only.** The site does not know how the coming season will turn out.",
    "**Outside services.** Weather, field images, map pictures and the AI plan need an internet connection and can fail. The harvest, income, fertiliser and dates need only our own server.",
    "**Official weights.** Cotton is recorded as lint and rice as milled rice. The site explains how these compare with the seed cotton and paddy a farmer sells.",
    "**Not yet tried with farmers.** The Hindi and Marathi text has not been checked by an agriculture officer or by farmers.",
    "**Leaf photos are not private.** Each phone lists only its own scans, but there is no login, and the photos are stored on the server until removed. This must change before public use.",
)

# ---------- 9 ----------
H1("9. What changed from the first version")
para("The first version recommended crops from a soil and weather model and predicted yield from Sentinel-2 images at a map pin. When we audited it, we found problems that could not be repaired in place:")
table(["First version", "Problem", "Now"], [
    ("Crop model trained on a Kaggle table", "Its rainfall scale did not match Maharashtra's", "Ranking from official district records"),
    ("Yield model trained on yields made by a formula", "Its reported accuracy measured the formula, not harvests", "Official harvests, tested on years not seen"),
    ("Sentinel-2 vegetation index", "A correction needed since January 2022 was missing, so values were too low", "MODIS, tested first and used only as a season signal"),
    ("8 districts", "Most of the state was left out", f"{len(P['districts'])} districts"),
    ("One yield figure", "Looked more exact than it was", "A range, with the measured error shown"),
    ("AI plan from model outputs", "It built on yields and nutrients that were not real", "AI plan from official doses, dates and the weather"),
    ("Leaf scan naming one disease", "The name was wrong about half the time", "Sick, healthy or not sure, with possible causes"),
], [5.0, 6.2, 5.0], "Main changes.")
para("The old files are kept in the legacy folder for reference. The website does not load them.")

# ---------- 10 ----------
H1("10. Building and testing")
para("The server is written in Python with FastAPI and reads two small data files, one for the districts and one for My farm. The website is written in React and TypeScript. Crop lists, harvests, income, fertiliser and dates need no outside service, database or model file. This keeps hosting cheap and the demonstration safe.")
bullets(
    "**Automated checks.** 44 tests cover the data file, the server and the farm calculations. They include every district with every season and water choice, the source checksums, the rules for repeated and impossible figures, and the check on numbers in the AI plan. We also ran My farm on all 2,034 combinations of district, season, water and crop that it offers, without an error.",
    "**Browser checks.** We went through the whole flow at phone and laptop width, and opened pages in all three languages. Location was tested with simulated positions inside and outside the covered area. The satellite check, weather and AI plan were run against the live services.",
    "**Problems found and fixed.** These included a crash when moving between pages, a map that covered the menu, garbled Marathi from one AI model, a farm range that was too narrow before any harvest was entered, and leaf photos that stayed on the server after being removed.",
)
para("To run it, use python run_server.py from the project folder and open http://127.0.0.1:8000. README.md has the full steps.")

# ---------- 11 ----------
H1("11. Next steps")
for x in (
    "**Try it with farmers and a KVK.** Watch 10 to 15 farmers use it, and ask an agriculture officer to review the crop lists for two or three districts.",
    "**Collect real farm harvests.** Even a few hundred plots with location, sowing date and weighed yield would allow a first honest test of My farm. Farmers who agree could share the harvests they enter. Satellite images of single fields become worth testing for yield at that point.",
    "**Add market prices.** Link a maintained source, such as AGMARKNET, so that income uses local prices.",
    "**Fill the gaps in the advice.** Ask the state's agricultural universities for current doses and dates, by region, for the crops that have none.",
    "**Send reminders.** Alerts by SMS or WhatsApp would reach farmers who do not open the site.",
    "**Go below the district.** Look for taluka-level yields, and extend the Soil Health Card table from 8 districts to all of them.",
    "**Update every year.** Run the pipeline when new official figures appear, and publish the new test results.",
    "**Prepare for public use.** Host it with HTTPS, which phones require for location, and put leaf photos behind a login. Check the licence of the map pictures, which may need an account.",
):
    para(x, "List Number")

# ---------- sources ----------
H1("Source links")
for k, use, _ in SRC:
    q = para(f"**{M[k]['title']}.** {M[k]['publisher']}. {M[k]['page']} ({'copied from the first version' if k == 'soil_health' else 'downloaded'} {M[k]['retrieved_utc'][:10]})", "List Bullet")

for s in G["sources"].values():
    para(f"**{s['title']}.** {s['publisher']}. {s['url']}", "List Bullet")
for name, url in (("Open-Meteo weather forecast and archive (CC BY 4.0)", "https://open-meteo.com"),
                  ("Copernicus Sentinel-2 Level-2A, Microsoft Planetary Computer", "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a"),
                  ("ESA WorldCover 2021, Microsoft Planetary Computer", "https://planetarycomputer.microsoft.com/dataset/esa-worldcover")):
    para(f"**{name}.** {url}", "List Bullet")

# ---------- appendix ----------
H1("Appendix: crops covered")
seasons = defaultdict(set)
dist = defaultdict(set)
for r in RECS:
    seasons[r["crop"]].add(r["season"])
    dist[r["crop"]].add(r["district"])
order = ["Kharif", "Rabi", "Summer", "Annual"]


def errors(cid):
    out = [(s, err[(cid, s)]) for s in order if s in seasons[cid] and (cid, s) in err and err[(cid, s)]["cases"] >= 60]
    return "; ".join(f"{'Year-round' if s == 'Annual' else s} {p0(e['median_ape'])}" for s, e in out) or "State yield only" if CROPS[cid]["tier"] == "horticulture" or out else "Too few cases"


table(["Crop", "Seasons", "Districts", "Typical error in tests"],
      [(CROPS[i]["name"], ", ".join("Year-round" if s == "Annual" else s for s in order if s in seasons[i]), len(dist[i]), errors(i)) for i in CROPS],
      [4.6, 4.4, 1.9, 5.3], "The 30 crops. Error is the middle error for that crop and season, shown where there are at least 60 tested cases.", right=(2,))

# footer
q = sec.footer.paragraphs[0]
q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
q.add_run("CropSense project report  ·  ").font.size = Pt(9)
field(q, "PAGE")
sec.different_first_page_header_footer = True
doc.core_properties.title = "CropSense project report"
doc.core_properties.author = "CropSense project team, COEP Technological University"
doc.save(OUT)
print(OUT)
