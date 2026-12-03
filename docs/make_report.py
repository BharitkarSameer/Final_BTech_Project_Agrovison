"""Build docs/CropSense_Project_Report.docx. The results in it come from the files the website uses.

Run from the project root:  python docs/make_report.py [--pdf report.pdf]
The charts are drawn by docs/report_charts.py. The screenshots in docs/report_figures/ (.jpg) were taken from the
running site on 4 December 2026. With Microsoft Word installed, the page numbers in the contents are filled in and
a PDF can be made.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

import report_charts as rc
from report_charts import CHECK, CROPS, EV, FIG, GREEN, INK, LEAF, MUTED, P, RECS, ROOT, farm, short

OUT = ROOT / "docs" / "CropSense_Project_Report.docx"
M = json.loads((ROOT / "data/official/manifest.json").read_text(encoding="utf8"))
SCHEMES = json.loads((ROOT / "data/product/schemes.json").read_text(encoding="utf8"))
G, RK = farm.guide(), P["ranking_check"]


def n(v) -> str:
    return f"{v:,.0f}"


def p0(v) -> str:
    return f"{v:.0f}%"


def p1(v) -> str:
    return f"{v:.1f}%"


def rupees(v) -> str:
    """With commas the Indian way: 2,50,000."""
    s = str(round(v))
    s, tail = s[:-3], s[-3:]
    parts = [tail]
    while s:
        parts.insert(0, s[-2:])
        s = s[:-2]
    return "\u20b9" + ",".join(parts)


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
style("Title", 34, True, GREEN, after=4)
style("Heading 1", 20, True, GREEN, before=0, after=9, keep=True)
style("Heading 2", 13.5, True, INK, before=14, after=4, keep=True)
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


def find(name):
    return next(FIG / f"{name}{e}" for e in (".jpg", ".png") if (FIG / f"{name}{e}").exists())


def place(q, name, width, alt, tallest=19.5):
    """Never taller than a page: a long screenshot gets narrower instead."""
    with Image.open(find(name)) as im:
        width = min(width, tallest * im.width / im.height)
    q.paragraph_format.keep_with_next = True
    q.paragraph_format.space_after = Pt(3)
    q.add_run().add_picture(str(find(name)), width=Cm(width))
    q._p.find(".//" + qn("wp:docPr")).set("descr", alt)


def picture(name, text, width=WIDTH, alt=None, tallest=19.5):
    place(doc.add_paragraph(), name, width, alt or text, tallest)
    caption("Figure", text)


def row_of(names, text, width):
    """Pictures side by side."""
    if len(names) == 1:
        return picture(names[0], text, width)
    t = doc.add_table(rows=1, cols=len(names))
    t.autofit = False
    for c, name in zip(t.rows[0].cells, names):
        c.width = Cm(WIDTH / len(names))
        place(c.paragraphs[0], name, width, text)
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
                for k, x in (("val", "clear"), ("color", "auto"), ("fill", "E6EFE6")):
                    sh.set(qn(f"w:{k}"), x)
                c._tc.get_or_add_tcPr().append(sh)

    fill(t.rows[0].cells, head, True)
    trp = t.rows[0]._tr.get_or_add_trPr()
    trp.append(OxmlElement("w:tblHeader"))
    for r in rows:
        row = t.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        fill(row.cells, r)
    # short tables stay on one page, and a long one never leaves its heading alone at the foot of a page
    for row in t.rows[:-1] if len(rows) < 9 else t.rows[:4]:
        for c in row.cells:
            c.paragraphs[0].paragraph_format.keep_with_next = True
    gap = doc.add_paragraph().paragraph_format  # very low, so that it never spills onto a page of its own
    gap.space_after, gap.line_spacing = Pt(0), Pt(9)


chapters = Counter()


def H1(s, number=True, new_page=True):
    if number:
        chapters["h1"] += 1
        chapters["h2"] = 0
        s = f"{chapters['h1']}. {s}"
    h = doc.add_heading(s, 1)
    h.paragraph_format.page_break_before = new_page
    if not new_page:
        h.paragraph_format.space_before = Pt(22)
    return h


def H2(s):
    chapters["h2"] += 1
    return doc.add_heading(f"{chapters['h1']}.{chapters['h2']} {s}", 2)


def H3(s):
    return doc.add_heading(s, 3)


def formula(s):
    q = para(s)
    q.paragraph_format.left_indent = Cm(0.8)
    q.runs[0].italic = True


style("Heading 3", 11.5, True, GREEN, before=8, after=3, keep=True)
for _name, _left in (("toc 1", 0), ("toc 2", 0.6)):
    s = doc.styles.add_style(_name, 1)
    s.base_style = doc.styles["Normal"]
    s.font.bold = _name == "toc 1"
    s.font.size = Pt(10.5 if _name == "toc 1" else 10)
    s.paragraph_format.left_indent = Cm(_left)
    s.paragraph_format.space_before = Pt(5 if _name == "toc 1" else 0)
    s.paragraph_format.space_after = Pt(1)
    s.paragraph_format.line_spacing = 1
    s.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

# ---------- numbers ----------
made = rc.make_all()
cover = made["cover"]
met, rng, sat = EV["methods"], EV["range"], EV["satellite_test"]
field_crops = [c for c in CROPS.values() if c["tier"] == "field"]
hort = [c for c in CROPS.values() if c["tier"] == "horticulture"]
frecs = [r for r in RECS if r["tier"] == "field"]
standing = [r for r in frecs if r["standing"]]
bad_year = min(rng["by_year"], key=rng["by_year"].get)
top5, rest = RK["backcheck"]["top5"], RK["backcheck"]["rest"]
sat_cls = Counter(s["class"] for s in P["satellite"].values())
years, clean = P["window_years"], P["cleaning"]
err = {(e["crop"], e["season"]): e for e in EV["per_crop"]}
cane, cotton = LEAF["crops"]["Sugarcane"], LEAF["crops"]["Cotton"]
refused = cane["other_plants"]
REFUSED, OTHERS = refused["known_plants_refused"] + refused["new_plant_refused"], refused["known_plants"] + refused["new_plant"]
weak, pale = CHECK["weak"], CHECK["pale"]


def pct(a, b):
    return p0(100 * a / b)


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


def names_of(ids):
    return ", ".join(short(i).lower() for i in ids)


# ---------- cover ----------
q = para("B.Tech project report")
q.paragraph_format.space_before = Pt(40)
doc.add_paragraph("CropSense", style="Title")
q = para("Crop choice, yield and field advice for the farmers of Maharashtra, built on official records")
q.runs[0].font.size = Pt(15)
q.paragraph_format.space_after = Pt(16)
q = doc.add_paragraph()
q.add_run().add_picture(str(find("home_top")), width=Cm(WIDTH))
q._p.find(".//" + qn("wp:docPr")).set("descr", "The CropSense home page")
q.paragraph_format.space_after = Pt(26)
para("**Project team**\nMayank Aher, Kaustubh Athanikar, Sameer Bharitkar, Yash Bhutada")
para("**Guide**\nDr. P. H. Selmokar")
para("COEP Technological University, Pune\nDecember 2026")

# ---------- abstract ----------
H1("Abstract", number=False)
para(f"CropSense is a website that helps a farmer in Maharashtra choose a crop and look after it through the season. It covers **{len(P['districts'])} districts and {len(CROPS)} crops** in English, Hindi and Marathi, and works on a phone.")
para("Its five parts are:")
bullets(
    "**My district** shows which crops are established in a district, their usual yield and how steady they have been.",
    "**My farm** turns this into a plan for one field: likely harvest and income, fertiliser in bags, season dates, weather and soil moisture, a comparison of crops, and a satellite check of the field.",
    "**Leaf scan** looks at a photo of a leaf and says whether it seems healthy, sick or unclear.",
    "**Schemes and news** lists nine government schemes and the latest farm news from the state government.",
    "**Ask** answers spoken or typed questions in the three languages, using the site's own records.",
)
para(f"The yields of {len(field_crops)} field crops are official district harvests published by the Ministry of Agriculture and Farmers Welfare, up to {P['latest_year']}. For {len(hort)} fruit, vegetable and spice crops only a state average is available, and the site says so. **No Kaggle table and no invented yield is used.** Each downloaded table is stored with its origin, date and checksum.")
para("**Main results**")
bullets(
    f"On {n(EV['cases'])} past harvests that the method had not seen, the typical yield error was {p1(met['mean']['median_ape'])}. A plain seven-year average did as well as machine learning ({p1(met['ml']['median_ape'])}), so the site uses the average.",
    f"The yield range held {p0(rng['measured_pct'])} of real harvests against a target of {rng['target_pct']}%. In the {bad_year} drought it held only {p0(rng['by_year'][bad_year])}.",
    f"Satellite images did not improve yield estimates enough to rely on. They are useful for finding weak patches: {weak['weak_again_pct']}% of marked patches were weak again in later seasons, against {weak['any_patch_pct']}% of all patches.",
    f"The leaf scan's model gave the right condition for {cane['right_condition']} of {cane['photos']} sugarcane photos ({pct(cane['right_condition'], cane['photos'])}) and {cotton['right_condition']} of {cotton['photos']} cotton photos ({pct(cotton['right_condition'], cotton['photos'])}) that it had not seen.",
)
para("**What it cannot do.** It does not predict the exact harvest of one farm, the price a market will pay, or the cause of a weak patch. The farm-level step is our own method and has not been tested, because no public farm records exist. The site has not yet been tried with farmers.")

# ---------- contents ----------
h = doc.add_paragraph()
h.paragraph_format.page_break_before = True
r = h.add_run("Contents")
r.bold, r.font.size, r.font.color.rgb = True, Pt(20), RGBColor.from_string(GREEN.strip("#"))
field(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u')

# ---------- 1 introduction ----------
H1("Introduction")
H2("The problem")
para("A farmer choosing a crop needs to know which crops do well nearby, how much they usually yield, how often they fail and whether they need irrigation. The government publishes much of this, but in large tables that are hard to use in a village.")
para("The farmer also needs figures for one field. A district average does not say how many bags of urea three acres need, whether Friday is a good day to spray, or which corner of the field is always weak. This advice exists too, but it is spread over price announcements, university bulletins, weather services and satellite archives.")
para("A third problem is trust. It is easy to build a site that shows an exact number, and hard for a farmer to tell whether that number came from a real harvest. A wrong one can cost a season. We wanted to build something useful that also shows where each figure comes from and how far it can be trusted.")
H2("Purpose of the project")
para("**CropSense puts official farm records, weather and satellite images into one simple place, in the farmer's own language, and is open about what it does not know.**")
para("One rule guided every decision: a smaller feature that works and can be traced to its source is better than a bigger one that cannot.")
H2("Objectives")
table(["Objective", "What was built", "Where"], [
    ("Cover at least 20 districts and about 30 crops", f"{len(P['districts'])} districts and {len(CROPS)} crops", "Chapter 5"),
    ("Use authentic, traceable data and no Kaggle tables", "Official tables stored with origin, date and checksum", "Chapter 5"),
    ("Recommend crops and estimate yield", "Ranked list with reasons, and a yield range tested on past harvests", "Chapters 6, 7"),
    ("Use satellite data only if it is reliable", "Tested first. Left out of the yield, kept for field checks that passed a test", "Chapters 7, 8"),
    ("Give advice for one farm, not only a district", "My farm, with harvest, income, fertiliser, dates, weather and field view", "Chapter 4"),
    ("Help with sick plants", "Leaf scan for seven crops, including cotton and sugarcane", "Chapter 4"),
    ("Reach farmers who prefer to speak", "Voice and text helper in Marathi, Hindi and English", "Chapter 4"),
    ("Be open about limits", "A Data and limits page on the site, and this report", "Chapter 11"),
], [5.6, 7.8, 2.8], "Objectives and what was done.")
H2("Who it is for")
bullets(
    "**Farmers in Maharashtra** who decide what to sow and need dates, doses and weather for their own field.",
    "**Extension officers and Krishi Vigyan Kendra (KVK) staff** who advise them and want the district record at hand.",
    "**Family members** who help a farmer by using a phone for them.",
)
para("CropSense is a starting point for a decision. It does not replace a soil test, a KVK or an agriculture officer, and the site says so on the pages where it matters.")
picture("journey", "How the parts of the site follow the farming season.", 12)
H2("Scope")
table(["Included", "Not included"], [
    ("34 districts of Maharashtra", "Mumbai City and Mumbai Suburban, which have almost no farming"),
    ("30 crops: 20 field crops and 10 fruit, vegetable and spice crops", "Crops without a usable official record"),
    ("Usual yield with a range, from past harvests", "A forecast of this year's harvest"),
    ("Government support price, or the farmer's own price", "A live market price feed"),
    ("Published fertiliser doses, adjusted to a soil test", "Pesticide names and doses"),
    ("Hints from satellite images", "Soil nutrients, soil type or yield read from a satellite"),
], [8.1, 8.1], "What is inside and outside the project.")
H2("Services that already exist")
para("The government runs several digital services for farmers. CropSense does not try to replace them. What we aimed to add is the combination: official harvest history, a plan for one field, and an honest statement of error, in one place and in three languages.")
table(["Service", "What it offers", "What CropSense adds"], [
    ("Meghdoot (IMD, IITM and ICAR)", "Weather forecast and crop advice twice a week, by district and block", "Weather tied to the farmer's own sowing date, beside yield, income and fertiliser"),
    ("Kisan e-Mitra (Ministry of Agriculture)", "A voice chatbot, first made for questions on PM-KISAN", "Answers on crops, doses, dates and weather that must match the site's records"),
    ("MahaVISTAAR-AI (Government of Maharashtra)", "Advice, market prices, weather and scheme guidance in local languages", "The long official harvest record, the measured error, and a satellite check of one field"),
    ("Krishi-DSS (Ministry of Agriculture)", "A national map platform with satellite, weather and soil information", "One farmer and one field, in plain words"),
], [4.4, 5.6, 6.2], "Related government services, described from the public pages in the references. We did not test these services ourselves.")

# ---------- 2 history ----------
H1("From the first version to the present one")
H2("The first version")
para("The first version, finished on 2 December 2026, had four parts:")
bullets(
    "**Crop ranking.** A Random Forest model (70%) and a set of range scores (30%) ranked 13 crops for a point on the map.",
    "**Yield.** A LightGBM model predicted kilograms per hectare, blended with a greenness reading from Sentinel-2.",
    "**Field notes.** Google's Gemini wrote advice from the outputs of these models.",
    "**Leaf scan.** A MobileNetV2 model named one of 18 conditions for five crops.",
)
para("It covered Pune, Nashik, Ahilyanagar, Satara, Solapur, Sangli, Kolhapur and Latur. The pages worked, and the models reported high scores. Then we audited where the numbers came from.")
H2("What the audit found")
table(["First version", "Problem", "What we did"], [
    ("Crop model trained on a Kaggle table mixed with generated rows", "The table's rainfall scale did not match Maharashtra's. The stored accuracy of 74.8% measured the same mixture, not farms", "Replaced by a ranking from official district records"),
    ("Yield model trained on yields made by a formula", "Its R-squared of 0.97 measured how well it copied the formula, not real harvests", "Replaced by official harvests, tested on years not seen"),
    ("Greenness from Sentinel-2", "A correction needed since January 2022 was missing, so values were too low", "Corrected. Used only where a test showed it helps"),
    ("Eight districts inside a map box", "Most of the state was left out", f"{len(P['districts'])} districts with real boundaries"),
    ("One yield figure", "Looked more exact than it was", "A range, with the measured error shown"),
    ("AI notes from model outputs", "Built on yields and nutrients that were not real", "AI text only from official figures, with a check on numbers"),
    ("Leaf scan naming one disease", "The name was wrong about half the time in field photos", "Healthy, sick or not sure, with possible causes, and a new model for cotton and sugarcane"),
], [4.6, 6.2, 5.4], "Problems in the first version and the response to each.")
para("These faults could not be repaired in place, because the training data itself was the problem. We rebuilt the project on official data. The old files are kept in the legacy folder for reference, and the website does not load them.")
picture("then_now", "Districts covered by the first version and by the present one.", 9.5)
H2("How the project grew")
picture("timeline", "Main steps in 2026, by the date of each commit in the project's Git history.")
table(["Step", "What was added", "Why"], [
    ("Rebuild on official data", "34 districts, 30 crops, tested yield ranges, reasons for each rank, Data and limits page, three languages", "The first version could not be trusted"),
    ("My farm", "Harvest, income, fertiliser in bags, dates, weather, field view, plan in plain words", "District pages alone were correct but too general"),
    ("Field by latitude and longitude", "Type or paste a point, then mark a square of the farm's size around it", "Finding one field on a satellite picture is hard"),
    ("Mandi price", "Income at the farmer's own market price beside the government price, with steps to look up today's price", "The market often pays a different price"),
    ("Compare crops", "Two or three crops side by side for the same field", "The best match for a district is not always the best income"),
    ("Cotton and sugarcane leaf scan", "A new model trained and tested on 4,318 photos of the two crops, which can refuse other plants", "These are major crops of the state and the old model did not know them"),
    ("Field history and soil moisture", "Patches that are weak every year, pale leaves, a warning when the marked land is not farmland, soil moisture against ten past years", "Greenness today does not tell a farmer where a lasting problem is"),
    ("Schemes and news", "Nine schemes with sources, and state farm news in short summaries", "Farmers can miss money and deadlines"),
    ("Voice helper", "Spoken or typed questions and answers, with language buttons in the helper window", "Typing is hard for many users"),
    ("New design", "New home page, colours, icons, navigation and phone layout", "To look clear and serious, and to be easy to use outdoors"),
], [3.9, 7.1, 5.2], "Additions in order, after the first version.")

# ---------- 3 overview ----------
H1("System overview")
H2("Architecture")
para("CropSense is one website and one server. The farmer's browser shows the pages. The server, written in Python, works out the figures from files that it keeps on its own disk. Outside services are called only for things that change, such as the weather, or that are too large to store, such as satellite images.")
picture("architecture", "The parts of the system. Yellow boxes are outside services.")
para("This design has two benefits. The main figures need only our own server, with no database and no model file. And every figure about a crop comes from the same file, so the district page, My farm and the helper cannot disagree.")
H2("Technology used")
table(["Part", "Technology", "Why"], [
    ("Website", "React 18, TypeScript, Vite, React Router, i18next for languages", "One code base for phone and laptop, with checked types"),
    ("Maps", "Leaflet with Esri World Imagery for fields. District map drawn from the boundary file", "A satellite picture is needed to find a field"),
    ("Server", "Python, FastAPI", "The data work is in Python too, so tests can use the same code"),
    ("Data building", "pandas, NumPy, and LightGBM for the comparison", "Cleaning, testing and building the product file"),
    ("Satellite reading", "rasterio, pystac-client, Microsoft Planetary Computer", "Reads only the few pixels of one field, not whole images"),
    ("Leaf models", "EfficientNet-B0 run with ONNX Runtime, MobileNetV2 run with TensorFlow", "Both run on an ordinary processor"),
    ("Language and voice", "Google Gemini, and the browser's own speech recognition and voices", "Marathi and Hindi, with a free daily allowance"),
    ("Checks", "pytest, TypeScript compiler, browser runs", "To find mistakes after every change"),
], [3.0, 7.4, 5.8], "Main technologies.")
H2("What happens when a farmer opens My farm")
for x in (
    "The farmer enters a district, acres and a crop. The answers are stored in the browser, so they are there next time.",
    "The browser sends them to the server, which finds the official record for that district, crop and season.",
    "The server moves the district figure using the farmer's past harvests, then works out income, bags of fertiliser and dates. It stores nothing.",
    "In a second request, the server asks Open-Meteo for the weather at a point rounded to about 10 km, and applies fixed rules to it.",
    "If the farmer marks the field, the server reads the satellite pixels for it, compares them with nearby farmland and sends back coloured squares.",
    "If the farmer asks for a plan in words, the figures go to Gemini. The text comes back only if it passes a check on its numbers.",
):
    para(x, "List Number")
H2("Size of the project")
table(["Item", "Count"], [
    ("District, crop and season records", n(len(RECS))),
    ("Yearly harvest records behind them", n(clean["rows"])),
    ("Tables stored with a checksum", str(len(M))),
    ("Support prices, fertiliser doses and calendars typed from official documents", f"{len(G['prices'])} crops, {len(G['doses'])} doses, {len(G['calendar'])} calendars"),
    ("Government schemes", str(len(SCHEMES["schemes"]))),
    ("Automated tests", "72"),
    ("Languages", "3"),
], [9.7, 6.5], "The project in numbers.")

# ---------- 4 features ----------
H1("The website, feature by feature")
para("All pictures in this chapter are from the working site on 4 December 2026. The example farm is made up: five acres of gram in Latur, with invented harvests, price and costs. The official records, government prices, weather and satellite images in the pictures are real.")
H2("Home page")
para("The home page asks one thing, the district, and leads straight to a farm plan or to the helper. Below it are the four tools, the latest government news and a short statement of what the site can and cannot tell.")
picture("home_full", "The whole home page on a laptop.", 13.5, tallest=18.5)
H2("My district: finding crops")
para("The farmer answers three questions and can add a fourth:")
bullets(
    "**District.** From a list, by tapping the map, or with the phone's location. The district is worked out inside the phone, so the position is never sent to our server.",
    "**Season.** Kharif, rabi, summer, or year-round for sugarcane, fruit and turmeric.",
    "**Water.** Rain only, some irrigation, or assured irrigation.",
    "**Soil pH, optional.** It is printed on the Soil Health Card.",
)
picture("district_form", "Choosing a district, season and water source.", 14.5)
para("The list appears at once. Each crop has a match label, a yield range and its reasons, good and bad. With rain only, crops that farmers in that district normally irrigate are moved out of the list and named separately. If no crop can be supported by the records, the site says so.")
picture("district_cards", "Crops for Latur in the rabi season. Each tick or warning is a fact from the official record.", 15)
para("Under the list are two pieces of background: how green the district's farmland was in the last monsoon, and, for eight districts, the results of soil tests.")
picture("district_extra", "Season greenness and Soil Health Card results for Latur.", 15)
H2("One crop in detail")
para("Each crop opens to its full record: the range and how it was worked out, every official harvest on a chart, the area and its change, the state average, the irrigated share and the suitable soil pH. The same harvests are available as a table. A button carries the crop over to My farm.")
picture("crop_page", "Soybean in Latur. The shaded band is the expected range and the dashed line is the average it is built on. The harvest of the 2015-16 drought is among the lowest.", 14)
H2("My farm: the field and the crop")
para("Three answers are enough for a plan: the district, the acres and a crop. The crop list is the same ranking as on the district page, with the value of a usual harvest at the government price.")
picture("farm_form", "Choosing a field and a crop. The money is the usual harvest at the government price, before costs.", 13)
para("Everything else is optional and makes the plan fit the field better: the sowing date, up to three past harvests, the expected price, the costs, and the values on the Soil Health Card. Dates, prices and harvests are kept for each crop separately.")
picture("farm_more", "Optional details for the example farm.", 13, tallest=11.3)
H2("Compare crops")
para("A farmer who is not sure can put two or three crops side by side for the same field. The comparison uses the same calculation as the plan, and the plan does not change unless the farmer presses \"Plan this crop\".")
para("The page names the crop that leaves the most money in a middle year and in a poor year, but only when every crop has the same kind of figure. If one crop uses the farmer's own price and another the government price, it warns about that.")
picture("farm_compare", "Gram, jowar and safflower compared on the example farm, with example costs.", 12.5, tallest=16.5)
H2("This week")
para("The first part of the plan answers the question a farmer has most often: what should I do now?")
bullets(
    "**Work that is due**, from the season dates and the sowing date.",
    "**Alerts** for heavy rain, rain within three days, a dry week, heat and cold.",
    "**Seven days of weather**, with each day marked as fine to spray or not.",
    "**Rain since sowing**, against the same dates in the last ten years.",
    "**Soil moisture around the farm**, in the top layer and at root depth, against the same date in the last ten years.",
)
picture("farm_due", "This week for a second example: wheat in Nashik sown on 14 November. Watering and the second dose of nitrogen are due.", 13.5)
H2("Harvest, income and the mandi price")
para("The harvest is shown as a range for the whole field, in the unit the farmer sells. The text beside it explains how far the farmer's own harvests moved the estimate. Sales are shown for a poor, middle and good harvest. With costs entered, the page shows what is left and the harvest needed to break even.")
para("If the farmer types a market price, the government price stays beside it, so the difference is visible. We link to the price page of the Maharashtra State Agricultural Marketing Board and explain which number to read. We do not copy its prices, because its terms do not allow republishing.")
picture("farm_money", "Harvest and income for the example gram field, at the farmer's price and at the government price.", 13.5, tallest=13.3)
H2("Fertiliser and season dates")
para("The published dose is adjusted to the soil test and turned into kilograms and bags for the farmer's acres. One option uses DAP and one does not. The source and the region it was written for are named.")
picture("farm_feed", "Fertiliser for five acres of gram, adjusted to the example Soil Health Card.", 12.5)
picture("farm_dates_wheat", "Season dates for the example wheat field.", 14)
H2("The plan in plain words")
para("At the press of a button, Gemini rewrites the figures on the page as a short plan in the chosen language. The page warns that AI can make mistakes and that the figures above it count. The farmer's name and field position are not sent.")
picture("farm_plan", "A plan written from the page's figures for the example farm.", 13.5)
H2("My field from space: marking the field")
para("The farmer can tap the corners on a satellite picture, use the phone's location, or type a latitude and longitude. A pair copied from a map app can be pasted into the first box. Around a point, one press marks a square of the size of the farm.")
picture("field_mark", "Finding a field by latitude and longitude and marking a square of five acres. The point is an example near Latur.", 13.5, tallest=13.5)
H2("My field from space: green now")
para("The site reads the clear Sentinel-2 images of the last 75 days and compares the field with farmland within about a kilometre. Orange squares are clearly less green than the rest of the same field. The chart shows the field beside its neighbours.")
picture("field_green", "The check on real farmland near Jalna, with a square marked by us. About a third of it was clearly less green than the rest on 1 December 2026.", 11.5, tallest=17)
H2("My field from space: weak every year")
para("\"Look closer\" reads images since 2018 and asks a harder question: is a patch weak again and again? If so, the cause is more likely to be lasting, such as shallow soil, salt or standing water, than this year's sowing. The site then suggests two spots for soil samples, A in the weak patch and B where the crop does well.")
picture("field_years", "The same land near Jalna. The red patch was weak in most of 17 green seasons since 2018.", 12.5)
H2("My field from space: pale leaves")
para("The last view looks for leaves that are paler than farmland nearby that is just as green. Pale leaves can mean a lack of nitrogen, but also dry soil, standing water or disease. The page therefore gives three things to check by hand before buying fertiliser.")
picture("field_pale", "Marked farmland near Nandurbar. About 37% looked paler than it should in two clear images.", 12.5)
para("If the marked land is mostly buildings, water or trees, the site asks the farmer to check the corners and does not offer the closer look.")
picture("field_land", "A village near Nashik, marked on purpose. The site says that it does not look like farmland.", 12)
H2("Leaf scan")
para("The farmer picks the crop and photographs one leaf. The answer is one of three: the leaf looks healthy, it looks sick, or the site is not sure. A sick leaf gets up to three possible causes, with symptoms, prevention and care taken from a named source. Unless the leaf looks healthy, the page says to show it to a KVK or agriculture officer before spraying. It never names a pesticide.")
picture("leaf_cane", "A sugarcane leaf with red rot, from the photos kept aside for testing. The answer is right.", 11.5, tallest=17)
para("The scan knows cotton, sugarcane, tomato, potato, maize, apple and bell pepper. It can refuse a photo. Below, a cotton leaf was sent in while sugarcane was picked.")
picture("leaf_refused", "The scan refuses a leaf that is not the picked crop.", 12)
para("It also makes mistakes, and we show one here on purpose. The leaf in the next figure has bacterial blight. The model saw that it was sick but called it leaf reddening.")
picture("leaf_cotton", "A wrong name for a sick cotton leaf: the true condition was bacterial blight. This is why the page speaks of the closest match and sends the farmer to an officer.", 11.5, tallest=17)
H2("Schemes and news")
para("The page has two parts. One is a list of nine schemes, each with what it gives, who can get it, what to do, and links to apply and to the source. The other is farm news from Mahasamvad, the state government's own news site. Gemini sorts and shortens each press release, and the original is always linked. News can be filtered by topic and district.")
picture("news_top", "Schemes and news on a laptop.", 13.5, tallest=17)
H2("Ask: the voice and text helper")
para("The yellow button is on every page. The farmer taps it, speaks or types, and hears or reads a short answer. If a farm is saved in My farm, the helper knows its crop, acres and sowing date. The language of the question and the answer is chosen with three buttons inside the window, so there is no doubt about which language will come back.")
row_of(["phone_ask_start", "phone_ask_en", "phone_ask_mr"], "The helper on a phone: the first screen in Marathi, an answer in English and an answer in Marathi, for the example farm.", 5.1)
para("The helper looks things up in the site's records before it answers. It may not invent a dose, price or date. Chapter 6 explains how this is checked.")
H2("Three languages, phones and weak connections")
para("Every page works in English, Hindi and Marathi. The site can be installed like an app, and crop lists that were opened before can be seen again without a connection.")
row_of(["phone_home_mr", "phone_farm_mr", "phone_money_mr"], "The site in Marathi on a phone: home, this week's work, and harvest and income.", 5.1)
row_of(["phone_district_hi", "phone_ask_hi", "phone_news_mr"], "The crop list for Nagpur and a question on the loan waiver in Hindi, and the schemes page in Marathi.", 5.1)
H2("Data and limits")
para("This page is part of the product. It says what to keep in mind, how each figure is worked out, how well the estimates did in tests, how many crops each district has, and where the data came from.")
picture("data_page", "The top of the Data and limits page.", 13.5, tallest=14.5)

# ---------- 5 data ----------
H1("Data sources and provenance")
H2("Rules we followed")
bullets(
    "**Government tables first.** Scientific sources are used for what the government does not publish.",
    "**No Kaggle data and no generated yields** in the product. An automated test checks this.",
    "**Keep the original.** The Maharashtra rows of each table are saved before any cleaning.",
    "**Name the source where the figure is shown**, with the page number where there is one.",
    "**If no source exists, say so** instead of filling the gap.",
)
picture("pipeline", "From the official tables to the website.")
H2("Tables behind the district figures")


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
    ("modis_ndvi", "Season greenness", "MODIS MOD13A1 vegetation index (NASA), limited to farmland with WorldCover (ESA)"),
    ("soil_health", "Soil test results, 8 districts", "Soil Health Card nutrient status. Ministry of Agriculture; table compiled by the team"),
    ("boundaries", "District map", "geoBoundaries India, district level"),
    ("climate", "Tests only: normal and seasonal rain", "NASA POWER monthly rainfall and temperature"),
    ("cost_of_cultivation", "Stored, not used", "Cost of Cultivation. DES. It ends in 2021-22"),
]
table(["Used for", "Dataset and publisher", "Years", "Rows"],
      [(use, name, yrs(k), n(M[k]["rows"])) for k, use, name in SRC], [4.0, 7.7, 2.9, 1.6],
      "Tables stored with the project. Rows are for Maharashtra after filtering.", right=(3,))
H2("Documents behind My farm")
para(f"Support prices, doses and dates are published as announcements and bulletins, not as tables. We read {len(G['sources'])} documents and typed the figures by hand into one file, farm_guide.json, with the source of each entry.")


def titles(*keys):
    return ". ".join(f"{G['sources'][k]['title']}, {G['sources'][k]['publisher'].split(',')[0]}" for k in keys)


table(["Used for", "Source"], [
    ("Support prices", titles("msp_kharif", "msp_rabi", "frp")),
    ("Fertiliser doses", titles("icar_kharif", "icar_rabi", "cotton_state") + ". Research recommendations of PDKV Akola (2017, 2020, 2021 and 2023) and MPKV Rahuri (2021-22)"),
    ("Dates for the season", titles("icar_kharif", "icar_rabi")),
    ("Reading a soil test", titles("iiss", "soil_adjust")),
], [4.0, 12.2], "Documents read by hand. The references give their addresses.")
H2("Services read live")
table(["Service", "What is read", "When"], [
    ("Open-Meteo forecast", "Seven days of rain, temperature and wind", "When My farm or the helper needs it, kept for an hour"),
    ("Open-Meteo archive", "Daily rain, and ERA5-Land soil moisture, for this and the last ten years", "The same, kept for 12 hours"),
    ("Copernicus Sentinel-2 Level-2A", "Red, near-infrared and red-edge light at 10 to 20 metres, with the cloud mask", "When the farmer checks a field"),
    ("ESA WorldCover 2021", "Which pixels around the field are farmland", "When the farmer checks a field"),
    ("Esri World Imagery", "Pictures for the map", "When the map is open"),
    ("Mahasamvad, Government of Maharashtra", "Press releases", "About every three hours"),
    ("Google Gemini", "Wording of plans, news summaries, the helper and its voice", "When asked, or when new releases arrive"),
], [4.6, 7.0, 4.6], "Outside services. Sentinel-2 and WorldCover are read through Microsoft Planetary Computer.")
H2("Photos behind the leaf scan")
table(["Crop", "Collection", "Made by", "Licence"], [
    ("Sugarcane", "Sugarcane Leaf Disease Dataset, 2022", "S. Daphal and S. Koli, Savitribai Phule Pune University", "CC BY 4.0"),
    ("Cotton", "SAR-CLD-2024", "P. Bishshash and others, Daffodil International University, Bangladesh", "CC BY 4.0"),
    ("Other plants, to teach the model to refuse", "MH-SoyaHealthVision, 2024, and photos from the two collections below", "S. Shinde and V. Attar, COEP Technological University", "CC BY 4.0"),
    ("The five older crops", "PlantDoc, 2020", "D. Singh and others", "CC BY 4.0"),
    ("The five older crops", "PlantVillage, 2015", "D. Hughes and M. Salathe", "CC BY-SA 4.0"),
], [3.6, 4.8, 5.4, 2.4], "Photo collections. Their makers are credited on the site as the licences ask.")
row_of(["leaf_samples_sugarcane"], "Sugarcane conditions the scan knows. Test photos by Daphal and Koli, CC BY 4.0, cropped.", WIDTH)
row_of(["leaf_samples_cotton"], "Cotton conditions the scan knows. Test photos by Bishshash and others, CC BY 4.0, cropped.", 12.5)
H2("Schemes")
para(f"The nine schemes were collected from government pages and checked by hand on {int(SCHEMES['checked'][8:])} December 2026. Each carries its source, such as Mahasamvad, the Press Information Bureau, myScheme or the scheme's own portal. Appendix D lists them. Rules and deadlines change, so this list must be checked again before each season.")
H2("How a figure can be traced")
para("The file data/official/manifest.json records the publisher, web page, row count, years, download time and SHA-256 checksum of every table. A checksum is a fingerprint: if one digit in the file changes, the fingerprint changes, and an automated test fails.")
para("For example, the 5.4 quintals per acre shown for soybean in Latur is the plain average of seven yearly figures. They are listed on the crop's page, and they can be found again in the stored ministry table and in the same table on the India Data Portal.")
H2("What to know about the sources")
bullets(
    "The ministry, census and horticulture tables were downloaded from the India Data Portal of the Indian School of Business, which republishes government tables. We did not download them from the ministry's own site.",
    "We compared the two yield tables where they overlap, about 6,700 rows. They agree exactly. DES records cotton in bales of 170 kg, so we convert it.",
    "The ECOCROP values come from a copy kept by the OpenCLIM research project.",
    "The Soil Health Card table was compiled by the team in the first version. We have not checked it again against the portal.",
    "The monsoon of 2025 is missing from the host's MODIS archive. The usual greenness is therefore based on the other seasons since 2016.",
)
H2("Coverage")
para(f"The site covers every district except Mumbai City and Mumbai Suburban, with {len(RECS)} combinations of district, crop and season.")
picture("season_records", "Number of district and crop combinations in each season.", 13)
lowest = sorted(cover.items(), key=lambda x: x[1])
para(f"Coverage is thinnest in the Konkan and the far east: {lowest[0][0]} has {lowest[0][1]} crops. Fewer crops are widely grown there, and the records are thinner. A crop is left out when the records cannot support it, so a missing crop is not proof that it cannot grow.")
picture("coverage_map", "Number of crops shown in each district. Darker means more.", 13, alt="Map of Maharashtra with the number of crops in each district")
picture("yield_maps", "Usual yield of four crops in quintals per hectare, from the records behind the site. Blank districts have too little of the crop, or a record that repeats the same figure.", 14.5)

# ---------- 6 method ----------
H1("Methods")
H2("Cleaning the harvest records")
bullets(
    f"We keep records of at least {clean['min_area_ha']} hectares. This leaves {n(clean['rows'])} yearly records, one for each district, crop and season.",
    f"**Impossibly high values are left out.** {clean['outliers']} records are more than four times the usual state yield and are excluded from the averages.",
    "**Very low values are kept.** Our first rule removed them too. They cluster in drought years, above all 2015-16, so they are crop failures and not mistakes. Removing them made the averages too hopeful.",
    f"**Repeated values are marked.** In {n(clean['copied'])} records the yield is the same as the year before to the kilogram. These are carried forward, not measured, so we do not test against them. Where one figure fills most of the recent record, the site shows it as a rough guide without a range. This affects {len(standing)} of {len(frecs)} field-crop entries, nearly all in summer.",
)
H2("Estimating the yield")
para(f"For the {len(field_crops)} field crops, the estimate is the plain average of the district's harvests from {years[0]} to {years[1]}:")
formula("usual yield = sum of the yearly yields ÷ number of years")
para("A crop appears only if it has at least three harvests in those seven years and one since 2022-23. We also tried a median, the last harvest, a mix with the state average, and machine learning. Chapter 7 compares them.")
para("The range comes from the same test. For each crop and season we look at how far real harvests strayed from this kind of average, and take the span that held the middle 80%. A crop with fewer than 60 tested cases uses the figure for all crops in that season.")
para(f"For the {len(hort)} horticulture crops ({names_of([x['id'] for x in hort])}) no recent district yield is published. The site shows the five-year Maharashtra average, says so, and gives no district range.")
H2("Ranking the crops")
para("Each crop gets a score out of 100 from four parts:")
table(["Part", "Weight", "What it measures"], [
    ("Established locally", "40%", "Share of the season's crop area in the district, on a scale where 20% or more scores full marks"),
    ("Yield", "25%", "District yield against the Maharashtra average. 60% of it or less scores zero, 140% or more scores full marks"),
    ("Steadiness", "20%", "Share of the last ten recorded years with at least 75% of the usual yield"),
    ("Water fit", "15%", "Whether the share of the crop that farmers irrigate suits the water the farmer has"),
], [3.6, 1.8, 10.8], "The four parts of the score.", right=(1,))
picture("score_parts", "How the scores for Latur in rabi add up, for a farmer with some irrigation. The number after each part is the most it can give. Gram yields less than the state average but is grown almost everywhere in the district.", 14.5)
para("A soil pH outside the FAO limits halves the score. Where a crop has no district yield or no measured harvests, the missing parts score a neutral half. A score of 70 or more is called a strong match, and 50 or more a good match. **We chose these weights by judgement.** Chapter 7 shows how much the list depends on them.")
H2("Working out a farm's harvest")
para("Each harvest the farmer enters is compared with the district's harvest in the same year, so a drought year does not count against the farm. Where that year has no district figure yet, the average is used. The estimate then moves part of the way towards the farm's own level:")
formula("weight = n × 0.35² ÷ (n × 0.35² + 0.25²), where n is the number of harvests")
para("This gives 66% with one harvest, 80% with two and 85% with three. One season can be luck, so it never moves all the way. A total failure counts as a quarter of the district figure. An entry of more than four times the district yield is left out, and the farmer is asked to check it.")
fs = made["farm_steps"]


def per(kg):
    return f"{kg / 247.105:.1f}"


picture("farm_steps", f"The estimate for gram in Latur in quintals per acre, as an example farmer adds harvests of 5.2, 4.6 and 4.4. Dots are the estimate and bars the range. The first harvest is high against a poor district year, so it lifts the estimate from {per(fs[1][1])} to {per(fs[2][1])}. Later ones pull it back a little and narrow the range.", 14.5)
para("The range is wider than the district's, because one farm varies more than a whole district. We assumed that farms differ from their district by about 35%, and that one farm's luck moves its harvest by about 25% from year to year. **These two values are our judgement, not a measurement.**")
H2("Income")
para("Income is the harvest times the price, minus the costs the farmer enters. The price is the Minimum Support Price for the current season, or the Fair and Remunerative Price for sugarcane, unless the farmer types their own. Official yields are in lint for cotton and milled rice for rice. Farmers sell seed cotton and paddy, so we count three times the lint and one and a half times the milled rice.")
H2("Fertiliser")
para("The calculation has four steps. The example is five acres of gram in Latur, with the soil values used in chapter 4.")
ex = farm.fertiliser("gram", "Rabi", "limited", "Latur", 5, {"n": 165, "p": 14, "k": 410})
gen, adj, word = ex["dose"]["general"], ex["dose"]["adjusted"], ex["ratings"]
NAME = {"urea": "urea", "dap": "DAP", "ssp": "single super phosphate", "mop": "muriate of potash"}


def bag(o):
    return ", ".join(f"{NAME[k]} {v['kg']} kg ({v['bags']} bags)" for k, v in o.items())


table(["Step", "Rule", "Example"], [
    ("1. Published dose", "For the crop, season and water source. The farmer's own region first, then the whole state, then another region, which is marked clearly", f"{gen['n'][0]} : {gen['p'][0]} : {gen['k'][0]} kg of N, P2O5 and K2O per hectare, for the whole state"),
    ("2. Read the soil test", "Nitrogen is low below 280 and high above 560 kg per hectare. Phosphorus: 10 and 25. Potassium: 120 and 280", f"Nitrogen {word['n']}, phosphorus {word['p']}, potassium {word['k']}"),
    ("3. Adjust", "30% more for a nutrient that is low, 30% less for one that is high", f"{adj['n'][0]} : {adj['p'][0]} : {adj['k'][0]} kg per hectare"),
    ("4. Turn into bags", "Urea has 46% N. DAP has 18% N and 46% P2O5. Single super phosphate has 16% P2O5. Muriate of potash has 60% K2O. Urea bags are 45 kg, others 50 kg", f"With DAP: {bag(ex['with_dap'])}"),
], [3.2, 7.4, 5.6], "From the published dose to bags for the field.")
H2("Season dates")
para("Dates are counted from the sowing date, using the timings published by ICAR. A step tied to a growth stage, such as flowering, is shown without a date. A step stays on the list for two days after its date. If the sowing date is outside the advised window, the page says so.")
picture("sowing", "Advised sowing windows used by the site, from the ICAR advisories for Maharashtra. Crops without a water source have one window for all farms.", 14.5)
H2("Weather and soil moisture")
table(["Message", "Rule"], [
    ("Heavy rain", "64.5 mm or more in one day, the India Meteorological Department's limit for heavy rain"),
    ("Rain is close: hold fertiliser and spray", "5 mm or more on one of the next three days"),
    ("Dry week", "Less than 5 mm in seven days"),
    ("Heat, cold", "40 °C or more, 10 °C or less"),
    ("Fine to spray", "Less than 1 mm that day, less than 5 mm the next day, and wind under 15 km an hour"),
    ("Soil drier than usual", "At least 8 of the last 10 years were wetter on the same date"),
    ("Soil wetter than usual", "At most 2 of the last 10 years were wetter on the same date"),
], [4.6, 11.6], "The weather rules. They are fixed and the same for everyone.")
para("Soil moisture comes from ERA5-Land, a weather model for squares about 10 km wide. It is read for the top 7 cm and for 7 to 28 cm. It is hidden if the newest value is more than 14 days old or fewer than 8 past years are known. It does not know about the farmer's own watering, and the page says so.")
H2("Field view")
para("Healthy leaves absorb red light and reflect near-infrared light. The usual measure of greenness, NDVI, compares the two:")
formula("NDVI = (near infrared − red) ÷ (near infrared + red)")
bullets(
    "Images of the last 75 days are used, at most eight. Pixels marked as cloud, shadow, haze or water are dropped.",
    "Since 25 January 2022 the images carry an offset of 1,000 that must be taken off first. The first version of the project missed this.",
    "The field is called weaker if it is less green than three quarters of the farmland within a kilometre, and greener if it is greener than three quarters.",
    "Inside the field, a square is orange when its NDVI is more than 0.1 below the middle value of the field.",
    "A warning appears if at least 30% of the marked area is built-up, 30% is water or 60% is trees on the WorldCover map.",
)
H2("Weak every year and pale leaves")
para("For **weak every year** we read up to three images for each green season since 2018: from 25 September to 10 November for monsoon crops, and from 10 December to 10 February for winter crops. A season counts if the field's middle NDVI is at least 0.35. A 20-metre square is weak in a season if it is at least 0.05 below the middle of the field. It is marked if that happened in at least 70% of the seasons, and at least six seasons are needed.")
row_of(["satellite_seasons"], "Farmland around the Jalna example in October and November of eight years, 2.2 km wide. White is cloud, shadow or haze. The small square is the marked field.", 14.5)
row_of(["satellite_field"], "The same field close up in each season with clear images. The lower left corner is paler than the rest in most of them, and this is the patch the site marks. \"Winter 2018\" means December 2018 to February 2019.", 14.5)
para("**Pale leaves** uses the red edge, the narrow band between red and near-infrared, which reacts to the green pigment in leaves. A square is marked when its red-edge reading is in the lowest tenth of farmland nearby that is equally green. It must be marked in two clear images, because haze in one image can look the same.")
H2("Leaf scan")
picture("leaf_flow", "Which model reads a photo, and what the farmer sees.", 14.5)
para("**Cotton and sugarcane** use a model we trained for this project. It starts from EfficientNet-B0, a network that had already learned from everyday photos, and was trained further on leaf photos. It has 13 classes: five for sugarcane, seven for cotton and one for other plants.")
table(["Part", "Photos", "Used for"], [
    ("Training", "2,724", "Learning. Rotated, cropped, blurred and recoloured at random, to be like photos from many phones"),
    ("Tuning", "648", "Choosing the best round and the level at which an answer counts as sure"),
    ("Test", "946", "Measured only with the finished model. The results in chapter 7 are from these"),
    ("Other plants", "960", "Teaching and testing the model to refuse leaves it does not know"),
], [3.0, 2.2, 11.0], "Photos used for the cotton and sugarcane model.", right=(1,))
bullets(
    "**No near-copies across parts.** Many photos show the same leaf seconds apart. If one is used for training and its twin for testing, the score is too good. We kept cotton photos together when they were taken less than 10 seconds apart, and sugarcane photos when they looked almost the same to another network.",
    "**Training** ran for 10 rounds and then 4 more on a laptop graphics card, with pauses to let it cool.",
    "**Being sure.** A clear answer is given only if its chance is at least 80%. The photo is refused if the chance that it shows the picked crop is below 50%.",
    "**Photos are prepared the same way** in testing and on the site: the middle square, 256 pixels wide.",
)
para("**The five older crops** use the MobileNetV2 model of the first version. Its answers changed: it now says healthy, sick or not sure, lists possible causes, and looks only at the crop the farmer picked.")
H2("News")
para("The server asks Mahasamvad for new press releases about every three hours. Gemini marks which ones matter to farmers, gives each a topic and a district, and writes a title and a short summary in three languages. A summary is dropped if it contains an amount that is not in the release. The check understands units in all three languages, because 1.44 lakh and 1.44 crore share their digits but are not the same amount. Text with letters of the wrong script or broken vowel signs is dropped too.")
H2("The helper and the checks on AI text")
picture("helper_flow", "How a question is answered.", 14.5)
table(["Rule", "How it is kept"], [
    ("Figures come from the records", "The helper can look up crops in a district, one crop's record, fertiliser and steps, support prices, weather and news. The schemes are always in front of it"),
    ("No made-up amounts", "An answer with an amount that is not in the records, the farm details or the question is thrown away"),
    ("No pesticide names or doses", "It is told never to give one, and to send the farmer to a KVK"),
    ("No false urgency", "If the sowing date is unknown, it is told not to say that a step is due"),
    ("Readable script", "Text with letters of another script or broken vowel signs is rejected"),
    ("No endless waiting", "An answer may take at most 45 seconds over all models, then a clear message appears"),
    ("Fair use", "One visitor can ask 30 questions in 10 minutes, so one person cannot use up the free daily limit"),
], [4.6, 11.6], "Rules for the helper.")
para("Speech is read by the browser's own recogniser where there is one, and otherwise by the server through Gemini. The same holds for reading answers aloud. The plan in My farm follows a similar number check. These checks catch wrong numbers and broken text. They cannot catch a wrong sentence with correct numbers.")

# ---------- 7 results ----------
H1("Results")
H2("How accurate are the yield estimates?")
para(f"We tested the method as if we had used it in the past. For each year from {EV['years'][0]} to {EV['years'][1]} we used only harvests from at least {EV['lag_years']} years earlier, because official figures arrive late. We then compared the estimate with the real harvest. This gave {n(EV['cases'])} cases.")
picture("methods", "Typical error of each method on harvests it had not seen. For each crop we take the middle error, then average over the crops. Shorter is better.",
        alt="Bar chart of typical error by method. The seven-year average is lowest.")
para(f"The seven-year average had the lowest error. About half of its estimates ({p0(met['mean']['within_25pct'])}) were within 25% of the real harvest. The machine-learning model, given the same past yields plus area and normal rainfall, did not beat it. With one harvest a year for each district and crop, there is little more to learn from these tables. We prefer the average because anyone can check it with a pencil.")
H2("Does the range hold?")
para(f"We rebuilt the range for each year from earlier years only, and counted how many harvests fell inside. The result was {p1(rng['measured_pct'])} of {n(rng['cases'])} cases, against a target of {rng['target_pct']}%.")
picture("range", "Share of harvests that fell inside the range, by harvest year (15-16 is 2015-16).", alt="Column chart by year with a line at the 80% target. 2015-16 is far below it.")
para(f"In the {bad_year} drought only {p0(rng['by_year'][bad_year])} of harvests fell inside. The range describes ordinary variation, not a disaster year, and the site says so.")
H2("Which crops are most predictable?")
good = sorted([e for e in EV["per_crop"] if e["cases"] >= 100], key=lambda e: e["median_ape"])


def fmt(e):
    return f"{short(e['crop']).lower()} ({e['season'].lower() if e['season'] != 'Annual' else 'year-round'}, {p0(e['median_ape'])})"


para(f"Among crops with at least 100 cases, the most predictable are {fmt(good[0])}, {fmt(good[1])} and {fmt(good[2])}. The least predictable are {fmt(good[-1])}, {fmt(good[-2])} and {fmt(good[-3])}.")
picture("crop_error", "Typical error for each crop and season with at least 60 tested harvests.", 13, tallest=16.5)
H2("Is the ranking stable and sensible?")
bullets(
    f"**Changing the weights.** We changed each weight at random by up to half, {RK['weight_trials']} times, for {RK['season_lists']} kharif and rabi lists. The top crop stayed the same {p0(RK['top1_unchanged_pct'])} of the time, and the top three overlapped by {p0(RK['top3_overlap_pct'])}.",
    f"**Looking back.** We ranked crops using only harvests up to 2017-18 and checked what happened next. Of the top five crops in each list, {p0(top5['still_grown_pct'])} were still being grown in 2022-23 to 2024-25, against {p0(rest['still_grown_pct'])} of the others. {p0(top5['yield_at_or_above_state_pct'])} yielded at least the state average, against {p0(rest['yield_at_or_above_state_pct'])} of the others.",
)
para("The second check is partly circular, because the score rewards crops that are already widely grown. It shows that the list agrees with what farmers do. It does not show that following the list raises income.")
H2("Can satellite images improve the yield estimate?")
para("We measured the greenness of farmland in every district from NASA's MODIS images for 2000 to 2026. We then adjusted each estimate by how green the season was, with the adjustment learned only from earlier years.")
table(["Season", "Cases", "No adjustment", "With rainfall", "With satellite", "With both"],
      [(s, n(sat[s]["cases"]), *[p1(sat[s][k]["median_ape"]) for k in ("mean", "rain", "ndvi", "both")]) for s in ("Kharif", "Rabi")],
      [2.7, 2.3, 2.9, 2.8, 2.8, 2.7], "Typical error with and without season readings, 2012-13 to 2024-25.", right=(1, 2, 3, 4, 5))
g = {s: sat[s]["ndvi_gain_log_err"] for s in ("Kharif", "Rabi")}
para(f"The gain from satellite data was small. On the log scale it was {g['Kharif'][0]:.3f} in kharif (95% interval {g['Kharif'][1]:.3f} to {g['Kharif'][2]:.3f}) and {g['Rabi'][0]:.3f} in rabi ({g['Rabi'][1]:.3f} to {g['Rabi'][2]:.3f}). Both intervals include zero, so we cannot say that it helps. A reading taken during the season also comes too late to help a farmer choose what to sow.")
para(f"We therefore keep satellite data out of the yield estimates. On the district pages it only shows how the last monsoon looked. In 2026, {sat_cls['above']} districts were greener than usual, {sat_cls['normal']} were about normal and {sat_cls['below'] or 'none'} were below normal.")
picture("season_signal", "Greenness of farmland from late July to October. Left: 2026 against the usual for each district. Right: three districts over the years. Monsoon 2025 is missing from the archive. Ratnagiri and Sindhudurg have too little mapped farmland for a fair reading.")
H2("Do the closer field checks mean anything?")
para(f"A pattern in a satellite image can be chance. We tested both checks at {weak['places']} places: Latur, Akola, Baramati, Kolhapur, Jalna, Nashik, Solapur, Nandurbar, Wardha, Parbhani and Bhandara. Farmland there was cut into squares the size of a field.")
bullets(
    f"**Weak every year.** We marked patches using some seasons and looked at them in later seasons. Of {n(weak['fields'])} field squares, {weak['with_patch_pct']}% had a marked patch, {n(weak['patches'])} patches in all. {weak['weak_again_pct']}% were weak again, against {weak['any_patch_pct']}% of all patches.",
    f"**Pale leaves.** We marked patches in two images and looked at a third. {pale['pale_again_pct']}% were pale again, against {pale['any_patch_pct']}% of all patches, over {pale['triples']} sets of images and {n(pale['patches'])} marked patches.",
)
picture("field_check", "How often a marked patch was found again, against any patch.", 14)
para("So the marks show something real about the field, and they do far better than chance. They do not say what the cause is. We had no soil samples or leaf tests to compare with.")
H2("How good is the leaf scan on cotton and sugarcane?")
picture("leaf_results", "Test photos for which the model's first choice was the right condition. These photos were never used for training or tuning.")
table(["", "Sugarcane", "Cotton"], [
    ("Test photos", n(cane["photos"]), n(cotton["photos"])),
    ("Right condition, first choice", f"{cane['right_condition']} ({pct(cane['right_condition'], cane['photos'])})", f"{cotton['right_condition']} ({pct(cotton['right_condition'], cotton['photos'])})"),
    ("Sick leaves called sick", f"{cane['sick_right']} of {cane['sick']}", f"{cotton['sick_right']} of {cotton['sick']}"),
    ("Healthy leaves called healthy", f"{cane['healthy_right']} of {cane['healthy']}", f"{cotton['healthy_right']} of {cotton['healthy']}"),
    ("Healthy leaves answered \"not sure\"", str(cane["healthy_unsure"]), str(cotton["healthy_unsure"])),
    ("Right disease among the causes shown", f"{cane['named_listed']} of {cane['said_sick']}", f"{cotton['named_listed']} of {cotton['said_sick']}"),
], [7.0, 4.8, 4.4], "Test results. From the third row on, they are as the farmer would see them, with the \"not sure\" answer in use.", right=(1, 2))
jas = cotton["by_condition"]["Jassid damage"]
mos = cane["by_condition"]["Mosaic"]
para(f"The model also refused {REFUSED} of {OTHERS} photos of other plants.")
para(f"Two weak points are clear. Jassid damage in cotton was named in only {jas['right']} of {jas['photos']} photos. It was most often taken for leaf reddening, which can look similar, because jassids also turn leaves red. Sugarcane mosaic was named in {mos['right']} of {mos['photos']}, and {mos['mistaken_for']['Healthy']} were taken for healthy leaves.")
para("**These scores are from photos of the same collections that the model learned from.** The cotton photos were taken in Bangladesh. A new field, phone or variety can give worse results, so the site calls the scan a trial.")
H2("How good is the leaf scan on the older five crops?")
para("We ran the older model on the 55 field photos in its stored test set, 46 of sick leaves and 9 of healthy ones.")
table(["", "All photos", "Clear answer given"], [
    ("Photos", "55", "27"),
    ("Sick leaves called sick", "43 of 46", "24 of 25"),
    ("Healthy leaves called healthy", "7 of 9", "2 of 2"),
    ("Right disease, first choice", "21 of 46", "12 of 25"),
    ("Right disease among the first three", "36 of 46", "19 of 25"),
], [7.4, 3.2, 4.2], "The older model on field photos, without naming the crop. An answer is clear when the model's confidence is 60% or more.", right=(1, 2))
para("When the farmer picks the crop, the model has fewer conditions to choose from. It then gave a clear answer for 44 of the 55 photos. 41 of these were right about sick or healthy, and the right disease was named for 22 of 37 sick leaves. So it tells sick from healthy well, but names the right disease only a little more than half the time.")
H2("How much of My farm is covered?")
para(f"We looked for official prices, doses and dates for all {len(RECS)} combinations of district, crop and season. Where none was found, the page says so and points to the Soil Health Card or the KVK.")
table(["My farm can show", "Share of combinations"], [
    ("Likely harvest", "100%"),
    ("A government price", has["price"]),
    ("A published fertiliser dose, from any region", has["dose"]),
    ("A dose for the farmer's own region or the whole state", has["own"]),
    ("At least one dated or staged step", has["dates"]),
], [10.0, 4.4], "Coverage of My farm for a farmer with some irrigation.", right=(1,))

# ---------- 8 tried ----------
H1("What we tried and left out")
para("Some ideas sounded good and failed a test, or could not be done properly. We list them because knowing what does not work is also a result.")
table(["Idea", "What we found", "Decision"], [
    ("Machine learning for yield", f"Typical error {p1(met['ml']['median_ape'])} against {p1(met['mean']['median_ape'])} for a plain average", "Not used"),
    ("Satellite greenness in the yield estimate", "The gain was small and may be chance", "Used only to describe a season"),
    ("Separate water and nitrogen maps of a field", "They ranked fields 94 to 96% the same as the plain greenness map, so they would have repeated it under a new name", "Dropped"),
    ("Leaf water from satellite", "It did not follow soil moisture well enough to say where to water", "Soil moisture from a weather model instead, for the area"),
    ("Soil wetness from radar", "It agreed with the weather model only moderately, with a correlation of about 0.4 to 0.6", "Dropped"),
    ("Nitrogen amount or soil type from satellite", "We have no measurements to check it against", "Replaced by a hint about pale leaves"),
    ("Live mandi prices on the site", "The state marketing board's terms do not allow republishing. The national service needs a registered key that makes its owner responsible for all use", "A link, and steps to enter the price"),
    ("Government cost data for profit", "It ends in 2021-22 and is too old", "The farmer enters their own costs"),
    ("Soybean in the leaf scan", "Photos are ready, but we stopped at two crops to limit the heat and time on a laptop", "Left for later"),
], [4.4, 7.6, 4.2], "Ideas tested or considered and not used.")

# ---------- 9 testing ----------
H1("Testing")
H2("Automated tests")
para("The project has 72 automated tests, and all of them pass. They run with one command and are repeated after every change.")
table(["Group", "Examples of what is checked"], [
    ("Data and district pages", "Every stored file matches its checksum. No Kaggle or generated data is in the product. Each estimate equals the average of the official figures. Every district, season and water choice gives a valid answer. Well-known cropping patterns appear"),
    ("My farm", "Harvests move the estimate part of the way. A failed harvest counts and a typing slip does not. The bags contain the nutrients of the dose. A dose from another region is marked. Comparing crops gives the same figures as one plan. Every crop in every district gives a plan"),
    ("Field, soil, news and helper", "A patch weak in most seasons is found, and cloudy seasons give no answer. Amounts are read with their units in three languages. Invented figures and garbled words are caught. Every scheme is complete in three languages with a source. A slow service ends in a clear message. The site has the same texts in all three languages"),
    ("Leaf scan", "Every condition has advice in three languages. A blank picture and another plant are refused. The scores shown on the site match the test file"),
], [4.0, 12.2], "What the automated tests cover.")
H2("Tests in the browser")
bullets(
    "We opened the pages at phone and laptop width and in all three languages.",
    "Location was tested with simulated positions inside and outside the covered area.",
    "The satellite check was run on farmland in several districts, and on a city, a village and a cloudy area.",
    "The weather, news, AI plan and helper were run against the live services.",
    "A question spoken by a computer voice in Marathi was recognised word for word on the server route.",
)
para("**Not tested:** real farmers' voices, a noisy field and local dialects. On a phone the microphone also needs a secure (HTTPS) address, which our test setup does not have.")
H2("Problems found and fixed")
table(["Problem", "Fix"], [
    ("Low harvests in drought years were removed as mistakes, so averages were too hopeful", "Only impossibly high values are removed"),
    ("The farm range was too narrow before any harvest was entered", "The range now includes how much farms differ"),
    ("The helper gave fertiliser advice for \"this week\" without knowing the sowing date", "A rule and a test: no step is called due without a date"),
    ("One news summary had a broken Marathi word", "A check for loose vowel signs, which also guards the helper"),
    ("The helper could take more than 25 seconds when the main models had used their free limit", "Lighter models stand by, and there is a limit on waiting"),
    ("The closer look was offered for villages and lakes", "Hidden when the land is not farmland"),
    ("A crash when moving between pages, and a map that covered the menu", "Fixed in the page code"),
    ("Leaf photos stayed on the server after being removed", "Deleting a scan now deletes its photo"),
], [9.0, 7.2], "Some of the problems found while testing.")

# ---------- 10 privacy ----------
H1("Privacy, safety and licences")
H2("What happens to a farmer's information")
table(["Information", "Where it goes", "Is it kept?"], [
    ("Answers in My farm", "Saved in the farmer's browser. Sent to our server to work out the plan", "Not on the server"),
    ("Phone location", "Used in the browser to find the district. A point marked on the field map follows the next row", "Not on the server"),
    ("Field corners", "Saved in the browser. Sent to our server to read the satellite image", "Not on the server"),
    ("Map area", "Esri can see which area of the map is opened", "By Esri's rules"),
    ("Farm figures for the AI plan", "Sent to Google Gemini without name or field position", "Not on our server"),
    ("Questions to the helper", "Sent to Google Gemini with the saved farm figures", "Not on our server"),
    ("Voice", "Handled by the browser's maker, or by Gemini through our server", "Not on our server"),
    ("Leaf photos", "Stored on our server so that the farmer can see earlier scans", "Until the farmer removes them"),
], [4.2, 8.0, 4.0], "Information and where it goes.")
para("**Leaf photos need more work.** Each phone lists only its own scans, but there is no login. This must change before public use.")
H2("Safety of the advice")
bullets(
    "The leaf scan never names a pesticide, and the helper is told never to name one.",
    "Fertiliser amounts come only from published doses and a fixed calculation.",
    "AI text is marked as AI text, and its numbers are checked.",
    "If someone sounds desperate, the helper is told to answer kindly and give the Tele-MANAS helpline, 14416.",
    "The Kisan Call Centre (1800-180-1551) and the crop insurance helpline (14447) are at the foot of the site's pages.",
)
H2("Licences")
para("The photo collections ask for credit, which the site gives. Open-Meteo data is CC BY 4.0, and its free service is for non-commercial use. District boundaries are under the Open Database License. Sentinel-2 data is free to use with the note \"Contains modified Copernicus Sentinel data\". Before a public launch, the terms of the Esri map pictures must be checked, because they may need an account.")

# ---------- 11 limits ----------
H1("Assumptions and limitations")
H2("Assumptions")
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
H2("Limits of the figures")
bullets(
    "**District figures are tested, farm figures are not.** Soil, seed, sowing date and care can put one field far from the average. My farm adjusts for this with the farmer's own harvests, but we have no farm records to check the result.",
    "**A severe drought breaks the range.** In 2015-16 most harvests fell outside it.",
    "**Horticulture is less certain.** These ten crops use a state yield, and their district area is from 2015-16.",
    "**Irrigation figures are old.** Most are from 2015-16. Those for tur and sesamum are from 2002-03, because later figures in that table look filled in.",
    "**The market may pay less than the support price**, and not every farmer can sell to a government centre. Income does not change the order of the crops.",
    f"**Gaps in the advice.** Only {has['own']} of combinations have a fertiliser dose for the farmer's own region or the whole state. Some doses and dates are several years old.",
    "**The ranking favours what is already grown.** It will not discover a promising new crop.",
)
H2("Limits of the tools")
bullets(
    "**Satellite views are hints.** They do not give the cause, the yield or the nitrogen in the soil. Monsoon cloud can hide a field for weeks. Small fields have few pixels.",
    "**Soil moisture is for an area** about 10 km wide, about a week old, and from a model.",
    "**The leaf scan is a trial**, with the weak points shown in chapter 7.",
    "**AI can word things badly.** The number check does not catch a wrong sentence with correct numbers.",
    "**Free limits.** The Gemini key has a small daily limit. When it is used up, the plan, the helper and new summaries stop for a while. The rest works.",
    "**The scheme list is checked by hand** and becomes old if nobody checks it again.",
    "**Not yet tried with farmers.** The Hindi and Marathi text has not been checked by an agriculture officer or by farmers.",
)

# ---------- 12 running ----------
H1("Running and maintaining the project")
H2("Starting it")
para("Python 3.11 or newer and Node.js 18 or newer are needed. From the project folder:")
for c, w in (("python -m pip install -r backend/requirements.txt", "Installs the server's packages. Needed once."),
             ("npm --prefix frontend install", "Installs the website's packages. Needed once."),
             ("npm --prefix frontend run build", "Builds the website. Needed again after a change in the frontend folder."),
             ("python run_server.py", "Starts everything. Then open http://127.0.0.1:8000.")):
    q = doc.add_paragraph(style="List Bullet")
    r = q.add_run(c)
    r.font.name, r.font.size = "Consolas", Pt(10)
    q.add_run(f"\n{w}")
para("For the plan in words, the news summaries and the helper, a Gemini key is written into a file named .env. Without it, these parts are off and everything else works. The README has the full steps, including opening the site on a phone.")
H2("Yearly and seasonal upkeep")
table(["When", "What to do"], [
    ("When new official harvests appear, about once a year", "Run the pipeline again. It downloads the tables, repeats the tests and rebuilds the product file"),
    ("Each kharif and rabi price announcement", "Enter the new support prices in farm_guide.json"),
    ("When a university or ICAR publishes new doses", "Enter them with source and page"),
    ("Before each season", "Check the nine schemes and their dates"),
    ("After any change", "Run the 72 tests and build this report again, so that its numbers match the site"),
], [6.2, 10.0], "Upkeep.")
H2("Folders")
table(["Folder", "Contents"], [
    ("backend", "The server: ranking, farm calculations, weather, field view, news, helper"),
    ("frontend", "The website, with texts in three languages"),
    ("data/official", "Source tables, the manifest with checksums, and the hand-typed farm guide"),
    ("data/product", "The file behind the district pages, the schemes, and the field check results"),
    ("pipeline", "Scripts that download, clean, test and build, and that train and test the leaf model"),
    ("Crop health", "The leaf scan and its two models"),
    ("tests", "Automated tests"),
    ("docs", "This report, the scripts that build it, and the roadmap"),
    ("legacy", "The first version, kept for reference and not loaded"),
], [3.6, 12.6], "The project folder.")

# ---------- 13 future ----------
H1("Future work")
bullets(
    "**Try it with farmers and a KVK.** Watch 10 to 15 farmers use it, listen to how the voice helper copes with real speech, and ask an agriculture officer to review the crop lists and the wording.",
    "**Collect real farm harvests.** Even a few hundred plots with location, sowing date and weighed yield would allow a first honest test of My farm. Satellite images of single fields become worth testing for yield at that point.",
    "**Compare weak and pale patches with soil and leaf tests**, to learn how often they point to a lack of nutrients.",
    "**Add soybean to the leaf scan**, and collect cotton photos from Maharashtra. Jassid damage needs better photos most of all.",
    "**Add market prices** from an official service that allows it.",
    "**Fill the gaps in the advice.** Ask the agricultural universities for current doses and dates for the crops that have none.",
    "**Send reminders** by SMS or WhatsApp to farmers who do not open the site.",
    "**Go below the district.** Look for taluka-level yields, and extend the soil test table from 8 districts to all of them.",
    "**Prepare for public use.** Host it with HTTPS, which phones need for the microphone and location. Put leaf photos behind a login, and check the map licence and the limits of the AI service.",
)

# ---------- 14 conclusion ----------
H1("Conclusion", new_page=False)
para("CropSense began as a set of models with high scores and data that could not be trusted. Our most important step was to check those scores, and then to start again from official records.")
para(f"The result covers {len(P['districts'])} districts and {len(CROPS)} crops in three languages. It helps before sowing, with a ranked list and a comparison of crops. It helps while the crop grows, with dates, bags, weather, soil moisture, a satellite check and a leaf scan. And it helps around the farm, with schemes, news and a helper that answers in the farmer's language.")
para("Three lessons stand out:")
bullets(
    "**Good data matters more than a complex model.** A seven-year average of real harvests did as well as machine learning, and anyone can check it.",
    "**Test an idea before showing it to a farmer.** Satellite images did not improve yields, and several satellite maps were dropped. The two closer field checks that remain passed a test on later images.",
    "**Saying \"not sure\" is a feature.** Ranges, refusals and missing figures are shown as they are, because the farmer pays for a wrong answer.",
)
para("The next step is outside the laptop: to sit with farmers and officers, see what helps them, and collect the first real farm harvests to test against.")

# ---------- references ----------
H1("References", number=False)
H3("Stored tables")
for k, use, _ in SRC:
    para(f"**{M[k]['title']}.** {M[k]['publisher']}. {M[k]['page']} ({'copied from the first version' if k == 'soil_health' else 'downloaded'} {M[k]['retrieved_utc'][:10]})", "List Bullet")
H3("Prices, doses, dates and soil limits")
for s in G["sources"].values():
    para(f"**{s['title']}.** {s['publisher']}. {s['url']}", "List Bullet")
H3("Live services")
for name, url in (("Open-Meteo weather forecast and archive, with ERA5-Land soil moisture (CC BY 4.0)", "https://open-meteo.com"),
                  ("Copernicus Sentinel-2 Level-2A, Microsoft Planetary Computer", "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a"),
                  ("ESA WorldCover 2021, Microsoft Planetary Computer", "https://planetarycomputer.microsoft.com/dataset/esa-worldcover"),
                  ("Mahasamvad, Government of Maharashtra", "https://mahasamvad.in"),
                  ("Maharashtra State Agricultural Marketing Board (linked, not copied)", "https://www.msamb.com"),
                  ("Google Gemini API", "https://ai.google.dev")):
    para(f"**{name}.** {url}", "List Bullet")
H3("Leaf photo collections")
for name, url in (("S. Daphal, S. Koli. Sugarcane Leaf Disease Dataset. Savitribai Phule Pune University, 2022", "https://doi.org/10.17632/9424skmnrk.1"),
                  ("P. Bishshash, M. A. S. Nirob, M. H. Shikder, A. Sarower. SAR-CLD-2024: A Comprehensive Dataset for Cotton Leaf Disease Detection. Daffodil International University, 2024", "https://doi.org/10.17632/b3jy2p6k8w.2"),
                  ("S. Shinde, V. Attar. MH-SoyaHealthVision. COEP Technological University, 2024", "https://doi.org/10.17632/hkbgh5s3b7.1"),
                  ("D. Singh, N. Jain, P. Jain, P. Kayal, S. Kumawat, N. Batra. PlantDoc, 2020", "https://github.com/pratikkayal/PlantDoc-Dataset"),
                  ("D. Hughes, M. Salathe. PlantVillage. Penn State and EPFL, 2015", "https://github.com/spMohanty/PlantVillage-Dataset")):
    para(f"**{name}.** {url}", "List Bullet")
H3("Related government services")
for name, url in (("Meghdoot: mobile app for weather-based agro-advisories", "https://www.indiascienceandtechnology.gov.in/stihighlights/meghdoot-mobile-app-weather-based-agro-advisories"),
                  ("Kisan e-Mitra, Press Information Bureau", "https://pib.gov.in/PressReleasePage.aspx?PRID=1982790"),
                  ("Maharashtra launches MahaVISTAAR-AI, eGov magazine, May 2025", "https://egov.eletsonline.com/2025/05/maharashtra-launches-mahavistaar-ai-to-digitally-empower-farmers-with-ai-driven-services/"),
                  ("Government launches satellite-based agricultural decision support system, Business Standard, 16 August 2024", "https://www.business-standard.com/india-news/govt-launches-satellite-based-agricultural-decision-support-system-124081600826_1.html")):
    para(f"**{name}.** {url}", "List Bullet")

# ---------- appendices ----------
seasons, dist = defaultdict(set), defaultdict(set)
for r in RECS:
    seasons[r["crop"]].add(r["season"])
    dist[r["crop"]].add(r["district"])
order = ["Kharif", "Rabi", "Summer", "Annual"]


def say(s):
    return "Year-round" if s == "Annual" else s


def errors(cid):
    out = [(s, err[(cid, s)]) for s in order if s in seasons[cid] and (cid, s) in err and err[(cid, s)]["cases"] >= 60]
    return "; ".join(f"{say(s)} {p0(e['median_ape'])}" for s, e in out) or ("State yield only" if CROPS[cid]["tier"] == "horticulture" else "Too few cases")


H1("Appendix A: crops covered", number=False)
table(["Crop", "Seasons", "Districts", "Typical error in tests"],
      [(CROPS[i]["name"], ", ".join(say(s) for s in order if s in seasons[i]), len(dist[i]), errors(i)) for i in CROPS],
      [4.6, 4.4, 1.9, 5.3], "The 30 crops. Error is the middle error for that crop and season, shown where there are at least 60 tested cases.", right=(2,))
H1("Appendix B: government prices used", number=False, new_page=False)
rows = []
for c, pr in G["prices"].items():
    v = defaultdict(list)
    for s in order:
        if s in pr:
            v[pr[s]].append(say(s))
    rows.append((short(c), "; ".join(rupees(x) + (f" ({', '.join(ss)})" if len(v) > 1 else "") for x, ss in v.items()), pr["year"], "FRP" if pr["src"] == "frp" else "MSP"))
table(["Crop", "Price for one quintal", "Season", "Kind"], rows, [5.2, 6.6, 2.6, 1.8],
      "Minimum Support Prices (MSP) and the Fair and Remunerative Price of sugarcane (FRP). Cotton is for seed cotton and rice for paddy. Horticulture crops have no support price.")
H1("Appendix C: fertiliser doses used", number=False, new_page=False)
REG = {"vidarbha": "Vidarbha", "marathwada": "Marathwada", "western": "Western Maharashtra", "khandesh": "Khandesh", "konkan": "Konkan", "state": "Whole state"}
PUB = {"icar_kharif": "ICAR kharif 2025", "icar_rabi": "ICAR rabi 2021-22", "pdkv2017": "PDKV 2017", "pdkv2020": "PDKV 2020", "pdkv2021": "PDKV 2021",
       "pdkv2023": "PDKV 2023", "mpkv_ar": "MPKV 2021-22", "cotton_state": "Cotton package"}


def span(v):
    return str(v[0]) if v[0] == v[1] else f"{v[0]}-{v[1]}"


table(["Crop and season", "Region", "N", "P2O5", "K2O", "Source"],
      [(f"{short(d['crop'])}, {say(d['season']).lower()}" + (f" ({'rain only' if d['water'] == 'rainfed' else 'irrigated'})" if d.get("water") else ""),
        REG[d["region"]], span(d["n"]), span(d["p"]), span(d["k"]), PUB[d["src"]] + (f", p. {d['page']}" if d.get("page") else "")) for d in G["doses"]],
      [4.3, 3.7, 1.6, 1.3, 1.3, 4.0], "Published doses in kilograms per hectare, before any soil test. Page is the page of the PDF.", right=(2, 3, 4))
H1("Appendix D: schemes listed", number=False, new_page=False)
table(["Scheme", "What it gives", "Source"],
      [(s["en"]["name"], s["en"]["gives"], s["source"]["name"]) for s in SCHEMES["schemes"]], [4.4, 8.2, 3.6],
      f"The nine schemes as shown on the site, checked on {int(SCHEMES['checked'][8:])} December 2026. Rules change, so check the official page before applying.")
H1("Appendix E: what the server offers", number=False, new_page=False)
para("The website talks to the server through these addresses.")
table(["Address", "What it returns"], [
    ("GET /api/meta", "Districts, seasons and which optional parts are switched on"),
    ("GET /api/districts.geojson", "District boundaries for the map"),
    ("GET /api/recommend", "Ranked crops for a district, season and water source"),
    ("GET /api/crop", "One crop's full record in a district"),
    ("GET /api/about", "Sources, coverage and test results for the Data and limits page"),
    ("GET /api/farm/choices", "Crops for My farm with their value per acre"),
    ("POST /api/farm", "Harvest, income, fertiliser and dates for one farm"),
    ("POST /api/farm/weather", "Forecast, alerts, rain and soil moisture"),
    ("POST /api/farm/field", "Greenness of a marked field"),
    ("POST /api/farm/field/deep", "Patches that are weak every year, and pale leaves"),
    ("POST /api/farm/notes", "The plan in plain words"),
    ("POST /api/analyze", "Growing notes on a crop page"),
    ("GET /api/news", "Schemes and news"),
    ("POST /api/assistant/ask", "An answer from the helper"),
    ("POST /api/assistant/hear", "Speech to text"),
    ("POST /api/assistant/speak", "Text to speech"),
    ("POST /api/plant-health/analyze", "Reading of a leaf photo"),
    ("GET and DELETE /api/plant-health/history", "A phone's earlier scans, and removing one"),
], [7.0, 9.2], "Main addresses of the server.")
H1("Appendix F: words used", number=False, new_page=False)
table(["Word", "Meaning"], [
    ("Kharif, rabi, summer", "Crops sown in June and July, in October and November, and in January and February"),
    ("Quintal", "100 kilograms"),
    ("Acre, guntha, hectare", "40 guntha make an acre. 2.47 acres make a hectare"),
    ("MSP, FRP", "Minimum Support Price, and Fair and Remunerative Price for sugarcane. Both are announced by the central government"),
    ("Mandi", "Wholesale market for farm produce"),
    ("N, P2O5, K2O", "Nitrogen, phosphate and potash, the three main plant foods in fertiliser"),
    ("DAP, SSP, MOP", "Diammonium phosphate, single super phosphate and muriate of potash"),
    ("KVK", "Krishi Vigyan Kendra, a farm science centre for a district"),
    ("NDVI", "A number for how green the land is, from light measured by a satellite"),
    ("Red edge", "A narrow band of light between red and near-infrared that reacts to leaf colour"),
    ("Typical error", "The middle error: half of the estimates were closer than this and half were further off"),
    ("Checksum", "A fingerprint of a file that changes if the file changes"),
    ("7/12", "The land record of a farm in Maharashtra"),
], [4.2, 12.0], "Short explanations.")

# ---------- footer and finish ----------
q = sec.footer.paragraphs[0]
q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
q.add_run("CropSense project report  ·  ").font.size = Pt(9)
field(q, "PAGE")
sec.different_first_page_header_footer = True
doc.core_properties.title = "CropSense project report"
doc.core_properties.author = "CropSense project team, COEP Technological University"
doc.save(OUT)

try:
    import win32com.client
except ImportError:
    print("Open the file in Word, click in the contents and press F9 to fill in the page numbers.")
else:
    word = win32com.client.DispatchEx("Word.Application")
    try:
        d = word.Documents.Open(str(OUT))
        d.TablesOfContents(1).Update()
        for level, size, bold, before in ((1, 10.5, True, 4), (2, 10, False, 0)):
            look = d.Styles(f"TOC {level}")
            look.Font.Size, look.Font.Bold = size, bold
            look.ParagraphFormat.SpaceBefore, look.ParagraphFormat.SpaceAfter = before, 1
            look.ParagraphFormat.LineSpacingRule = 0
        d.TablesOfContents(1).UpdatePageNumbers()
        d.Save()
        print(d.ComputeStatistics(2), "pages")
        if "--pdf" in sys.argv:
            d.ExportAsFixedFormat(str(Path(sys.argv[sys.argv.index("--pdf") + 1]).resolve()), 17)
        d.Close(False)
    finally:
        word.Quit()
print(OUT, dict(count))
