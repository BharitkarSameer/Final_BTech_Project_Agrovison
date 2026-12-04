"""Build docs/KrishiDrishti_Project_Report.docx in the COEP report format (Guidelines for B.Tech Project Report Preparation). The results in it come from the files the website uses.

Run from the project root:  python docs/make_report.py [--out report.docx] [--pdf report.pdf]
--out helps when the usual file is open in Word.
After a change in the text or the pictures, run  python docs/make_report.py --fit  first. It measures everything in Word
and decides where each picture and table goes so that pages are full (docs/report_layout.py, docs/report_layout.json).
The charts are drawn by docs/report_charts.py. The screenshots in docs/report_figures/ (.jpg) were taken from the
running site on 4 December 2026. [[name]] in the text becomes the number of that picture or table. With Microsoft Word installed, the page numbers in the contents and in the
lists of tables and figures are filled in, and a PDF can be made.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

import report_charts as rc
from report_charts import CHECK, CROPS, EV, FIG, LEAF, P, RECS, ROOT, farm, short
from backend.services import money

OUT = Path(sys.argv[sys.argv.index("--out") + 1]).resolve() if "--out" in sys.argv else ROOT / "docs" / "KrishiDrishti_Project_Report.docx"
M = json.loads((ROOT / "data/official/manifest.json").read_text(encoding="utf8"))
SCHEMES = json.loads((ROOT / "data/product/schemes.json").read_text(encoding="utf8"))
LAND = json.loads((ROOT / "data/product/land_check.json").read_text(encoding="utf8"))
COSTS = json.loads((ROOT / "data/product/money.json").read_text(encoding="utf8"))["costs"]
ROAD, PAIRS, BADYEARS = (json.loads((ROOT / f"data/official/{f}.json").read_text(encoding="utf8")) for f in ("roadmap_guide", "pairs", "contingency"))
TESTS = 163  # python -m pytest -q tests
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


# ---------- the project ----------
TITLE = "KrishiDrishti: A Satellite-Enabled, Multilingual AI Platform for Precision Crop Planning, Yield Forecasting, and Plant Health Management"
NAME = "KrishiDrishti (कृषि दृष्टि)"
TEAM = [("Mayank Aher", "612302003"), ("Kaustubh Athanikar", "612302005"), ("Sameer Bharitkar", "612302007"), ("Yash Bhutada", "612302010")]
GUIDE = "Dr. P. H. Selmokar"
DEPARTMENT = "Department of Mechanical Engineering"
COLLEGE = "COEP Technological University, Pune"
BRANCH = "Robotics and AI Engineering"  # the guidelines say "Mechanical Engineering (or Robotics & AI as applicable)"
DEGREE = f"Bachelor of Technology in {BRANCH}"
MONTH = "December, 2026"

# ---------- document helpers: the COEP report format ----------
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.left_margin = Cm(2.5)  # the COEP guide has 3.75 here for binding: to go back, also set WIDTH to 14.75 and run --fit
WIDTH = 16.0
FONT = "Times New Roman"
CENTER, LEFT, RIGHT, BOTH = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.JUSTIFY


def style(name, size, bold=False, before=0.0, after=6.0, line=1.5, align=None, keep=False):
    """All text is black."""
    s = doc.styles[name]
    s.font.name, s.font.size, s.font.bold, s.font.italic = FONT, Pt(size), bold, False
    s.font.color.rgb = RGBColor(0, 0, 0)
    rf = s.element.get_or_add_rPr().get_or_add_rFonts()
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(a), None)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    f = s.paragraph_format
    f.space_before, f.space_after, f.line_spacing, f.keep_with_next = Pt(before), Pt(after), line, keep
    if align is not None:
        f.alignment = align
    return s


style("Normal", 12, before=6, after=6, align=BOTH)
style("Heading 1", 18, True, before=0, after=71, line=1.3, align=CENTER, keep=True)
style("Heading 2", 16, True, before=16, after=6, line=1.3, align=LEFT, keep=True)
style("Heading 3", 14, True, before=14, after=6, line=1.3, align=LEFT, keep=True)
style("List Bullet", 12, before=3, after=4, align=BOTH)
style("List Number", 12, before=3, after=4, align=BOTH)
style("Footer", 11, after=0, line=1, align=CENTER)
for _name, _left in (("toc 1", 0), ("toc 2", 2.4), ("toc 3", 2.4)):
    s = doc.styles.add_style(_name, 1)
    s.base_style = doc.styles["Normal"]
    s.paragraph_format.left_indent = Cm(_left)
    s.paragraph_format.space_before, s.paragraph_format.space_after = Pt(0), Pt(0)
    s.paragraph_format.line_spacing = 1.5
    s.paragraph_format.right_indent = Cm(0.8)
    s.paragraph_format.alignment = LEFT
    if _name == "toc 1":
        s.paragraph_format.tab_stops.add_tab_stop(Cm(2.4))
    s.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)


def spaced(q, before=None, after=None, line=None, align=None):
    f = q.paragraph_format
    if before is not None:
        f.space_before = Pt(before)
    if after is not None:
        f.space_after = Pt(after)
    if line is not None:
        f.line_spacing = line
    if align is not None:
        q.alignment = align
    return q


def runs(q, text, size=None):
    """**bold** marks the only inline formatting used. 'Figure 4.1' is never split over two lines."""
    text = re.sub(r"\b(Figures?|Tables?|Chapters?|Appendix) (?=[\dIV])", r"\g<1>" + chr(160), text)
    for i, part in enumerate(text.split("**")):
        for bit in re.split(r"([ऀ-ॿ][ऀ-ॿ ]*[ऀ-ॿ])", part):
            if bit:
                r = q.add_run(bit)
                r.bold = bool(i % 2) or None
                if size:
                    r.font.size = Pt(size)
                if "ऀ" <= bit[0] <= "ॿ":
                    hindi(r)
    return q


def hindi(r):
    """Times New Roman has no Devanagari letters."""
    fonts = r._r.get_or_add_rPr().get_or_add_rFonts()
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(a), "Nirmala UI")


def para(text, style_name=None, indent=True):
    global talk
    q = runs(doc.add_paragraph(style=style_name), text)
    if style_name is None:
        talk = q
    if style_name is None and indent:
        q.paragraph_format.first_line_indent = Cm(0.8)
    return q


def bullets(*items):
    for i in items:
        para(i, "List Bullet")


def numbered(*items):
    """1, 2, 3, starting again at 1 each time."""
    part = doc.part.numbering_part.element
    old = doc.styles["List Number"].element.find(".//" + qn("w:numId")).get(qn("w:val"))
    abstract = next(x for x in part.findall(qn("w:num")) if x.get(qn("w:numId")) == old).find(qn("w:abstractNumId")).get(qn("w:val"))
    num = part.add_num(int(abstract))
    num.add_lvlOverride(ilvl=0).add_startOverride(1)
    for i in items:
        pr = para(i, "List Number")._p.get_or_add_pPr().get_or_add_numPr()
        pr.get_or_add_ilvl().val, pr.get_or_add_numId().val = 0, num.numId


def centred(text, size, before=0.0, after=6.0, line=1.2, bold=True, italic=False):
    q = spaced(doc.add_paragraph(), before, after, line, CENTER)
    r = q.add_run(text)
    r.font.size, r.bold, r.italic = Pt(size), bold, italic
    return q


def field(q, code, shown="", size=None, bold=None):
    for kind, txt in (("begin", None), (None, code), ("separate", None), ("shown", shown), ("end", None)):
        r = q.add_run(shown if kind == "shown" else "")
        r.bold = bold
        if size:
            r.font.size = Pt(size)
        if kind == "shown":
            continue
        if kind:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), kind)
        else:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = txt
        r._r.append(e)


LAYOUT_FILE = ROOT / "docs" / "report_layout.json"
FIT = "--fit" in sys.argv
LAYOUT = {} if FIT or not LAYOUT_FILE.exists() else json.loads(LAYOUT_FILE.read_text(encoding="utf8"))
FLOATS = []  # every picture and table of the chapters: its name, what it is made of, the paragraph that mentions it
MENTIONS = []  # (paragraph, [("Figure", "4.1"), ...])
talk = None  # the paragraph that mentions the next picture or table


def body():
    return [e for e in doc.element.body if e.tag != qn("w:sectPr")]


NUMBER = {}  # the number of each picture, by its file, and of each table, by its title


def fill_numbers(q, strict=False):
    """[[farm_plan]] in the text becomes Figure 4.13."""
    for t in q._p.iter(qn("w:t")):
        for name in re.findall(r"\[\[(.+?)\]\]", t.text or ""):
            if name in NUMBER:
                t.text = t.text.replace(f"[[{name}]]", NUMBER[name])
            else:
                assert not strict, name


def floating(make):
    """A picture or table that may move to the next page while the text runs on."""
    def made_by(*a, **k):
        if FLOATS and FLOATS[-1].get("open"):
            return make(*a, **k)
        start = len(body())
        FLOATS.append({"open": True})
        make(*a, **k)
        kind = "Table" if make.__name__ == "table" else "Figure"
        num, title, _ = LISTS[kind][-1]
        NUMBER[title if kind == "Table" else a[0] if isinstance(a[0], str) else a[0][0]] = f"{kind}\u00a0{num}"
        if talk is not None:
            fill_numbers(talk)
        FLOATS[-1] = {"key": f"{kind} {title}", "els": body()[start:], "kind": kind, "label": label, "talk": talk, "img": FLOATS[-1].get("img", 0)}
        if talk is None:
            print("NOT MENTIONED IN THE TEXT:", kind, num, title)
        elif f"{kind} {num}" not in talk.text:
            if not MENTIONS or MENTIONS[-1][0] is not talk:
                MENTIONS.append((talk, []))
            MENTIONS[-1][1].append((kind, num))
    return made_by


def mention():
    """Write '(Figure 4.1)' at the end of the paragraph that comes before a picture or table."""
    for q in doc.paragraphs:
        fill_numbers(q, True)
    for q, refs in MENTIONS:
        parts = []
        for kind in dict.fromkeys(k for k, _ in refs):
            nums = [x for k, x in refs if k == kind]
            parts.append(kind + ("s " if len(nums) > 1 else " ") + (", ".join(nums[:-1]) + " and " if len(nums) > 1 else "") + nums[-1])
        last = [x for x in q.runs if x.text.strip()][-1]
        t = last.text.rstrip()
        assert t[-1] in ".:", t
        last.text = t[:-1] + " (" + " and ".join(parts) + ")" + t[-1]


chapters = Counter()
label = ""  # "3" in chapter 3, "II" in appendix II
count = Counter()
LISTS = {"Table": [], "Figure": []}  # for the lists at the front


def caption(kind, text, align):
    """The first sentence is the title. What follows it becomes a note."""
    title, _, note = text.partition(". ")
    title = title.rstrip(".")
    count[kind, label] += 1
    num = f"{label}.{count[kind, label]}"
    mark = f"_{kind}_{num.replace('.', '_')}"
    q = spaced(doc.add_paragraph(), 8 if kind == "Table" else 2, 4, 1.1, align)
    q.paragraph_format.keep_with_next = kind == "Table"
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        e = OxmlElement(tag)
        e.set(qn("w:id"), str(100 + sum(count.values())))
        if tag == "w:bookmarkStart":
            e.set(qn("w:name"), mark)
        q._p.append(e)
    r = q.add_run(f"{kind} {num}: {title}")
    r.bold, r.font.size = True, Pt(11)
    LISTS[kind].append((num, title, mark))
    return q, note


def add_note(text, after=10.0):
    q = spaced(doc.add_paragraph(), 0, after, 1, CENTER)
    r = q.add_run(text)
    r.italic, r.font.size = True, Pt(11)


def figure_caption(text):
    q, note = caption("Figure", text, CENTER)
    if note:
        q.paragraph_format.keep_with_next = True
        add_note(note)
    else:
        q.paragraph_format.space_after = Pt(10)


def find(name):
    return next(FIG / f"{name}{e}" for e in (".jpg", ".png") if (FIG / f"{name}{e}").exists())


def place(q, name, width, alt, tallest=18.5):
    """Never taller than a page: a long screenshot gets narrower instead."""
    with Image.open(find(name)) as im:
        width = min(width, WIDTH, tallest * im.width / im.height)
        if FLOATS and FLOATS[-1].get("open"):
            FLOATS[-1]["img"] = max(FLOATS[-1].get("img", 0), width * im.height / im.width)
    spaced(q, 6, 3, 1, CENTER)
    q.paragraph_format.keep_with_next = True
    q.add_run().add_picture(str(find(name)), width=Cm(width))
    q._p.find(".//" + qn("wp:docPr")).set("descr", alt)


def sized(text, width, tallest):
    k = LAYOUT.get(f"Figure {text.partition('. ')[0].rstrip('.')}", {}).get("scale", 1)
    return width * k, tallest * k


@floating
def picture(name, text, width=WIDTH, alt=None, tallest=18.5):
    width, tallest = sized(text, min(width, WIDTH), tallest)
    place(doc.add_paragraph(), name, width, alt or text, tallest)
    figure_caption(text)


@floating
def row_of(names, text, width):
    """Pictures side by side."""
    if len(names) == 1:
        return picture(names[0], text, width)
    width, _ = sized(text, min(width, WIDTH / len(names) - 0.2), 99)
    t = doc.add_table(rows=1, cols=len(names))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for c, name in zip(t.rows[0].cells, names):
        c.width = Cm(WIDTH / len(names))
        place(c.paragraphs[0], name, width, text)
    figure_caption(text)


def borders(t, *sides):
    b = OxmlElement("w:tblBorders")
    for side in sides:
        e = OxmlElement(f"w:{side}")
        edge = side in ("top", "bottom")
        for k, v in (("val", "single"), ("sz", "8" if edge else "4"), ("space", "0"), ("color", "1E293B" if edge else "CBD5E1")):
            e.set(qn(f"w:{k}"), v)
        b.append(e)
    t._tbl.tblPr.find(qn("w:tblLayout")).addprevious(b)


def cell(c, text, width, size, bold=False, align=LEFT, fill=None, pad=(60, 110), line=1.05):
    c.width = Cm(width)
    pr = c._tc.get_or_add_tcPr()
    if fill:
        sh = OxmlElement("w:shd")
        for k, x in (("val", "clear"), ("color", "auto"), ("fill", fill)):
            sh.set(qn(f"w:{k}"), x)
        pr.append(sh)
    mar = OxmlElement("w:tcMar")
    for side, v in (("top", pad[0]), ("left", pad[1]), ("bottom", pad[0]), ("right", pad[1])):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    pr.append(mar)
    q = spaced(c.paragraphs[0], 1, 1, line, align)
    if text:
        r = q.add_run(str(text))
        r.font.size, r.bold = Pt(size), bold
    return q


@floating
def table(head, rows, widths, text):
    _, note = caption("Table", text, LEFT)
    widths = [w * WIDTH / sum(widths) for w in widths]
    t = doc.add_table(rows=1, cols=len(head))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    borders(t, "top", "left", "bottom", "right", "insideH", "insideV")
    for i, v in enumerate(head):
        cell(t.rows[0].cells[i], v, widths[i], 11, True, LEFT, "E2E8F0", pad=(50, 90))
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for k, r in enumerate(rows):
        row = t.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, v in enumerate(r):
            cell(row.cells[i], v, widths[i], 11, align=LEFT, fill="F8FAFC" if k % 2 else None, pad=(40, 90), line=1)
    # short tables stay on one page. A long one never leaves one or two rows alone on a page, and a note stays with its table
    hold = t.rows[:-1] if len(rows) < 8 else t.rows[:3] + t.rows[-3:-1]
    for row in hold + ([t.rows[-1]] if note else []):
        for c in row.cells:
            c.paragraphs[0].paragraph_format.keep_with_next = True
    if note:
        spaced(doc.add_paragraph(), 0, 0, 1).paragraph_format.line_spacing = Pt(4)
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
        add_note(note)
    else:
        spaced(doc.add_paragraph(), 0, 0).paragraph_format.line_spacing = Pt(9)


def listed(text):
    """An entry in the contents."""
    q = doc.paragraphs[-1]
    for kind in ("begin", f' TC "{text}" \\f C \\l 1 ', "end"):
        r = q.add_run()
        if kind in ("begin", "end"):
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), kind)
        else:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = kind
        r._r.append(e)


def opener(top, title, chapter=False):
    """'Chapter 3' and its title, at the top of a new page. The first page shows no number."""
    global talk
    talk = None
    if chapter:
        new_section("decimal", top.endswith(" 1"), quiet=True)
    elif top in (None, "Appendix I"):
        new_section("decimal", False)
    if top:
        q = centred(top, 18, 0 if chapter or top == "Appendix I" else 30, 8, 1)
        q.paragraph_format.keep_with_next = True
    h = doc.add_heading(title, 1)
    h.paragraph_format.line_spacing = 1
    h.paragraph_format.space_after = Pt(24 if chapter or not top else 16)
    listed(f"{top}\t{title}" if top else title.capitalize())


SMALL = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}


def headline(s):
    """Capital letters as in the college format: 'Limits of the Figures'."""
    words = s.split(" ")
    return " ".join(w if i and w in SMALL and not words[i - 1].endswith(":") else w[:1].upper() + w[1:] for i, w in enumerate(words))


def H1(s):
    global label
    chapters["h1"] += 1
    chapters["h2"] = 0
    label = str(chapters["h1"])
    opener(f"Chapter {label}", s, True)


def appendix(s):
    global label
    chapters["app"] += 1
    chapters["h3"] = 0
    label = ("I", "II", "III", "IV", "V", "VI")[chapters["app"] - 1]
    opener(f"Appendix {label}", s)


def H2(s):
    global talk
    talk = None
    chapters["h2"] += 1
    return doc.add_heading(f"{label}.{chapters['h2']} {headline(s)}", 2)


def H3(s):
    global talk
    talk = None
    chapters["h3"] += 1
    return doc.add_heading(f"{label}.{chapters['h3']} {headline(s)}", 3)


def formula(s):
    count["eq", label] += 1
    q = spaced(doc.add_paragraph(), 8, 8, 1.25, LEFT)
    q.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH / 2 - 0.4), WD_TAB_ALIGNMENT.CENTER)
    q.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    q.add_run("\t")
    q.add_run(s).italic = True
    q.add_run(f"\t({label}.{count['eq', label]})")


def listing(title, lines):
    q = spaced(doc.add_paragraph(), 8, 4, 1.1, LEFT)
    q.paragraph_format.keep_with_next = True
    count["Listing", label] += 1
    r = q.add_run(f"Listing {label}.{count['Listing', label]}: {title}")
    r.bold, r.font.size = True, Pt(11)
    t = doc.add_table(rows=1, cols=1)
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    borders(t, "top", "left", "bottom", "right")
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    q = cell(t.rows[0].cells[0], "\n".join(lines), WIDTH, 11, fill="F4F6F8", line=1.15)
    q.runs[0].font.name = "Consolas"
    spaced(doc.add_paragraph(), 0, 0).paragraph_format.line_spacing = Pt(9)


def new_section(numbers, restart=True, quiet=False):
    """Page numbers at the foot: none on the first pages, then i, ii, iii, then 1, 2, 3. 'quiet' leaves the number off the first page."""
    s = doc.add_section(WD_SECTION.NEW_PAGE)
    s.different_first_page_header_footer = quiet
    s.footer.is_linked_to_previous = s.first_page_footer.is_linked_to_previous = False
    for old in s._sectPr.findall(qn("w:pgNumType")):  # a new section starts as a copy of the one before
        s._sectPr.remove(old)
    e = OxmlElement("w:pgNumType")
    e.set(qn("w:fmt"), numbers)
    if restart:
        e.set(qn("w:start"), "1")
    s._sectPr.find(qn("w:cols")).addprevious(e)
    field(s.footer.paragraphs[0], "PAGE", "1", 11)
    return s


def front(title, new_page=True):
    q = centred(title, 14, 8 if new_page or title == "ACKNOWLEDGEMENT" else 30, 18)
    q.paragraph_format.page_break_before = new_page
    q.paragraph_format.keep_with_next = True
    if title not in ("DECLARATION", "CERTIFICATE", "APPROVAL SHEET", "CONTENTS"):
        listed({"LIST OF SYMBOLS & ABBREVIATIONS": "List of Symbols & Abbreviations"}.get(title, title.capitalize().replace("List of t", "List of T").replace("List of f", "List of F")))


def signing(lines, before, line=1.5):
    """Left and right text on the same lines."""
    q = spaced(doc.add_paragraph(), before, 6, line, LEFT)
    q.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH - 0.6), WD_TAB_ALIGNMENT.RIGHT)
    q.add_run("\n".join(lines))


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


# ---------- cover and inside cover ----------
def logo(after):
    q = spaced(doc.add_paragraph(), 4, after, 1, CENTER)
    q.add_run().add_picture(str(find("coep_logo")), width=Cm(3.1))
    q._p.find(".//" + qn("wp:docPr")).set("descr", "Emblem of COEP Technological University")


def title_page(inside):
    q = centred("कृषि दृष्टि", 20, 0, 8, 1.0)
    hindi(q.runs[0])
    q.paragraph_format.page_break_before = inside
    centred(TITLE.upper(), 16, 0, 26, 1.3)
    centred("A Project Report\nsubmitted in partial fulfillment of the\nrequirements for the award of the degree of", 12, 0, 14, italic=True)
    centred(f"Bachelor of Technology\nin\n{BRANCH}", 14, 0, 14)
    centred("by", 12, 0, 12, bold=False, italic=True)
    centred("\n".join(f"{a}   (MIS - {m})" for a, m in TEAM), 14, 0, 14)
    centred(f"Under the Guidance of\n{GUIDE}", 12, 0, 12)
    logo(14)
    centred(DEPARTMENT, 14, 0, 12)
    centred(COLLEGE.upper(), 18, 0, 0)
    centred("Shivaji Nagar, Pune – 411005, Maharashtra", 14, 0, 12)
    centred(MONTH, 14, 0, 0)


title_page(False)
title_page(True)

# ---------- declaration, certificate, approval ----------
front("DECLARATION")
para("We declare that this written submission represents our ideas in our own words and where others' ideas or words have been included, we have adequately cited and referenced the original sources. We also declare that we have adhered to all principles of academic honesty and integrity and have not misrepresented or fabricated or falsified any idea/data/fact/source in our submission. We understand that any violation of the above will be cause for disciplinary action by the institute and can also evoke penal action from the sources which have thus not properly cited or from whom proper permission has not been taken when needed.", indent=False)
signing(["Place: Pune\tName (and MIS No.) and Signature of the Students", "Date:"] + [f"\t{i}. {a} (MIS: {m})   ________________" for i, (a, m) in enumerate(TEAM, 1)], 42, 1.6)

names = [f"Mr. {a} (MIS: {m})" for a, m in TEAM]
names = ", ".join(names[:-1]) + ", and " + names[-1]
front("CERTIFICATE")
logo(16)
q = para("This is to certify that the project report entitled ", indent=False)
r = q.add_run(TITLE)
r.bold, r.font.size = True, Pt(14)
runs(q, f" submitted by **{names}** to **{COLLEGE}** in partial fulfillment of the requirements for the award of the Degree of **{DEGREE}** is a bonafide record of work carried out by them under my guidance and supervision. The contents of this report, in full or in parts, have not been submitted to any other Institute or University for the award of any Degree or Diploma.")
signing(["Guide\tHead of the Department", f"{GUIDE}\tMechanical Engineering", f"{DEPARTMENT}\t{COLLEGE}", "", "Date:", "Place: Pune"], 48, 1.4)

front("APPROVAL SHEET")
para(f"This project report entitled \"{TITLE}\" by {names} is approved for the award of the Degree of {DEGREE} at {COLLEGE}.", indent=False)
signing(["Examiners\tGuide", f"1. _________________________\t{GUIDE}", "2. _________________________"], 64)
signing(["Head of Department", DEPARTMENT, COLLEGE, "", "Date: ________________\tPlace: Pune"], 90)

# ---------- acknowledgement ----------
new_section("lowerRoman")
front("ACKNOWLEDGEMENT", False)
para(f"We express our sincere gratitude to our project guide, {GUIDE}, {DEPARTMENT}, {COLLEGE}, for the guidance, encouragement and technical criticism we received throughout this B.Tech project.")
para("We thank the Head of the Department and the Project Coordinator for the resources they provided and for their feedback during the project reviews. We are also grateful to the faculty and staff of COEP Technological University, Pune, for their support.")
para("This project stands on public data. We acknowledge the Ministry of Agriculture and Farmers Welfare, the Indian Council of Agricultural Research, the state agricultural universities and the Government of Maharashtra for their published records and advice, and the India Data Portal, NASA, the European Space Agency, Microsoft Planetary Computer and Open-Meteo for open access to data. We thank the researchers who shared the leaf photo collections that our leaf scan learned from. Finally, we thank our families and friends for their constant support.")
spaced(doc.add_paragraph("\n".join([f"{a} (MIS: {m})" for a, m in TEAM] + [f"Date: {MONTH}"])), 24, 6, 1.35, RIGHT)

# ---------- abstract ----------
front("ABSTRACT")
para(f"A farmer choosing a crop needs to know what grows well nearby, how much it usually yields and what one field needs. We built {NAME}, a website for the farmers of Maharashtra that covers **{len(P['districts'])} districts and {len(CROPS)} crops** in English, Hindi and Marathi. It ranks crops for a district and plans the whole season of one farm week by week, from the work before sowing to the harvest, with water, fertiliser, costs, income and what happens in a bad season. It also looks at the field from space, reads leaf photos, lists schemes and news, answers questions, and gives the farmer the plan as a PDF in English or Marathi.")
para(f"For {len(field_crops)} field crops we used official district harvests up to {P['latest_year']}. For {len(hort)} fruit, vegetable and spice crops we could find only a state average, and we say so on the site. We stored each downloaded table with its origin, date and checksum.")
para(f"We tested our method on {n(EV['cases'])} past harvests that it had not seen, and the typical yield error was {p1(met['mean']['median_ape'])}. A plain seven-year average did as well as machine learning ({p1(met['ml']['median_ape'])}), so we use the average. Our yield range held {p0(rng['measured_pct'])} of real harvests against a target of {rng['target_pct']}%, but only {p0(rng['by_year'][bad_year])} in the {bad_year} drought. Satellite images did not improve our yield estimates enough to rely on, but they do find weak patches: {weak['weak_again_pct']}% of the patches we marked were weak again in later seasons, against {weak['any_patch_pct']}% of all patches. Our leaf model gave the right condition for {pct(cane['right_condition'], cane['photos'])} of {cane['photos']} sugarcane photos and {pct(cotton['right_condition'], cotton['photos'])} of {cotton['photos']} cotton photos that it had not seen.")
para("Our yield forecast is the harvest to expect from past years, with a range. We do not predict the exact harvest of one farm, the price a market will pay, or the cause of a weak patch. The plan for one farm uses published methods and some rules of our own, and we could not test it because we found no public farm records. We have not yet tried the site with farmers.")
spaced(para("**Keywords:** Crop Recommendation, Crop Yield, Maharashtra, Official Agricultural Statistics, Sentinel-2, NDVI, Crop Water Balance, Intercropping, Leaf Disease Detection, EfficientNet, Multilingual Farm Advice, Voice Assistant.", indent=False), 8)

# ---------- contents and lists (the two lists are filled in at the end) ----------
front("CONTENTS")
field(doc.add_paragraph(), 'TOC \\o "2-3" \\f C \\h \\z')
front("LIST OF TABLES", False)
spot_tables = doc.add_paragraph()
front("LIST OF FIGURES", False)
spot_figures = doc.add_paragraph()
front("LIST OF SYMBOLS & ABBREVIATIONS", False)
WORDS = [
    ("7/12", "The land record of a farm in Maharashtra"),
    ("Acre, guntha, hectare", "40 guntha make an acre. 2.47 acres make a hectare"),
    ("API", "Application Programming Interface: the addresses through which programs talk to each other"),
    ("Checksum", "A fingerprint of a file that changes if the file changes"),
    ("Crop stage", "Coming up, growing fast, full growth or ripening"),
    ("DAP, SSP, MOP", "Diammonium phosphate, single super phosphate and muriate of potash"),
    ("DEM", "Digital Elevation Model: the height of the land"),
    ("DES", "Directorate of Economics and Statistics, Ministry of Agriculture and Farmers Welfare"),
    ("ET0", "Reference evaporation: daily water use of a grass field"),
    ("FAO", "Food and Agriculture Organization of the United Nations"),
    ("ICAR, CRIDA", "Indian Council of Agricultural Research, and its Central Research Institute for Dryland Agriculture"),
    ("Intercropping", "Growing two crops in alternate rows of the same field"),
    ("Kharif, rabi, summer", "Crops sown in June and July, in October and November, and in January and February"),
    ("Kc", "Crop coefficient: its water use compared with grass"),
    ("KVK", "Krishi Vigyan Kendra, a farm science centre for a district"),
    ("Mandi", "Wholesale market for farm produce"),
    ("mm of water", "1 mm on one acre is about 4,047 litres"),
    ("MODIS", "A NASA instrument that measures the greenness of land every few days"),
    ("MPKV, PDKV", "The state agricultural universities at Rahuri and Akola"),
    ("MSP, FRP", "Minimum Support Price, and Fair and Remunerative Price for sugarcane. Both are announced by the central government"),
    ("n", "Number of past harvests entered by the farmer (Equation 5.2)"),
    ("N, P2O5, K2O", "Nitrogen, phosphate and potash, the three main plant foods in fertiliser"),
    ("NDVI", "Normalised Difference Vegetation Index: how green the land is, from light measured by a satellite"),
    ("Quintal", "100 kilograms"),
    ("Red edge", "A narrow band of light between red and near-infrared that reacts to leaf colour"),
    ("Root zone", "The depth of soil from which the roots can take water"),
    ("Typical error", "The middle (median) error: half of the estimates were closer than this and half were further off"),
]
t = doc.add_table(rows=0, cols=2)
t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
for a, b in WORDS:
    row = t.add_row()
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    cell(row.cells[0], a, 4.4, 11, True, pad=(0, 50), line=1.5)
    cell(row.cells[1], b, WIDTH - 4.4, 11, pad=(0, 50), line=1.5)

# ---------- 1 introduction ----------
H1("Introduction")
H2("The problem")
para("Before sowing, a farmer needs to know which crops do well nearby, how much they usually yield, how often they fail and whether they need irrigation. The government already publishes much of this. But it comes as large tables, which are hard to use in a village.")
para("A farmer also needs figures for one field, and a district average cannot give those. It does not say how many bags of urea three acres need, whether Friday is a good day to spray, or which corner of the field is always weak. This advice exists too, but we had to collect it from price announcements, university bulletins, weather services and satellite archives, which is more than we can expect a farmer to do.")
para("The third problem is trust. It is easy to build a site that shows an exact number, and we did that ourselves in our first version. It is much harder for a farmer to tell whether the number came from a real harvest, and a wrong one can cost a season. So we wanted to build something useful that also shows where each figure comes from and how far it can be trusted.")
H2("What is already known, and the gap")
para("Much work has already been done on each part of this problem. Earlier studies predict yield, suggest crops from soil values, compare fields by satellite and recognise leaf diseases from photos, and the government runs apps and chatbots for farmers (Chapter 2).")
para("What we did not find was one tool that starts from the official harvest record of a district in Maharashtra, carries it down to one field, and tells the farmer how far each figure can be trusted. Our project tries to fill that gap.")
H2("Purpose of the project")
para("**Our aim is to put official farm records, weather and satellite images into one simple place, in the farmer's own language, and to be open about what we do not know.**")
para("We kept one rule throughout the project: we would rather have a smaller feature that works and can be traced to its source than a bigger one that cannot.")
H2("Objectives")
para("Table 1.1 lists what we wanted the project to do for a farmer, our reason for each objective, and what we built for it.")
table(["What we wanted to do", "Why", "What we built"], [
    ("Cover most of Maharashtra and its main crops", "Our first version had only eight districts, so most farmers could not use it", f"{len(P['districts'])} districts and {len(CROPS)} crops (Chapter 3)"),
    ("Use only data that we can trace to its source", "Our first models had learned from data that was not real", "Official tables, stored with their origin, date and checksum (Chapter 3)"),
    ("Suggest crops and estimate their yield", "This is the first decision of every season", "A ranked list with reasons, and a yield range that we tested on past harvests (Chapters 5 and 7)"),
    ("Use satellite images only where they really help", "A satellite map looks convincing even when it adds nothing", "Field checks that passed our test. We left images out of the yield (Chapter 7)"),
    ("Give advice for one farm, and not only a district", "Our district pages were correct but too general to act on", "My farm, with harvest, income, fertiliser, weather and a field view (Chapter 4)"),
    ("Stay with the farmer for the whole season", "One page of figures does not help in week seven", "A week-by-week roadmap from land preparation to harvest, with the water to give, that changes with the farmer's answers (Chapters 4 and 5)"),
    ("Know more about the marked land", "After marking a field, our map told very little about it", "Past seasons since 2018, rain and dry spells, slope and nearby water (Chapter 4)"),
    ("Plan two crops on one field", "Many farmers here do not put all their land under one crop", "Row ratios from ICAR, or separate parts, with money and risk beside each other (Chapter 4)"),
    ("Show what may go wrong", "A usual year is only half of the decision", "Cost sheet, income target, rent or buy, and the district's own bad seasons (Chapter 4)"),
    ("Give something that can be kept", "A web page is gone when the phone is", "My farm report, a PDF in English or Marathi (Chapter 4)"),
    ("Help when a plant looks sick", "A wrong guess can lead to a wrong spray", "A leaf scan for seven crops, including cotton and sugarcane (Chapter 4)"),
    ("Let farmers ask in their own language", "Typing is hard for many people", "A helper in Marathi, Hindi and English, by voice or text (Chapter 4)"),
    ("Be open about what we do not know", "The farmer pays for a wrong answer, not us", "A Data and limits page on the site, and Chapter 7 of this report"),
], [5.0, 5.2, 6.0], "Our objectives and what we built for each.")
para("Our work also follows the course outcomes of the B.Tech final year project at COEP Technological University. We planned and built a complete system (CO 1), used modern tools for data, satellite images and the web (CO 2), studied earlier work and tested our own results on unseen data (CO 3), and reported them clearly, both in this report and in three languages on the site (CO 4).")
H2("Who it is for")
para("We built the site for farmers in Maharashtra who decide what to sow, and for the family members who often use the phone for them. It is also meant for extension officers and Krishi Vigyan Kendra (KVK) staff, who advise farmers and want the district record at hand.")
para("We see KrishiDrishti as a starting point for a decision. It cannot replace a soil test, a KVK or an agriculture officer, and we say this on the pages where it matters. The parts of the site follow the farming season.")
picture("journey", "How the parts of the site follow the farming season.", 12)
H2("Scope")
para("KrishiDrishti joins krishi, farming, and drishti, sight. By **yield forecasting** in our title we mean the harvest to expect, as a range from past official harvests. **AI** reads leaf photos, words the plan and answers questions. For the yield a plain average did as well, so we use that.")
para("We had to draw a line between what we could support with data and what we could not.")
table(["Included", "Not included"], [
    ("34 districts of Maharashtra", "Mumbai City and Mumbai Suburban, which have almost no farming"),
    ("30 crops: 20 field crops and 10 fruit, vegetable and spice crops", "Crops without a usable official record"),
    ("Yield to expect, with a range, from past harvests", "The exact harvest of this year"),
    ("Government support price, or the farmer's own price", "A live market price feed"),
    ("Published fertiliser doses, adjusted to a soil test", "Pesticide names and doses"),
    ("Water for 24 crops, worked out from weather, soil and crop stage", "A watering plan for fruit trees and turmeric, or a reading from a sensor in the field"),
    ("What past bad seasons did to the harvest", "A promise of income, or a forecast of the season"),
    ("Two crops in rows or on separate parts", "The extra harvest that two crops in rows can give, as no district record exists"),
    ("Hints from satellite images", "Soil nutrients, soil type or yield read from a satellite"),
], [8.1, 8.1], "What we included and what we left out.")
H2("Main contributions")
para("These are the parts of the work that we consider our main contributions:")
bullets(
    "One cleaned record of official harvests, with every figure linked to its source.",
    "A yield range tested on past harvests, with the error shown to the farmer.",
    "A fair test of machine learning and satellite images against a plain average.",
    "A season plan for one farm that counts the water in the soil every day, and changes when the farmer says what really happened.",
    "Checks on real places before we used a map. The world soil map failed them.",
    "Two crops on one field, and bad seasons, worked out from the district's own record.",
    "The same plan as a PDF in English or Marathi, with a label on each figure.",
    "A leaf scan that can say \"not sure\", and a helper whose amounts are checked.",
)
H2("Organization of the report")
para("Chapters 2 to 4 cover earlier studies, the system with its data, and the website. Chapters 5 to 8 cover our methods, testing, results and conclusions. The appendices hold the commands and the full lists.")

# ---------- 2 literature ----------
H1("Review of Literature")
H2("Choosing a crop and estimating its yield")
para("Precision agriculture means managing each piece of land by its own needs instead of by an average (Gebbers & Adamchuk, 2010). For the choice of crop, Pudumalar et al. (2017) combined four simple models by majority vote to suggest a crop from the soil values of a site in India. Systems like this learn from a table of soil values with a crop name in each row, so their advice is only as good as the table. We learned this from our own first version, where the origin of the table was unclear (Chapter 3).")
para("For yield, van Klompenburg et al. (2020) reviewed 50 studies and found that temperature, rainfall and soil type were the most used inputs, and neural networks the most used method. Paudel et al. (2021) built a careful baseline for five crops in three European countries. They made sure that nothing from the test years leaked into training, and they compared their models with a simple method that uses only the trend or the average. Tree methods such as Random Forest (Breiman, 2001) and LightGBM (Ke et al., 2017) are common choices for tables of this kind, and we used both in our first version.")
para("We took two habits from these papers. We test only on years that the method has not seen, and we compare every model with a plain average. The second habit changed our product, as we show in Chapter 7. Table 2.1 sums up these studies.")
table(["Study", "What was done", "What it means for our project"], [
    ("Pudumalar et al. (2017)", "Crop suggested from soil values by a vote of four models", "Needs soil values for each site, which most farmers do not have at hand"),
    ("van Klompenburg et al. (2020)", "Review of 50 yield studies chosen from 567", "Weather and soil are the usual inputs"),
    ("Paudel et al. (2021)", "Regional yield of five crops in three countries, compared with a simple baseline", "A model must beat a plain average to be worth using"),
    ("Our work", "Official district harvests of 20 field crops, tested on later years", "The plain seven-year average did as well as LightGBM and is used"),
], [4.0, 6.0, 6.0], "Studies on crop choice and yield.")
H2("Watching crops from space")
para("Healthy leaves absorb red light and reflect near-infrared light. NDVI turns this into one number and has been used since the first Landsat satellite (Rouse et al., 1974). NASA's MODIS instrument has measured it over the whole world since 2000 (Huete et al., 2002), which gave us a long record for each district. For single fields we needed finer images. The European Sentinel-2 satellites see squares of 10 to 20 metres (Drusch et al., 2012), small enough to look inside many fields, and they also measure the red edge, the part of the light near 700 nanometres that responds to the chlorophyll in a leaf (Gitelson et al., 1996).")
para("Whether such images can measure the harvest of a small farm is a harder question. Burke and Lobell (2017) compared images with detailed visits to thousands of maize fields in Kenya. The agreement (R-squared) was at most about 0.4, and it depended strongly on how well the fields had been measured on the ground. We have no such measurements for Maharashtra. So we only tested whether images improve the district estimate, and for one field we use them just to compare its parts with each other and with the land around it.")
para("For soil moisture, satellites and ground stations leave gaps. ERA5-Land fills them with a land model driven by past weather (Muñoz-Sabater et al., 2021). We use it knowing that it describes an area several kilometres wide and not a single field. Table 2.2 lists these sources and how we use them.")
table(["Source or study", "What it offers", "How we use it"], [
    ("Huete et al. (2002)", "MODIS greenness of the whole world since 2000", "How green a district was in the last monsoon"),
    ("Drusch et al. (2012)", "Sentinel-2 images with squares of 10 to 20 metres", "Comparing the parts of one field"),
    ("Gitelson et al. (1996)", "Link between the red edge and chlorophyll", "Finding leaves that are paler than they should be"),
    ("Burke and Lobell (2017)", "Yield of small maize fields from images, checked by field visits", "A reason not to show a satellite yield without field data"),
    ("Muñoz-Sabater et al. (2021)", "Soil moisture from a land model", "Whether the area is drier or wetter than usual"),
], [4.2, 6.2, 5.6], "Satellite and weather sources in the literature.")
H2("Recognising leaf diseases from photos")
para("Most work on leaf diseases became possible because of open photo collections. PlantVillage holds photos of single leaves taken under controlled conditions (Hughes and Salathé, 2015). Mohanty et al. (2016) trained a network on 54,306 of them and reached 99.35% on photos of the same kind, but only 31.4% on photos from other sources. Ferentinos (2018) also reported a success rate above 99% on a larger collection. Singh et al. (2020) collected PlantDoc, 2,598 pictures from the internet with real backgrounds, and showed that training on such pictures improves the result by up to 31%.")
para("What we learned from these papers is that a high score on one collection says little about a photo from a farmer's phone. For our scan we also needed networks small enough to run without a graphics card, such as MobileNetV2 (Sandler et al., 2018) and EfficientNet (Tan & Le, 2019). The papers we read report how often a model is right. For a farmer we also wanted the scan to be able to say \"not sure\", so we added that ourselves. Table 2.3 sets these studies beside our work.")
table(["Study", "Photos and result", "What it means for us"], [
    ("Mohanty et al. (2016)", "54,306 photos. 99.35% on the same kind, 31.4% on others", "Scores must be reported with the origin of the photos"),
    ("Singh et al. (2020)", "2,598 pictures with real backgrounds", "Field photos are needed for training and for testing"),
    ("Sandler et al. (2018), Tan and Le (2019)", "Small and efficient networks", "The scan can run on an ordinary computer"),
    ("Our work", f"4,318 photos of cotton and sugarcane. {pct(cane['right_condition'], cane['photos'])} and {pct(cotton['right_condition'], cotton['photos'])} right on unseen photos", "Can answer \"not sure\", and refuses other plants"),
], [4.4, 6.0, 5.6], "Studies on leaf disease recognition.")
H2("Language models for advice")
para("A language model can explain figures in Marathi or Hindi and answer free questions, but it can also state a wrong dose with full confidence. Lewis et al. (2020) let the model look up documents before it answers, so that the answer rests on text that can be checked. We followed the same idea in our helper, which looks up our own records first. We then added a second step of our own: a program compares every amount in the answer with those records and throws the answer away if one does not match (Chapter 5).")
H2("Water, mixed crops and bad seasons")
para("For the amount of water a crop needs, the usual reference is FAO Irrigation and Drainage Paper 56 (Allen et al., 1998). It starts from the water that a grass field would use in the day's weather, multiplies it by a coefficient for the crop and its stage, and keeps a daily account of the water left in the root zone. We chose this method because every number in it is printed, so an officer can check our result by hand. Its weak side is that it knows only what it is told. A wrong soil type or a forgotten watering makes the count wrong, so we ask the farmer about both.")
t_tur = PAIRS["trials"]["soybean_tur"]
half = [t_tur["together"][c] / t_tur["alone"][c] for c in ("soybean", "tur")]
para(f"Growing two crops in alternate rows is old practice in dry areas, and ICAR publishes the row ratios that did well at its research centres. In one trial at Parbhani in 2014, soybean and tur in rows gave {p0(100 * half[0])} and {p0(100 * half[1])} of what each gave alone. Together that is as much as {sum(half):.2f} fields of single crops. This is a trial farm in one year, so we show such results beside our figures and do not add them to the farmer's income.")
para("For bad seasons, ICAR's dryland institute CRIDA and the state universities wrote a contingency plan for each district around 2011. The plans say what to sow when the monsoon is two, four, six or eight weeks late, and what to do in a dry spell, in floods and in heat. They are long documents in English, and we wanted a farmer to see only the few lines that fit the crop.")
table(["Source", "What it offers", "How we use it"], [
    ("Allen et al. (1998), FAO paper 56", "Daily crop water use from weather, crop and stage", "The water part of the season roadmap"),
    ("ICAR (2022), Indian Farming", "Row ratios tested for dry areas", "The pairs in Two crops together"),
    ("Trials at Parbhani and Nagpur", "Harvest of two crops in rows against one crop", "Shown beside the plan, not counted in it"),
    ("District contingency plans of ICAR-CRIDA", "Steps for a late monsoon, dry spells, floods and heat", "The steps under \"If things do not go to plan\""),
], [4.8, 5.6, 5.6], "Sources behind the season plan.")
H2("Services that already exist")
para("The government already runs several digital services for farmers, and we are not trying to replace them. What we wanted to add is the combination: official harvest history, a plan for one field, and an honest statement of error, in one place and in three languages.")
table(["Service", "What it offers", "What we add"], [
    ("Meghdoot (IMD, IITM and ICAR)", "Weather forecast and crop advice twice a week, by district and block", "Weather tied to the farmer's own sowing date, beside yield, income and fertiliser"),
    ("Kisan e-Mitra (Ministry of Agriculture)", "A voice chatbot, first made for questions on PM-KISAN", "Answers on crops, doses, dates and weather that must match our records"),
    ("MahaVISTAAR-AI (Government of Maharashtra)", "Advice, market prices, weather and scheme guidance in local languages", "The long official harvest record, the measured error, and a satellite check of one field"),
    ("Krishi-DSS (Ministry of Agriculture)", "A national map platform with satellite, weather and soil information", "One farmer and one field, in plain words"),
], [4.4, 5.6, 6.2], "Related government services. Described from their public pages in the references. We did not test them ourselves.")
H2("Gaps that this project addresses")
para("From this review we picked out the gaps that we could do something about:")
bullets(
    "**The origin of the data.** Many tools are judged by their score and not by their data. Every figure in our project can be traced to an official table or document.",
    "**A fair comparison.** We publish how each model did against a simple average.",
    "**From the district to the field.** Official statistics stop at the district, and advice is spread over many bulletins. In My farm we bring them together for one field.",
    "**Honesty about doubt.** We show ranges, refusals and missing figures.",
    "**Language.** The site and the helper work in Marathi, Hindi and English.",
)

# ---------- 3 history, system and data ----------
H1("System Architecture and Data")
H2("The first version")
para("We finished our first version on 2 December 2026. It had four parts:")
bullets(
    "**Crop ranking.** A Random Forest model (70%) and a set of range scores (30%) ranked 13 crops for a point on the map.",
    "**Yield.** A LightGBM model predicted kilograms per hectare, blended with a greenness reading from Sentinel-2.",
    "**Field notes.** Google's Gemini wrote advice from the outputs of these models.",
    "**Leaf scan.** A MobileNetV2 model named one of 18 conditions for five crops.",
)
para("It covered Pune, Nashik, Ahilyanagar, Satara, Solapur, Sangli, Kolhapur and Latur. The pages worked and the models reported high scores. Then we checked where our numbers actually came from.")
H2("What the audit found")
para("We went through the first version part by part, and wrote down each problem and what we did about it.")
table(["First version", "Problem", "What we did"], [
    ("Crop model trained on a Kaggle table mixed with generated rows", "The table's rainfall scale did not match Maharashtra's. The stored accuracy of 74.8% measured the same mixture, not farms", "We replaced it with a ranking from official district records"),
    ("Yield model trained on yields made by a formula", "Its R-squared of 0.97 measured how well it copied the formula, not real harvests", "We replaced it with official harvests, and tested on years the method had not seen"),
    ("Greenness from Sentinel-2", "A correction needed since January 2022 was missing, so values were too low", "We corrected it, and use it only where our test showed that it helps"),
    ("Eight districts inside a map box", "Most of the state was left out", f"{len(P['districts'])} districts with real boundaries"),
    ("One yield figure", "Looked more exact than it was", "A range, with the measured error shown"),
    ("AI notes from model outputs", "Built on yields and nutrients that were not real", "We let AI write only from official figures, and we check its numbers"),
    ("Leaf scan naming one disease", "The name was wrong about half the time in field photos", "Healthy, sick or not sure, with possible causes, and a new model for cotton and sugarcane"),
], [4.6, 6.2, 5.4], "Problems in our first version and what we did about each.")
para("We could not repair these faults one by one, because the training data itself was the problem. So we rebuilt the project on official data. We kept the old files in the legacy folder for reference, and the website does not load them. [[then_now]] shows how the coverage changed.")
picture("then_now", "Districts covered by the first version and by the present one.", 9.5)
H2("How the project grew")
para("After that we worked in steps. We finished and tested one addition before we started the next.")
picture("timeline", "Main steps of the project in 2026.")
table(["Step", "What was added", "Why"], [
    ("Rebuild on official data", "34 districts, 30 crops, tested yield ranges, reasons for each rank, Data and limits page, three languages", "We could not trust our first version"),
    ("My farm", "Harvest, income, fertiliser in bags, dates, weather, field view, plan in plain words", "Our district pages were correct but too general"),
    ("Field by latitude and longitude", "Type or paste a point, then mark a square of the farm's size around it", "We found it hard to find one field on a satellite picture"),
    ("Mandi price", "Income at the farmer's own market price beside the government price, with steps to look up today's price", "The market often pays a different price"),
    ("Compare crops", "Two or three crops side by side for the same field", "The best match for a district is not always the best income"),
    ("Cotton and sugarcane leaf scan", "A new model trained and tested on 4,318 photos of the two crops, which can refuse other plants", "These are major crops of the state and the old model did not know them"),
    ("Field history and soil moisture", "Patches that are weak every year, pale leaves, a warning when the marked land is not farmland, soil moisture against ten past years", "Greenness today does not tell a farmer where a lasting problem is"),
    ("Schemes and news", "Nine schemes with sources, and state farm news in short summaries", "Farmers can miss money and deadlines"),
    ("Voice helper", "Spoken or typed questions and answers, with language buttons in the helper window", "Typing is hard for many users"),
    ("New design", "New home page, colours, icons, navigation and phone layout", "We wanted it to look clear and serious, and to be easy to use outdoors"),
    ("Season roadmap", "Four steps at the start of My farm, then stages, jobs, fertiliser and water for every week until harvest. It also works for a crop that is already growing", "The page told a farmer about today, but not about the season"),
    ("Follow your crop", "Jobs to tick, a weekly check of five questions, and a plan that changes with the answers", "A plan made at sowing is soon wrong"),
    ("About this land", "Past seasons since 2018, rain and dry spells, slope, nearby water, and a soil test by hand", "We marked a field ourselves and noticed how little the site then said about it"),
    ("Two crops together", "Rows or separate parts, with money, risk, water and work of both crops", "One crop on all the land is a risk"),
    ("Money, machines and risk", "Cost sheet, income target, rent or buy, and what bad seasons did in the district", "The usual harvest alone can lead to a loan that cannot be paid back"),
    ("My farm report", "The plan as a PDF in English or Marathi", "To keep, to print, and to show to an officer or a bank"),
], [3.9, 7.1, 5.2], "What we added after the first version, in order.")
H2("Architecture")
para("We built KrishiDrishti as one website and one server. The farmer's browser shows the pages, and our server, written in Python, works out the figures from files on its own disk. We call outside services only for things that change, such as the weather, or that are too large for us to store, such as satellite images.")
picture("architecture", "The parts of the system. Yellow boxes are outside services.")
para("We chose this design for two reasons. The main figures need only our own server, with no database and no model file, so there is less that can break. And because every figure about a crop comes from the same file, the district page, My farm and the helper cannot disagree.")
H2("Technology used")
para("We chose tools that are free for a student project and that run on an ordinary laptop.")
table(["Part", "Technology", "Why"], [
    ("Website", "React 18, TypeScript, Vite, React Router, i18next for languages", "One code base for phone and laptop, with checked types"),
    ("Maps", "Leaflet with Esri World Imagery for fields. District map drawn from the boundary file", "We need a satellite picture to find a field"),
    ("Server", "Python, FastAPI", "The data work is in Python too, so our tests can use the same code"),
    ("Data building", "pandas, NumPy, and LightGBM for the comparison", "Cleaning, testing and building the product file"),
    ("Satellite reading", "rasterio, pystac-client, Microsoft Planetary Computer", "Reads only the few pixels of one field, not whole images"),
    ("Farm report", "PyMuPDF, with the Mukta font for Marathi and English", "It joins Marathi letters correctly and needs no other program"),
    ("Leaf models", "EfficientNet-B0 run with ONNX Runtime, MobileNetV2 run with TensorFlow", "Both run on an ordinary processor"),
    ("Language and voice", "Google Gemini, and the browser's own speech recognition and voices", "Marathi and Hindi, with a free daily allowance"),
    ("Checks", "pytest, TypeScript compiler, browser runs", "To find mistakes after every change"),
], [3.0, 7.4, 5.8], "Main technologies we used.")
H2("What happens when a farmer opens My farm")
para("These are the steps from the first answer to the finished plan:")
numbered(
    "The farmer enters the district, acres, season, water and a crop, and then, if wanted, marks the field and says whether the crop is already growing. We store the answers in the browser, so they are there next time.",
    "The browser sends them to our server, which finds the official record for that district, crop and season.",
    "The server adjusts the district figure using the farmer's past harvests, then works out income, bags of fertiliser and dates. It stores nothing about the farm.",
    "The browser then asks for the weather, the season roadmap, and the costs and bad seasons. For the first two, the server reads past weather and the forecast from Open-Meteo, at a point rounded to about 10 km, and counts the water in the soil day by day.",
    "If the farmer marks the field, the server reads the satellite pixels for it, compares them with nearby farmland and sends back coloured squares. It also reads the height of the land, nearby water and the past seasons.",
    "When the farmer ticks a job or answers the weekly check, the browser sends the answers with the next request and the plan is worked out again.",
    "If the farmer asks for a plan in words, the figures go to Gemini. The text comes back only if it passes a check on its numbers.",
    "If the farmer asks for the report, the server works out the same figures once more, draws the PDF in memory, sends it and forgets it.",
)
H2("Size of the project")
para("To give an idea of the size of the work, we counted the main parts.")
table(["Item", "Count"], [
    ("District, crop and season records", n(len(RECS))),
    ("Yearly harvest records behind them", n(clean["rows"])),
    ("Tables stored with a checksum", str(len(M))),
    ("Support prices, fertiliser doses and calendars typed from official documents", f"{len(G['prices'])} crops, {len(G['doses'])} doses, {len(G['calendar'])} calendars"),
    ("Government schemes", str(len(SCHEMES["schemes"]))),
    ("Crops with stages and water needs", str(len(ROAD["crops"]))),
    ("Pairs of crops with an advised row ratio", str(len(PAIRS["pairs"]))),
    ("Crops with a cost survey", str(len(COSTS))),
    ("Contingency plans read for bad seasons", str(len(BADYEARS["regions"]))),
    ("Automated tests", str(TESTS)),
    ("Languages", "3"),
], [9.7, 6.5], "The project in numbers.")
H2("Rules we followed")
para("From the download to the website, we kept the data under a few simple rules.")
bullets(
    "**Government tables first.** We use scientific sources only for what the government does not publish.",
    "**No Kaggle data and no generated yields** in the product. We wrote an automated test that checks this.",
    "**Keep the original.** We save the Maharashtra rows of each table before any cleaning.",
    "**Name the source where the figure is shown**, with the page number where we have one.",
    "**If we find no source, we say so** instead of filling the gap.",
)
picture("pipeline", "From the official tables to the website.")
H2("Tables behind the district figures")
para("The district figures rest on public tables that we downloaded and stored.")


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
    ("soil_health", "Soil test results, 8 districts", "Soil Health Card nutrient status. Ministry of Agriculture; table compiled by us"),
    ("boundaries", "District map", "geoBoundaries India, district level"),
    ("climate", "Past dry, wet, late and hot seasons, and our tests", "NASA POWER monthly rainfall and temperature"),
    ("cost_of_cultivation", "Guide figures beside the farmer's own costs", "Cost of Cultivation. DES. It ends in 2021-22"),
]
table(["Used for", "Dataset and publisher", "Years", "Rows"],
      [(use, name, yrs(k), n(M[k]["rows"])) for k, use, name in SRC], [4.0, 7.7, 2.9, 1.6],
      "Tables stored with the project. Rows are for Maharashtra after filtering.")
H2("Documents behind My farm")
para(f"Support prices, doses and dates are published as announcements and bulletins, not as tables, so we could not download them like the rest. We read {len(G['sources'])} documents for them, typed the figures by hand into one file, farm_guide.json, and noted the source of each entry. The season plan needed more documents of this kind, and for these we made three more files: roadmap_guide.json for stages and water, pairs.json for two crops, and contingency.json for bad seasons.")


def titles(*keys):
    return ". ".join(f"{G['sources'][k]['title']}, {G['sources'][k]['publisher'].split(',')[0]}" for k in keys)


table(["Used for", "Source"], [
    ("Support prices", titles("msp_kharif", "msp_rabi", "frp")),
    ("Fertiliser doses", titles("icar_kharif", "icar_rabi", "cotton_state") + ". Research recommendations of PDKV Akola (2017, 2020, 2021 and 2023) and MPKV Rahuri (2021-22)"),
    ("Dates for the season", titles("icar_kharif", "icar_rabi")),
    ("Reading a soil test", titles("iiss", "soil_adjust")),
    ("Crop stages and water", "Crop evapotranspiration (paper 56) and Irrigation scheduling, FAO. Season length and spacing also from MPKV Rahuri (2024) and PDKV Akola (2019)"),
    ("Two crops in rows", "Efficient intercropping systems, Indian Farming, ICAR (2022). Kharif advisory, ICAR. Cotton package of the state. MPKV Rahuri. Trials at Parbhani and Nagpur"),
    ("Bad seasons", "Contingency plans of ICAR-CRIDA and the state universities for " + ", ".join(v["district"] for v in BADYEARS["regions"].values()) + ", one for each region"),
    ("Machines", "Articles of ICAR (2025) and the farm university at Raichur (2015), and teaching notes on machinery costs"),
], [4.0, 12.2], "Documents we read by hand. The references give their addresses.")
H2("Services read live")
para("Some information changes too often to store, so we read it when it is needed.")
table(["Service", "What is read", "When"], [
    ("Open-Meteo forecast", "Seven days of rain, temperature and wind", "When My farm or the helper needs it, kept for an hour"),
    ("Open-Meteo archive", "Daily rain, and ERA5-Land soil moisture, for this and the last ten years", "The same, kept for 12 hours"),
    ("Copernicus Sentinel-2 Level-2A", "Red, near-infrared and red-edge light at 10 to 20 metres, with the cloud mask", "When the farmer checks a field"),
    ("Open-Meteo, daily evaporation and rain", "Reference evaporation and rain of the last ten years and the next seven days", "For the season roadmap and About this land. Finished years are kept on the server by place"),
    ("Copernicus DEM GLO-30", "Height of the land every 30 metres", "When the farmer marks a field"),
    ("JRC Global Surface Water 2021", "Where water stood, and for how many months of the year", "When the farmer marks a field"),
    ("ESA WorldCover 2021", "Which pixels around the field are farmland", "When the farmer checks a field"),
    ("Esri World Imagery", "Pictures for the map", "When the map is open"),
    ("Mahasamvad, Government of Maharashtra", "Press releases", "About every three hours"),
    ("Google Gemini", "Wording of plans, news summaries, the helper and its voice", "When asked, or when new releases arrive"),
], [4.6, 7.0, 4.6], "Outside services that the site reads live. We read Sentinel-2, the height map, the water map and WorldCover through Microsoft Planetary Computer.")
H2("Photos behind the leaf scan")
para("The leaf scan learned from open photo collections. We show the conditions that it knows for sugarcane and cotton.")
table(["Crop", "Collection", "Made by", "Licence"], [
    ("Sugarcane", "Sugarcane Leaf Disease Dataset, 2022", "S. Daphal and S. Koli, Savitribai Phule Pune University", "CC BY 4.0"),
    ("Cotton", "SAR-CLD-2024", "P. Bishshash and others, Daffodil International University, Bangladesh", "CC BY 4.0"),
    ("Other plants, to teach the model to refuse", "MH-SoyaHealthVision, 2024, and photos from the two collections below", "S. Shinde and V. Attar, COEP Technological University", "CC BY 4.0"),
    ("The five older crops", "PlantDoc, 2020", "D. Singh and others", "CC BY 4.0"),
    ("The five older crops", "PlantVillage, 2015", "D. Hughes and M. Salathe", "CC BY-SA 4.0"),
], [3.6, 4.8, 5.4, 2.4], "Photo collections behind the leaf scan. We credit their makers on the site as the licences ask.")
row_of(["leaf_samples_sugarcane"], "Sugarcane conditions the scan knows. Test photos by Daphal and Koli, CC BY 4.0, cropped.", WIDTH)
row_of(["leaf_samples_cotton"], "Cotton conditions the scan knows. Test photos by Bishshash and others, CC BY 4.0, cropped.", 12.5)
H2("Schemes")
para(f"We collected nine schemes from government pages and checked them by hand on {int(SCHEMES['checked'][8:])} December 2026. Each carries its source, such as Mahasamvad, the Press Information Bureau, myScheme or the scheme's own portal, and Appendix V lists them all. Rules and deadlines change, so this list has to be checked again before each season.")
H2("How a figure can be traced")
para("For every table, we record the publisher, web page, row count, years, download time and SHA-256 checksum in the file data/official/manifest.json. A checksum is a fingerprint: if one digit in the file changes, the fingerprint changes, and one of our automated tests fails.")
para("Take the 5.4 quintals per acre that we show for soybean in Latur. It is the plain average of seven yearly figures. We list them on the crop's page, and anyone can find them again in the ministry table we stored and in the same table on the India Data Portal.")
H2("What to know about the sources")
bullets(
    "We downloaded the ministry, census and horticulture tables from the India Data Portal of the Indian School of Business, which republishes government tables, and not from the ministry's own site.",
    "We compared the two yield tables where they overlap, about 6,700 rows. They agree exactly. DES records cotton in bales of 170 kg, so we convert it.",
    "The ECOCROP values come from a copy kept by the OpenCLIM research project.",
    "We compiled the Soil Health Card table ourselves for the first version, and have not checked it again against the portal.",
    "The monsoon of 2025 is missing from the host's MODIS archive, so we based the usual greenness on the other seasons since 2016.",
)
H2("Coverage")
para(f"We cover every district except Mumbai City and Mumbai Suburban, with {len(RECS)} combinations of district, crop and season.")
picture("season_records", "Number of district and crop combinations in each season.", 13)
lowest = sorted(cover.items(), key=lambda x: x[1])
para(f"Our coverage is thinnest in the Konkan and the far east: {lowest[0][0]} has {lowest[0][1]} crops. Fewer crops are widely grown there, and the records are thinner. We leave a crop out when the records cannot support it, so a missing crop is not proof that it cannot grow. [[coverage_map]] shows the number of crops in each district, and [[yield_maps]] the usual yield of four of them.")
picture("coverage_map", "Number of crops shown in each district. Darker means more.", 13, alt="Map of Maharashtra with the number of crops in each district")
picture("yield_maps", "Usual yield of four crops in quintals per hectare, from the records behind the site. Blank districts have too little of the crop, or a record that repeats the same figure.", 14.5)

# ---------- 4 the website ----------
H1("The Website, Feature by Feature")
para("We took all pictures in this chapter from the working site on 4 December 2026. The example farm is made up: five acres of gram in Latur, sown on 5 November, with harvests, price and costs that we invented for the demonstration. Where another example shows a part better, we say so. The official records, government prices, weather and satellite images in the pictures are real.")
H2("Home page")
para("We kept the home page to one question, the district, and it leads straight to a farm plan or to the helper. Below it we placed the four tools, the latest government news and a short statement of what the site can and cannot tell.")
picture("home_full", "The whole home page on a laptop.", 13.5, tallest=14)
H2("My district: finding crops")
para("We ask the farmer three questions, with a fourth that is optional:")
bullets(
    "**District.** It can be picked from a list, by tapping the map, or with the phone's location. We work out the district inside the phone, so the position is never sent to our server.",
    "**Season.** Kharif, rabi, summer, or year-round for sugarcane, fruit and turmeric.",
    "**Water.** Rain only, some irrigation, or assured irrigation.",
    "**Soil pH, optional.** It is printed on the Soil Health Card.",
)
picture("district_form", "Choosing a district, season and water source.", 14.5)
para("The list appears at once. For each crop we show a match label, a yield range and the reasons, good and bad. If the farmer has rain only, we move crops that are normally irrigated in that district out of the list and name them separately. If the records cannot support any crop, we say so instead of forcing a suggestion. [[district_cards]] shows the list for Latur.")
picture("district_cards", "Crops for Latur in the rabi season. Each tick or warning is a fact from the official record.", 15)
para("Under the list we added two pieces of background: how green the district's farmland was in the last monsoon and, for eight districts, the results of soil tests.")
picture("district_extra", "Season greenness and Soil Health Card results for Latur.", 15)
H2("One crop in detail")
para("Each crop opens to its full record. We show the range and how we worked it out, every official harvest on a chart, the area and its change, the state average, the irrigated share and the suitable soil pH. The same harvests can be read as a table, and a button carries the crop over to My farm.")
picture("crop_page", "The official record of soybean in Latur. The shaded band is the expected range and the dashed line is the average it is built on. The harvest of the 2015-16 drought is among the lowest.", 14)
H2("My farm: the first four steps")
para("My farm is the main part of the site. We did not want a long form to stop anyone from getting a plan, so it starts with four short steps, and two of them can be skipped. In the first two the farmer gives the district, acres, season and water, and picks a crop. The crop list uses the same ranking as the district page, and next to each crop we show the value of a usual harvest at the government price.")
picture("farm_form", "Steps 1 and 2: the field and the crop. The money is the usual harvest at the government price, before costs.", 13)
para("In step 3 the farmer can mark the field by tapping its corners on a satellite picture or by using the phone's location. When we tried this ourselves, we found it hard to pick out one field on the picture, so we added a third way: typing a latitude and longitude. A pair copied from a map app can be pasted into the first box. Around a point, one press marks a square of the size of the farm.")
picture("field_mark", "Step 3: finding a field by latitude and longitude and marking a square of five acres. The point is an example near Latur.", 13.5, tallest=13.5)
para("In step 4 we ask where the farmer is now. If nothing is sown yet, the plan starts with the work before sowing. If the crop is already growing, we ask for the sowing date, the last watering and the fertiliser given so far, and the plan starts from today. The soil type and the way of watering are asked here too, because the water advice depends on them.")
picture("farm_now_step", "Step 4: a crop that is already growing. An empty box is allowed, and the page then says what it has assumed.", 13)
para("Everything else is optional and only makes the plan fit the field better: up to three past harvests, the expected price, the costs, and the values on the Soil Health Card. We keep prices and harvests separately for each crop.")
picture("farm_more", "Optional details for the example farm.", 13, tallest=11.3)
H2("About this land")
para("When we marked a field in an earlier version, the site told us how green it was and little more. We asked ourselves what else can be known about a piece of land from public data, and added this panel. For the marked land it shows:")
bullets(
    "**What stood there in past years.** One box for each summer, monsoon and winter since 2018 says whether the land was green, a little green or bare, with the rain of that year below. A field that is green in most winters has had water for a second crop.",
    "**Rain and dry spells.** The usual monsoon rain, the driest and the wettest of ten years, and how often the rain stopped for 14 days or more.",
    "**Slope.** How steep the land is and, if it is steep enough to tell, which way it falls.",
    "**Water nearby.** The nearest river, lake or dam within 3 km, and whether it holds water all year.",
    "**Soil type by hand.** We found no soil map that was good enough (Chapter 7). So we describe a two-minute test from FAO, in which wet soil is pressed into a ribbon between the fingers.",
)
para("We say on the page that the satellite sees only that something green stood there. It cannot name the crop, and weeds look green too. [[about_land]] shows the panel for the example field.")
picture("about_land", "About this land for the example field near Latur. Green in most winters and bare in most summers, so a summer crop would need a closer look at the well.", 12.5, tallest=18)
H2("Compare crops")
para("If a farmer is not sure, they can put two or three crops side by side for the same field. We added this late in the project and did not want it to disturb the plan that already worked. It uses the same calculation, and the plan does not change unless the farmer presses \"Plan this crop\".")
para("We name the crop that leaves the most money in a middle year and in a poor year, but only when every crop has the same kind of figure. If one crop uses the farmer's own price and another the government price, we show a warning instead.")
picture("farm_compare", "Gram, jowar and safflower compared on the example farm, with example costs.", 12.5, tallest=16.5)
H2("Two crops together")
para("Farmers often do not put all their land under one crop. This part is optional, like the comparison, and the plan for one crop stays as it was. After the farmer picks a second crop of the same season, there are two ways to share the field.")
para("The first is **mixed rows**. We show only pairs for which an official body has printed a row ratio for Maharashtra, with the source. Where we found a field trial of the pair, we add what it measured. For this we use a second example, a monsoon plan for five acres near Latur with soybean and tur.")
picture("two_rows", "Soybean and tur in rows on the second example farm, with the advised ratio and a trial at Parbhani.", 13)
para("The second way is **separate parts**, for any two crops. The farmer moves a slider, and the map shows the two parts on the real field. If the satellite has seen patches that are weak every year, we place the line so that more of them fall to the crop that needs less water. This is a rule of our own, and the page says that bunds, slope and pipes matter more.")
picture("two_parts", "The same field in two parts. This field had no patch that was weak every year, so the page leaves the choice of the side open.", 13, tallest=15)
para("Below this, we show what is left in an ordinary year and in bad years for each crop alone and for the shares in between. The result is not always in favour of two crops. In this example tur alone brings the most in an ordinary year and soybean alone keeps the most in bad years, and we show that as it is.")
picture("two_money", "Money and water for different shares of soybean and tur, with example costs of ₹15,000 and ₹14,000 an acre.", 13)
para("Two crops also mean two sets of work. We put both on one timeline and mark the weeks in which heavy work or water for both falls together. If sowing one of them a little later would avoid such weeks, and the date is still inside the advised time, we suggest it.")
picture("two_time", "Both crops on one timeline, with the weeks to watch.", 13)
H2("The season roadmap")
para("This is the part we worked on most. It answers the question that a single page of figures leaves open: what do I do this week, and what comes next? At the top, the season is drawn as four stages, with a line for today. Below it stand the water in the soil now, the next watering in litres for the whole field, and the water still needed until harvest, also for a wet and a dry year.")
picture("farm_road", "The season roadmap for the example gram field on 4 December 2026, 29 days after sowing.", 14)
para("Then every week is listed with its dates, its work, the fertiliser in bags and the water. We keep the weeks of a stage folded until they are opened, because 16 open weeks were too long to read on a phone. A job that was missed is marked as late, with a note on whether it is still worth doing. We leave a week without official work empty and write \"Walk through the field once\", instead of inventing a job.")
picture("farm_weeks", "Week by week, with the second stage open. The insect check was due by 1 December and is still useful.", 14)
left = ", ".join(short(c).lower() for c in CROPS if c not in ROAD["crops"])
para(f"The roadmap works for {len(ROAD['crops'])} of our {len(CROPS)} crops. For the other {len(CROPS) - len(ROAD['crops'])} ({left}) we have no stages that suit a standing orchard or turmeric, so the page says this and shows the work we have dates for.")
H2("Follow your crop")
para("A plan made at sowing is soon wrong, because it rains on another day or the pump fails. So we ask the farmer to tick jobs and, once a week, to answer five short questions: was the field watered, how much did it rain, how do the plants look, are there insects or spots, and has flowering begun?")
para("The answers change the plan, and we show what they changed. In [[farm_follow]] the farmer had given water on 24 November. The plan now counts from that day, and the water missing from the soil is 16 mm instead of 53 mm. We set the satellite reading of the field beside the farmer's own answers. Everything stays on the farmer's phone.")
picture("farm_follow", "Following the example field in week 5, with what to do now and what the answers changed.", 13.5)
H2("This week")
para("In this panel we keep what changes from day to day:")
bullets(
    "**Work that is due**, from the season dates and the sowing date.",
    "**Alerts** for heavy rain, rain within three days, a dry week, heat and cold.",
    "**Seven days of weather**, with each day marked as fine to spray or not.",
    "**Rain since sowing**, against the same dates in the last ten years.",
    "**Soil moisture around the farm**, in the top layer and at root depth, against the same date in the last ten years.",
)
picture("farm_due", "This week for another example: wheat in Nashik sown on 14 November. Watering and the second dose of nitrogen are due.", 13.5)
H2("Harvest, income and the mandi price")
para("We show the harvest as a range for the whole field, in the unit the farmer sells, and explain beside it how far the farmer's own harvests moved the estimate. Sales are worked out for a poor, middle and good harvest. If the farmer enters costs, we also show what is left and the harvest needed to break even.")
para("If the farmer types a market price, we keep the government price beside it so that the difference is visible. We wanted to show live mandi prices as well, but the terms of the Maharashtra State Agricultural Marketing Board do not allow republishing them. So we link to its price page and explain which number to read.")
picture("farm_money", "Harvest and income for the example gram field, at the farmer's price and at the government price.", 13.5, tallest=13.3)
H2("Costs, target and machines")
para(f"Many people forget some of their costs, such as transport or their own family's work. We list ten items, and for {len(COSTS)} crops we show beside them what farms in Maharashtra spent in the government's cost survey of 2021-22. Those prices are old, so we use them only as a reminder. The calculation uses what the farmer types.")
picture("farm_costs", "The cost sheet for one acre of gram, with example costs and the survey beside them.", 12.5, tallest=13.5)
para("The farmer can also type the money they want from the crop. We work back from it and show what would have to change: the harvest, the land, the price or the costs. We then look up how often the district had such a harvest. In the example, ₹1,00,000 from five acres of gram needs a harvest that the district reached in only one of the last ten years, and the page says not to take a loan that depends on it.")
picture("farm_target", "The income target for the example field.", 13)
para("For machines we give three levels: rent for each job, small tools or sharing, and an own tractor. We found no official list of machine prices for Maharashtra, so we show none. The farmer types the price and the rent, and we compare a year of owning with a year of renting.")
picture("farm_machine", "Rent or buy, with example prices. For 30 acres of work in a year, renting costs about ₹36,000 and owning about ₹1,63,000.", 11.5, tallest=17)
H2("If things do not go to plan")
para("The income above is for a usual year, and we felt that showing only this would be unfair. So we looked up what the district's driest, wettest, latest and hottest seasons did to the harvest, and what its worst recent harvests were. We apply the same loss to the farmer's field and add a fall of 20% in the price as an example. Under each case we list the steps that the official contingency plan for the region names.")
para("The results surprised us at times. For gram in Latur, too much monsoon rain did no harm on average, and we show it that way. The worst line, a bad harvest together with a low price, leaves a small loss. It tells the farmer how much to keep aside.")
picture("farm_risk", "What other seasons would bring on the example field, and the steps for a season with little rain.", 12.5, tallest=16)
H2("Fertiliser")
para("We adjust the published dose to the soil test and turn it into kilograms and bags for the farmer's acres. We give two options, one with DAP and one without, and we name the source and the region it was written for. The roadmap shows the same bags in the week in which they are due.")
picture("farm_feed", "Fertiliser for five acres of gram, adjusted to the example Soil Health Card.", 12.5)
H2("The plan in plain words")
para("Some people would rather read a few sentences than a page of figures. At the press of a button, Gemini rewrites the figures on the page as a short plan in the chosen language. We warn on the page that AI can make mistakes and that the figures above the plan are the ones to follow. We do not send the farmer's name or field position. [[farm_plan]] shows a plan for the example farm.")
picture("farm_plan", "A plan written from the page's figures for the example farm.", 13.5)
H2("My field from space: green now")
para("A field that was marked in step 3 can also be checked from space. We read the clear Sentinel-2 images of the last 75 days and compare the field with farmland within about a kilometre. Orange squares are clearly less green than the rest of the same field, and the chart shows the field beside its neighbours.")
picture("field_green", "The check on real farmland near Jalna, with a square marked by us. About a third of it was clearly less green than the rest on 1 December 2026.", 11.5, tallest=17)
H2("My field from space: weak every year")
para("With \"Look closer\" we read images since 2018 and ask a harder question: is a patch weak again and again? If it is, the cause is more likely to be something lasting, such as shallow soil, salt or standing water, than this year's sowing. We then suggest two spots for soil samples, A in the weak patch and B where the crop does well.")
picture("field_years", "Patches that are weak every year, on the same land near Jalna. The red patch was weak in most of 17 green seasons since 2018.", 12.5)
H2("My field from space: pale leaves")
para("In the last view we look for leaves that are paler than farmland nearby that is just as green. We had hoped to say something about nitrogen here. But pale leaves can mean a lack of nitrogen, or dry soil, standing water or disease, and the image cannot tell which. So we give three things to check by hand before buying fertiliser.")
picture("field_pale", "Pale leaves on marked farmland near Nandurbar. About 37% looked paler than it should in two clear images.", 10.8)
para("If the marked land is mostly buildings, water or trees, we ask the farmer to check the corners and do not offer the closer look.")
picture("field_land", "A village near Nashik, marked on purpose. The site says that it does not look like farmland.", 10.8)
H2("My farm report")
para("A phone can be lost, and an officer or a bank may want to see something on paper. So the whole plan can be downloaded as a PDF in English or Marathi. The farmer may add a name, village and taluka, and may leave them empty.")
row_of(["report_english"], "Three of the eleven pages of a sample report in English: the cover, the weeks of the season, and what bad seasons would bring. The sample is five acres of tur near Latur.", WIDTH)
para("The report has the farm and its land, the choice of crop, the weather, every week of the season with a box to tick, water, fertiliser, money, machines, bad seasons, five next steps, and the list of sources. Each figure carries one of five labels: you told us, measured, forecast, official or estimate. On the first page we write that these are estimates and not a promise of harvest or income.")
row_of(["report_marathi"], "The same report in Marathi: the cover, the farm and its land, and the harvest and money page.", WIDTH)
para("Both languages are made from the same figures, and one of our tests checks that the money and water amounts agree. We also had to look closely at the Marathi letters, because many PDF tools do not join them correctly.")
picture("farm_report", "Making the report on the page.", 12.5)
H2("Leaf scan")
para("The farmer picks the crop and photographs one leaf. We give one of three answers: the leaf looks healthy, it looks sick, or we are not sure. For a sick leaf we list up to three possible causes, with symptoms, prevention and care taken from a named source. Unless the leaf looks healthy, the page says to show it to a KVK or agriculture officer before spraying. We never name a pesticide. [[leaf_cane]] shows a correct answer.")
picture("leaf_cane", "A sugarcane leaf with red rot, from the photos kept aside for testing. The answer is right.", 11.5, tallest=17)
para("The scan knows cotton, sugarcane, tomato, potato, maize, apple and bell pepper, and it can refuse a photo. To show this, we sent in a cotton leaf after picking sugarcane.")
picture("leaf_refused", "The scan refuses a leaf that is not the picked crop.", 12)
para("The scan also makes mistakes, and we have included one here on purpose. This leaf has bacterial blight. Our model saw that it was sick but called it leaf reddening.")
picture("leaf_cotton", "A wrong name for a sick cotton leaf: the true condition was bacterial blight. This is why the page speaks of the closest match and sends the farmer to an officer.", 11.5, tallest=17)
H2("Schemes and news")
para("This page has two parts. The first is our list of nine schemes, each with what it gives, who can get it, what to do, and links to apply and to the source. The second is farm news from Mahasamvad, the state government's own news site. We use Gemini to sort and shorten each press release, and we always link the original. News can be filtered by topic and district.")
picture("news_top", "Schemes and news on a laptop.", 13.5, tallest=17)
H2("Ask: the voice and text helper")
para("We put the helper behind a yellow button on every page. The farmer taps it, speaks or types, and hears or reads a short answer. If a farm is saved in My farm, the helper knows its crop, acres and sowing date. In our first version of the helper it was not clear which language an answer would come back in, so we added three buttons inside the window that set the language of both the question and the answer.")
row_of(["phone_ask_start", "phone_ask_en", "phone_ask_mr"], "The helper on a phone: the first screen in Marathi, an answer in English and an answer in Marathi, for the example farm.", 5.1)
para("The helper looks things up in our records before it answers, and we do not let it invent a dose, price or date. We explain how we check this in Chapter 5.")
H2("Three languages, phones and weak connections")
para("Every page works in English, Hindi and Marathi. The site can be installed like an app, and crop lists that were opened before can be seen again without a connection, which we added because the network in a field can be weak. [[phone_home_mr]] shows the site in Marathi, [[phone_road_mr]] the new parts of My farm, and [[phone_district_hi]] shows pages in Hindi and Marathi.")
row_of(["phone_home_mr", "phone_farm_mr", "phone_money_mr"], "The site in Marathi on a phone: home, this week's work, and harvest and income.", 5.1)
row_of(["phone_road_mr", "phone_risk_mr", "phone_report_mr"], "My farm in Marathi on a phone: the water still needed and the weeks, bad seasons, and the report.", 5.1)
row_of(["phone_district_hi", "phone_ask_hi", "phone_news_mr"], "The crop list for Nagpur and a question on the loan waiver in Hindi, and the schemes page in Marathi.", 5.1)
H2("Data and limits")
para("We treat this page as part of the product and not as fine print. On it we say what to keep in mind, how we work out each figure, how well the estimates did in our tests, how many crops each district has, and where the data came from.")
picture("data_page", "The top of the Data and limits page.", 13.5, tallest=14.5)

# ---------- 5 methods ----------
H1("Methodology")
H2("Cleaning the harvest records")
para("Before using the harvest records we cleaned them in four steps:")
bullets(
    f"We keep records of at least {clean['min_area_ha']} hectares. This leaves {n(clean['rows'])} yearly records, one for each district, crop and season.",
    f"**We leave out impossibly high values.** {clean['outliers']} records are more than four times the usual state yield, so we exclude them from the averages.",
    "**We keep very low values.** Our first rule removed them too. Then we saw that they cluster in drought years, above all 2015-16, so they are crop failures and not mistakes. Removing them had made our averages too hopeful.",
    f"**We mark repeated values.** In {n(clean['copied'])} records the yield is the same as the year before to the kilogram. These look carried forward and not measured, so we do not test against them. Where one figure fills most of the recent record, we show it as a rough guide without a range. This affects {len(standing)} of {len(frecs)} field-crop entries, nearly all in summer.",
)
H2("Estimating the yield")
para(f"For the {len(field_crops)} field crops, our estimate is the plain average of the district's harvests from {years[0]} to {years[1]}:")
formula("usual yield = sum of the yearly yields ÷ number of years")
para("We show a crop only if it has at least three harvests in those seven years and one since 2022-23. We also tried a median, the last harvest, a mix with the state average, and machine learning, and we compare them in Chapter 7.")
para("We get the range from the same test. For each crop and season we look at how far real harvests strayed from this kind of average, and take the span that held the middle 80%. If a crop has fewer than 60 tested cases, we use the figure for all crops in that season.")
para(f"For the {len(hort)} horticulture crops ({names_of([x['id'] for x in hort])}) we found no recent district yield. We show the five-year Maharashtra average, say that it is one, and give no district range.")
H2("Ranking the crops")
para("We give each crop a score out of 100, made of four parts.")
table(["Part", "Weight", "What it measures"], [
    ("Established locally", "40%", "Share of the season's crop area in the district, on a scale where 20% or more scores full marks"),
    ("Yield", "25%", "District yield against the Maharashtra average. 60% of it or less scores zero, 140% or more scores full marks"),
    ("Steadiness", "20%", "Share of the last ten recorded years with at least 75% of the usual yield"),
    ("Water fit", "15%", "Whether the share of the crop that farmers irrigate suits the water the farmer has"),
], [3.6, 1.8, 10.8], "The four parts of our score.")
picture("score_parts", "How the scores for Latur in rabi add up, for a farmer with some irrigation. The number after each part is the most it can give. Gram yields less than the state average but is grown almost everywhere in the district.", 14.5)
para("A soil pH outside the FAO limits halves the score. Where a crop has no district yield or no measured harvests, the missing parts score a neutral half. We call a score of 70 or more a strong match, and 50 or more a good match. **We chose these weights by judgement**, and in Chapter 7 we show how much the list depends on them.")
H2("Working out a farm's harvest")
para("We compare each harvest the farmer enters with the district's harvest in the same year, so that a drought year does not count against the farm. Where that year has no district figure yet, we use the average. We then move the estimate part of the way towards the farm's own level:")
formula("weight = n × 0.35² ÷ (n × 0.35² + 0.25²), where n is the number of harvests")
para("This gives 66% with one harvest, 80% with two and 85% with three. One season can be luck, so we never move all the way. We count a total failure as a quarter of the district figure. If an entry is more than four times the district yield, we leave it out and ask the farmer to check it. [[farm_steps]] shows this for an example farm.")
fs = made["farm_steps"]


def per(kg):
    return f"{kg / 247.105:.1f}"


picture("farm_steps", f"The estimate for gram in Latur in quintals per acre, as an example farmer adds harvests of 5.2, 4.6 and 4.4. Dots are the estimate and bars the range. The first harvest is high against a poor district year, so it lifts the estimate from {per(fs[1][1])} to {per(fs[2][1])}. Later ones pull it back a little and narrow the range.", 14.5)
para("We make the range wider than the district's, because one farm varies more than a whole district. We assumed that farms differ from their district by about 35%, and that one farm's luck moves its harvest by about 25% from year to year. **These two values are our judgement, not a measurement.**")
H2("Income")
para("We calculate income as the harvest times the price, minus the costs the farmer enters. The price is the Minimum Support Price for the current season, or the Fair and Remunerative Price for sugarcane, unless the farmer types their own. Here we had to be careful with units. Official yields are in lint for cotton and milled rice for rice, but farmers sell seed cotton and paddy. So we count three times the lint and one and a half times the milled rice.")
H2("Fertiliser")
para("We do the calculation in four steps. The example is five acres of gram in Latur, with the soil values we used in Chapter 4.")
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
para("We count dates from the sowing date, using the timings published by ICAR. If a step is tied to a growth stage, such as flowering, we show it without a date. In This week, a step stays on the list for two days after its date. The roadmap keeps it longer, as we explain below. If the sowing date is outside the advised window, we say so on the page. [[sowing]] shows the advised windows.")
picture("sowing", "Advised sowing windows used by the site, from the ICAR advisories for Maharashtra. Crops without a water source have one window for all farms.", 14.5)
H2("Weather and soil moisture")
para("We take soil moisture from ERA5-Land, a weather model for squares about 10 km wide, for the top 7 cm and for 7 to 28 cm. We hide it if the newest value is more than 14 days old or if we have fewer than 8 past years to compare with. The model does not know about the farmer's own watering, and we say this on the page.")
para("We turn the forecast and the soil moisture into short messages with fixed rules, so the same weather always gives the same advice.")
table(["Message", "Rule"], [
    ("Heavy rain", "64.5 mm or more in one day, the India Meteorological Department's limit for heavy rain"),
    ("Rain is close: hold fertiliser and spray", "5 mm or more on one of the next three days"),
    ("Dry week", "Less than 5 mm in seven days"),
    ("Heat, cold", "40 °C or more, 10 °C or less"),
    ("Fine to spray", "Less than 1 mm that day, less than 5 mm the next day, and wind under 15 km an hour"),
    ("Soil drier than usual", "At least 8 of the last 10 years were wetter on the same date"),
    ("Soil wetter than usual", "At most 2 of the last 10 years were wetter on the same date"),
], [4.6, 11.6], "Our weather rules. They are fixed and the same for everyone.")
H2("Counting the water in the soil")
para("The water part of the season roadmap follows FAO paper 56. Each day, the crop takes water from the root zone:")
formula("water used by the crop = Kc × reference evaporation (ET0)")
para("ET0 comes from Open-Meteo for the farm's area. Kc depends on the crop and its stage. We take both from the FAO tables and stretch the stages to the season length that is usual here. Then we keep an account, like a bank book, of how much is missing:")
formula("missing today = missing yesterday + water used − rain − watering")
para("It cannot fall below zero, because extra water drains away, and it cannot grow larger than what the root zone holds. When more than an easily used share is missing, the crop begins to suffer, and before that point we plan a watering. [[water_balance]] shows one real season worked out in this way.")
picture("water_balance", "The daily water count for soybean sown near Latur on 20 June 2023, on medium soil. Rain and evaporation are the real ones. The three waterings are where our method would have placed them.", 14)
wp = lambda d: " / ".join(str(d[k]) for k in ("light", "medium", "heavy"))
table(["What we need", "Value used", "Source"], [
    ("Water the soil holds, for each metre of depth", " / ".join(f"{1000 * ROAD['soils'][k]:.0f}" for k in ("light", "medium", "heavy")) + " mm in light / medium / heavy soil", "FAO paper 56, table 19"),
    ("Root depth", "From 0.3 m at sowing to the crop's full depth at full growth", "FAO paper 56, table 22"),
    ("Depth of one watering", f"Shallow roots {wp(ROAD['depths']['shallow'])} mm, medium {wp(ROAD['depths']['medium'])} mm, deep {wp(ROAD['depths']['deep'])} mm", "FAO, Irrigation scheduling, chapter 3"),
    ("Share of the water that reaches the roots", "Flood or furrow 60%, sprinkler 75%, drip 90%", "FAO, Irrigation scheduling, Annex I"),
    ("Litres", "1 mm on one acre is 4,047 litres", "Units"),
], [4.8, 6.8, 4.6], "Values behind the water count.")
para("Since we know the weather only until next week, we handle time in three parts:")
bullets(
    "**Days that are over** use the weather that came.",
    "**The next seven days** use the forecast.",
    "**The weeks after that** are played through with the weather of each of the last ten years. We show the dates of the middle year, and the amounts of a wet and a dry year beside it. We need at least eight complete years.",
)
para("Some crops need a rule of their own. For gram and wheat in the rabi season, ICAR names the stages at which to water, so we follow these and use the count only for the amount. Rice stands in water, so we do not count single waterings for it. For ragi, gram, tur, urad and niger we borrow the stages of a similar crop, such as beans for tur. On land that has only rain, we give no waterings and show the weeks in which past years usually ran short.")
para("**We have not checked this count in a real field.** It starts with a full soil at sowing, and it does not subtract rain that runs off the surface. After a heavy storm the soil can be drier than we think, so we ask the farmer to dig and look before watering.")
H2("Changing the plan with the farmer's answers")
para("We wanted each answer to have a clear effect, so we wrote one rule for each.")
table(["Answer", "What changes"], [
    ("Watered, and when", "The account starts again from that day. A full watering fills the root zone, a light one counts as half of a usual watering"),
    ("Not watered this week", "We no longer assume that water was given on time"),
    ("Rain measured at the farm", "Replaces the rain of the weather service for those seven days"),
    ("Plants look wilted", "If the count also says that water is missing, we advise to water today. If it says that the soil is wet, we point to drainage, roots or disease"),
    ("Yellow or patchy plants", "Things to check by hand, and the satellite's weak patches if the field is marked"),
    ("Insects or spots", "Few: look again in three days. Many: the leaf scan and the KVK. We never name a pesticide"),
    ("Flowering has begun, or not yet", "The stage of full growth moves, and with it the waterings and jobs that depend on it. The harvest day stays"),
    ("A job ticked or missed", "A missed job is shown as late for 7 to 14 days, depending on the job, and then as too late"),
], [5.0, 11.2], "What each answer of the farmer does to the plan.")
para("How long a late job stays useful is our own judgement, and the page says so. To show what an answer changed, we work out the plan with and without it.")
H2("Reading the land")
para("For the **past seasons** we use Sentinel-2 images in three windows: 25 September to 10 November for monsoon crops, 10 December to 10 February for winter crops, and 1 April to 20 May for summer crops. We read up to three clear images for each and take the middle NDVI of the field. From 0.4 we call it green, under 0.3 bare, and between them a little green.")
para("The **slope** comes from the Copernicus height map. Its squares are 30 metres wide, so we lay a flat plane through an area of at least 150 metres and read its tilt. We name a direction only from 2%, because our check showed that on flatter land the height maps disagree (Chapter 7). For **water nearby** we use the European map of surface water for 2021 within 3 km. For **rain** we use daily records of the last ten monsoons. A dry spell is 14 days or more in which no day had 2.5 mm, the limit that the India Meteorological Department uses for a rainy day.")
H2("Two crops on one field")
para("For **mixed rows** we count each crop by its share of the rows. With four rows of soybean and two of tur, soybean counts as two thirds of the field. When the second crop goes between full rows of cotton, cotton counts fully and the other by its row spacing. A ratio advised for the farmer's own area comes before one for the whole state. Appendix VI lists the pairs.")
para("For **separate parts** we compare five splits, from all of one crop to all of the other:")
formula("money left = share A × (sales A − cost A) + share B × (sales B − cost B)")
para("For bad years we repeat this with the district's harvests of both crops in each of the last ten years on record, at today's price, and take the average of the three worst years **of that split**. This matters, because two crops do not always fail together. The slider starts at the split that does best in those years. We need at least eight years that both crops have on record.")
H2("Costs, target and machines")
para("The cost survey gives rupees per hectare for each item and crop, averaged over the farms that were visited. We use it only where at least 20 farms were visited, and turn it into rupees per acre. For the **target** we turn the income formula around, one part at a time, and count in how many of the last ten recorded years the district's harvest was high enough.")
para("For an **own machine** we use the usual rules of thumb from teaching notes for farm engineers:")
formula("yearly cost = price × (0.90 ÷ life + 0.55 × interest + 0.07) + running cost")
para("The life is 15 years for a tractor and 10 for other machines. The 0.90 is there because a tenth of the price is left at the end, the 0.55 is the average value over the years, and the 0.07 is insurance, tax and shed (2%) and repairs (5%). Interest is 10% unless the farmer types another rate.")
H2("Bad seasons")
para("For each district we have the monthly rain and temperature since 1997. From the seasons on record we pick the five with the least monsoon rain, the five with the most, for monsoon crops the five with the least rain in June, and the five that were hottest while the crop stood. We compare each harvest with the harvests up to three years before and after it, because yields have risen over time, and average the five. We need at least 20 seasons.")
para("If such seasons did no worse than usual on average, we show the usual harvest and say so. A **bad harvest, whatever the cause,** is the average of the three worst of the last ten years. We added it because the rain of a whole season can hide a dry month. The price fall of 20% is only an example. We leave it out for sugarcane, where mills must pay at least the fixed price.")
H2("Making the farm report")
para("The report calls the same functions as the pages, so it cannot show other numbers. We wrote the layout ourselves with PyMuPDF. A test reads the PDFs of both languages and compares their money and water amounts. If an outside service does not answer, the report is still made, and the missing part carries a note.")
H2("Field view")
para("As described in Chapter 2, healthy leaves absorb red light and reflect near-infrared light. We use the usual measure of greenness, NDVI, which compares the two:")
formula("NDVI = (near infrared − red) ÷ (near infrared + red)")
bullets(
    "We use images of the last 75 days, at most eight, and drop pixels marked as cloud, shadow, haze or water.",
    "Since 25 January 2022 the images carry an offset of 1,000 that must be taken off first. We had missed this in our first version.",
    "We call the field weaker if it is less green than three quarters of the farmland within a kilometre, and greener if it is greener than three quarters.",
    "Inside the field, we colour a square orange when its NDVI is more than 0.1 below the middle value of the field.",
    "We show a warning if at least 30% of the marked area is built-up, 30% is water or 60% is trees on the WorldCover map.",
)
H2("Weak every year and pale leaves")
para("For **weak every year** we read up to three images for each green season since 2018: from 25 September to 10 November for monsoon crops, and from 10 December to 10 February for winter crops. We count a season if the field's middle NDVI is at least 0.35. A 20-metre square is weak in a season if it is at least 0.05 below the middle of the field. We mark it if that happened in at least 70% of the seasons, and we need at least six seasons to say anything. [[satellite_seasons]] shows the land around one example over the years, and [[satellite_field]] the field itself.")
row_of(["satellite_seasons"], "Farmland around the Jalna example in October and November of eight years, 2.2 km wide. White is cloud, shadow or haze. The small square is the marked field.", 14.5)
row_of(["satellite_field"], "The same field close up in each season with clear images. The lower left corner is paler than the rest in most of them, and this is the patch the site marks. \"Winter 2018\" means December 2018 to February 2019.", 14.5)
para("For **pale leaves** we use the red edge, the narrow band between red and near-infrared, which reacts to the green pigment in leaves. We mark a square when its red-edge reading is in the lowest tenth of farmland nearby that is equally green. It must be marked in two clear images, because haze in one image can look the same.")
H2("Leaf scan")
para("Two models stand behind the leaf scan. The crop that the farmer picks decides which of them reads the photo.")
picture("leaf_flow", "Which model reads a photo, and what the farmer sees.", 14.5)
para("For **cotton and sugarcane** we trained our own model. We started from EfficientNet-B0, a network that had already learned from everyday photos, and trained it further on leaf photos. It has 13 classes: five for sugarcane, seven for cotton and one for other plants.")
table(["Part", "Photos", "Used for"], [
    ("Training", "2,724", "Learning. Rotated, cropped, blurred and recoloured at random, to be like photos from many phones"),
    ("Tuning", "648", "Choosing the best round and the level at which an answer counts as sure"),
    ("Test", "946", "Measured only with the finished model. The results in Chapter 7 are from these"),
    ("Other plants", "960", "Teaching and testing the model to refuse leaves it does not know"),
], [3.0, 2.2, 11.0], "Photos we used for the cotton and sugarcane model.")
bullets(
    "**No near-copies across parts.** Many photos show the same leaf seconds apart. If one is used for training and its twin for testing, the score is too good. We kept cotton photos together when they were taken less than 10 seconds apart, and sugarcane photos when they looked almost the same to another network.",
    "**Training.** We trained for 10 rounds and then 4 more on a laptop graphics card. The laptop heated up a lot, so we added pauses to let it cool. This is also why we stopped at two crops and left soybean for later.",
    "**Being sure.** We give a clear answer only if its chance is at least 80%. We refuse the photo if the chance that it shows the picked crop is below 50%.",
    "**Same preparation.** We prepare photos in the same way in testing and on the site: the middle square, 256 pixels wide.",
)
para("For **the five older crops** we still use the MobileNetV2 model of our first version, but we changed its answers. It now says healthy, sick or not sure, lists possible causes, and looks only at the crop the farmer picked.")
H2("News")
para("Our server asks Mahasamvad for new press releases about every three hours. Gemini marks which ones matter to farmers, gives each a topic and a district, and writes a title and a short summary in three languages. We drop a summary if it contains an amount that is not in the release. We made this check understand units in all three languages, because 1.44 lakh and 1.44 crore share their digits but are not the same amount. We also drop text with letters of the wrong script or broken vowel signs.")
H2("The helper and the checks on AI text")
para("Every question goes through the same steps before the farmer sees an answer, and we set rules for what the helper may say.")
picture("helper_flow", "How a question is answered.", 14.5)
table(["Rule", "How it is kept"], [
    ("Figures come from the records", "The helper can look up crops in a district, one crop's record, fertiliser and steps, support prices, weather and news. The schemes are always in front of it"),
    ("No made-up amounts", "An answer with an amount that is not in the records, the farm details or the question is thrown away"),
    ("No pesticide names or doses", "It is told never to give one, and to send the farmer to a KVK"),
    ("No false urgency", "If the sowing date is unknown, it is told not to say that a step is due"),
    ("Readable script", "Text with letters of another script or broken vowel signs is rejected"),
    ("No endless waiting", "An answer may take at most 45 seconds over all models, then a clear message appears"),
    ("Fair use", "One visitor can ask 30 questions in 10 minutes, so one person cannot use up the free daily limit"),
], [4.6, 11.6], "Rules we set for the helper.")
para("For speech we use the browser's own recogniser where there is one, and otherwise send the recording through our server to Gemini. We read answers aloud in the same way. The plan in My farm follows a similar number check. These checks catch wrong numbers and broken text, but they cannot catch a wrong sentence with correct numbers.")
H2("Assumptions")
para("Our methods rest on these assumptions:")
bullets(
    "The next few years will look broadly like the last seven.",
    "A crop that many farmers in a district grow, year after year, suits that district.",
    "A crop's irrigated share shows how much it needs irrigation. We count 60% or more as high need, and all summer crops too.",
    "The yearly area of onion, tomato and potato is split evenly over their seasons.",
    "The seasons we gave the horticulture crops are right. The state table has none.",
    "The farmer remembers past harvests and acres correctly, and enters bad years too.",
    "Seed cotton weighs 3 times its lint, and paddy 1.5 times its milled rice.",
    "A dose, date or contingency plan published for an area suits the region around it.",
    "The soil is full of water on the day of sowing, and all the rain that falls goes into it.",
    "Until the farmer tells us about a watering, the crop was watered on time.",
    "Two crops in rows give their share of the rows, and no more.",
)


# ---------- 7 testing, safety, limits ----------
H1("Testing and Safety")
H2("Automated tests")
para(f"We wrote {TESTS} automated tests for the project, and all of them pass. We repeat them after every change.")
table(["Group", "Examples of what is checked"], [
    ("Data and district pages", "Every stored file matches its checksum. No Kaggle or generated data is in the product. Each estimate equals the average of the official figures. Every district, season and water choice gives a valid answer. Well-known cropping patterns appear"),
    ("My farm", "Harvests move the estimate part of the way. A failed harvest counts and a typing slip does not. The bags contain the nutrients of the dose. A dose from another region is marked. Comparing crops gives the same figures as one plan. Every crop in every district gives a plan"),
    ("Season roadmap and weekly answers", "The water account matches one worked out by hand. More rain means less water to give. Litres follow the acres and the way of watering. Gram and wheat are watered at the published stages. A ripening crop is not told to water. The same field with other answers gets other advice"),
    ("Land, two crops, money", "The slope and direction of a tilted plane are found. Too few seasons give no answer. Two crops share out the land, money and water without a rest. The target leads back to the same money. The machine costs match the worked example in the teaching notes. A bad season never shows more than the usual one"),
    ("Farm report", "English and Marathi show the same money and water. The figures are those of the page. Every text is filled in. No crop breaks the report. Without an answer from outside services, it still comes, with a note"),
    ("Field, soil, news and helper", "A patch weak in most seasons is found, and cloudy seasons give no answer. Amounts are read with their units in three languages. Invented figures and garbled words are caught. Every scheme is complete in three languages with a source. A slow service ends in a clear message. The site has the same texts in all three languages"),
    ("Leaf scan", "Every condition has advice in three languages. A blank picture and another plant are refused. The scores shown on the site match the test file"),
], [4.0, 12.2], "What our automated tests cover.")
H2("Tests in the browser")
para("We also tried the site ourselves:")
bullets(
    "We opened the pages at phone and laptop width and in all three languages. In the last round we went through 50 combinations of page, width and language, with five different farms: a crop not sown yet, one already growing, sugarcane, mango and a summer crop. We looked for missing texts, sideways scrolling, refused requests and errors, and found none.",
    "We tested location inside and outside the covered area, and the satellite check on farmland, a city, a village and a cloudy area.",
    "We ran the weather, news, AI plan and helper against the live services.",
    "A Marathi question in a computer voice was recognised word for word.",
)
para("**What we have not tested:** real farmers' voices, a noisy field and local dialects. A phone's microphone also needs an HTTPS address, which we do not have yet.")
H2("Problems found and fixed")
para("Testing also showed us mistakes of our own, which we fixed.")
table(["Problem", "Fix"], [
    ("We had removed low harvests in drought years as mistakes, so our averages were too hopeful", "We now remove only impossibly high values"),
    ("The farm range was too narrow before any harvest was entered", "The range now includes how much farms differ"),
    ("The helper gave fertiliser advice for \"this week\" without knowing the sowing date", "We added a rule and a test: no step is called due without a date"),
    ("One news summary had a broken Marathi word", "We added a check for loose vowel signs, which also guards the helper"),
    ("The helper could take more than 25 seconds when the main models had used their free limit", "We added lighter models as a backup and a limit on waiting"),
    ("The closer look was offered for villages and lakes", "We hide it when the land is not farmland"),
    ("A crash when moving between pages, and a map that covered the menu", "We fixed both in the page code"),
    ("The same usual year was ₹37,700 in one part of My farm and ₹37,400 in another, because one used a rounded harvest", "All parts now use the harvest before rounding"),
    ("The report said 43 kg of urea in one place and 44 kg in another", "The rounds of fertiliser are now split before rounding, so they add up"),
    ("This week said \"Mark your field below\" after the map had moved above it", "We corrected the text in all three languages"),
    ("Leaf photos stayed on the server after being removed", "Deleting a scan now deletes its photo"),
], [9.0, 7.2], "Some of the problems we found while testing.")
H2("What happens to a farmer's information")
para("We tried to keep as little as possible about the farmer on our server.")
table(["Information", "Where it goes", "Is it kept?"], [
    ("Answers in My farm", "Saved in the farmer's browser. Sent to our server to work out the plan", "Not on the server"),
    ("Phone location", "Used in the browser to find the district. A point marked on the field map follows the next row", "Not on the server"),
    ("Field corners", "Saved in the browser. Sent to our server to read the satellite image", "Not on the server"),
    ("Ticks, waterings and weekly answers", "Saved in the farmer's browser. Sent to our server to work out the plan", "Not on the server"),
    ("Name, village and taluka for the report", "Typed only if wanted. Printed on the PDF", "Not on the server"),
    ("Place of the farm, rounded to about 10 km", "Sent to Open-Meteo for the weather. The weather of finished years is kept on our server by place, without the farm", "Only the weather"),
    ("Map area", "Esri can see which area of the map is opened", "By Esri's rules"),
    ("Farm figures for the AI plan", "Sent to Google Gemini without name or field position", "Not on our server"),
    ("Questions to the helper", "Sent to Google Gemini with the saved farm figures", "Not on our server"),
    ("Voice", "Handled by the browser's maker, or by Gemini through our server", "Not on our server"),
    ("Leaf photos", "Stored on our server so that the farmer can see earlier scans", "Until the farmer removes them"),
], [4.2, 8.0, 4.0], "Information and where it goes.")
para("**Leaf photos need more work.** They need a login before any public use.")
H2("Safety of the advice")
para("A farmer may act on what the site says, so we set limits:")
bullets(
    "The leaf scan never names a pesticide, and the helper is told not to.",
    "Fertiliser amounts come only from published doses. AI text is marked and its numbers are checked.",
    "If someone sounds desperate, the helper is told to give the Tele-MANAS helpline, 14416.",
    "The season plan gives no promise of harvest or income. If costs are higher than sales in a bad season, or a target is out of reach, we say so and warn against a loan that depends on it.",
    "Before watering, we ask the farmer to look at the soil. We call the water figures an estimate.",
    "The Kisan Call Centre (1800-180-1551) and crop insurance (14447) numbers are on the site.",
)
H2("Licences")
para("The photo collections ask for credit, which we give on the site. Open-Meteo (CC BY 4.0) is free for non-commercial use. District boundaries are under the Open Database License, and Sentinel-2 asks for the note \"Contains modified Copernicus Sentinel data\". The height map and the water map of Copernicus and the European Commission are free to use with credit. The report uses PyMuPDF, which is under the AGPL licence, so a public site has to publish its code or buy a licence. The Mukta font is under the SIL Open Font License. We must check the Esri map terms before a public launch.")


# ---------- 6 results ----------
H1("Results and Discussions")
H2("How accurate are the yield estimates?")
para(f"We tested our method as if we had been using it in the past. For each year from {EV['years'][0]} to {EV['years'][1]} we used only harvests from at least {EV['lag_years']} years earlier, because official figures arrive late, and then compared the estimate with the real harvest. This gave us {n(EV['cases'])} cases.")
picture("methods", "Typical error of each method on harvests it had not seen. For each crop we take the middle error, then average over the crops. Shorter is better.",
        alt="Bar chart of typical error by method. The seven-year average is lowest.")
para(f"The seven-year average had the lowest error, and about half of its estimates ({p0(met['mean']['within_25pct'])}) were within 25% of the real harvest. We gave the machine-learning model the same past yields plus area and normal rainfall, and it still did not beat the average. With one harvest a year for each district and crop, we think there is little more to learn from these tables. We also prefer the average because anyone can check it with a pencil.")
H2("Does the range hold?")
para(f"We rebuilt the range for each year from earlier years only, and counted how many harvests fell inside. The result was {p1(rng['measured_pct'])} of {n(rng['cases'])} cases, against a target of {rng['target_pct']}%.")
picture("range", "Share of harvests that fell inside the range, by harvest year (15-16 is 2015-16).", alt="Column chart by year with a line at the 80% target. 2015-16 is far below it.")
para(f"In the {bad_year} drought only {p0(rng['by_year'][bad_year])} of harvests fell inside. So our range describes ordinary variation and not a disaster year, and we say this on the site.")
H2("Which crops are most predictable?")
good = sorted([e for e in EV["per_crop"] if e["cases"] >= 100], key=lambda e: e["median_ape"])


def fmt(e):
    return f"{short(e['crop']).lower()} ({e['season'].lower() if e['season'] != 'Annual' else 'year-round'}, {p0(e['median_ape'])})"


para(f"Among crops with at least 100 cases, we found the most predictable to be {fmt(good[0])}, {fmt(good[1])} and {fmt(good[2])}. The least predictable are {fmt(good[-1])}, {fmt(good[-2])} and {fmt(good[-3])}.")
picture("crop_error", "Typical error for each crop and season with at least 60 tested harvests.", 13, tallest=16.5)
H2("Is the ranking stable and sensible?")
para("We checked the ranking in two ways:")
bullets(
    f"**Changing the weights.** We changed each weight at random by up to half, {RK['weight_trials']} times, for {RK['season_lists']} kharif and rabi lists. The top crop stayed the same {p0(RK['top1_unchanged_pct'])} of the time, and the top three overlapped by {p0(RK['top3_overlap_pct'])}.",
    f"**Looking back.** We ranked crops using only harvests up to 2017-18 and checked what happened next. Of the top five crops in each list, {p0(top5['still_grown_pct'])} were still being grown in 2022-23 to 2024-25, against {p0(rest['still_grown_pct'])} of the others. {p0(top5['yield_at_or_above_state_pct'])} yielded at least the state average, against {p0(rest['yield_at_or_above_state_pct'])} of the others.",
)
para("We know that the second check is partly circular, because our score rewards crops that are already widely grown. It shows that our list agrees with what farmers do. It does not show that following the list raises income.")
H2("Can satellite images improve the yield estimate?")
para("This was a question we wanted to settle properly, since our first version had relied on it. We measured the greenness of farmland in every district from NASA's MODIS images for 2000 to 2026. We then adjusted each estimate by how green the season was, and learned the adjustment only from earlier years.")
table(["Season", "Cases", "No adjustment", "With rainfall", "With satellite", "With both"],
      [(s, n(sat[s]["cases"]), *[p1(sat[s][k]["median_ape"]) for k in ("mean", "rain", "ndvi", "both")]) for s in ("Kharif", "Rabi")],
      [2.7, 2.3, 2.9, 2.8, 2.8, 2.7], "Typical error with and without season readings, 2012-13 to 2024-25.")
g = {s: sat[s]["ndvi_gain_log_err"] for s in ("Kharif", "Rabi")}
para(f"The gain from satellite data was small. On the log scale it was {g['Kharif'][0]:.3f} in kharif (95% interval {g['Kharif'][1]:.3f} to {g['Kharif'][2]:.3f}) and {g['Rabi'][0]:.3f} in rabi ({g['Rabi'][1]:.3f} to {g['Rabi'][2]:.3f}). Both intervals include zero, so we cannot say that it helps. A reading taken during the season also comes too late to help a farmer choose what to sow.")
para(f"So we kept satellite data out of the yield estimates. On the district pages we use it only to show how the last monsoon looked. In 2026, {sat_cls['above']} districts were greener than usual, {sat_cls['normal']} were about normal and {sat_cls['below'] or 'none'} were below normal.")
picture("season_signal", "Greenness of farmland from late July to October. Left: 2026 against the usual for each district. Right: three districts over the years. Monsoon 2025 is missing from the archive. Ratnagiri and Sindhudurg have too little mapped farmland for a fair reading.")
H2("Do the closer field checks mean anything?")
para(f"A pattern in a satellite image can be chance. We tested both checks at {weak['places']} places: Latur, Akola, Baramati, Kolhapur, Jalna, Nashik, Solapur, Nandurbar, Wardha, Parbhani and Bhandara. Farmland there was cut into squares the size of a field. [[field_check]] compares the marked patches with any patch.")
bullets(
    f"**Weak every year.** We marked patches using some seasons and looked at them in later seasons. Of {n(weak['fields'])} field squares, {weak['with_patch_pct']}% had a marked patch, {n(weak['patches'])} patches in all. {weak['weak_again_pct']}% were weak again, against {weak['any_patch_pct']}% of all patches.",
    f"**Pale leaves.** We marked patches in two images and looked at a third. {pale['pale_again_pct']}% were pale again, against {pale['any_patch_pct']}% of all patches, over {pale['triples']} sets of images and {n(pale['patches'])} marked patches.",
)
picture("field_check", "How often a marked patch was found again, against any patch.", 14)
para("From this we conclude that the marks show something real about the field, since they do far better than chance. They do not say what the cause is, and we had no soil samples or leaf tests to compare with.")
H2("Can we trust what we say about the land?")
w, sl, wa, ra, so = (LAND[k] for k in ("winters", "slope", "water", "rain", "soil"))
para("It is easy to show a figure from a world map for any point. Before we used a source in About this land, we compared it with something else at real places in Maharashtra.")
table(["What we checked", "How", "Result", "Decision"], [
    ("Green winters from space", f"{w['places']} places, {w['years']} winters, against the winter crop area in the official record", f"Agreement (correlation) of {w['match']}. The drought winter of 2018 was the least green at {w['drought_2018_lowest']} of {w['places']} places", "Shown as green or bare, without naming a crop"),
    ("Slope", f"{sl['places']} places, {n(sl['squares'])} squares, against two other height maps", f"Typical difference of {sl['error_pct_points']} percentage points", "Shown"),
    ("Direction of the slope", "The same squares", f"From 2% slope, the direction agreed in {sl['direction_agrees_pct'][0]}% and {sl['direction_agrees_pct'][1]}% of squares. On flatter land only in {sl['direction_agrees_flat_pct'][0]}% and {sl['direction_agrees_flat_pct'][1]}%", "Shown only from 2%"),
    ("Low spots inside a field", "The same squares", f"The height maps agreed only weakly ({sl['low_spots_match']})", "Left out"),
    ("Rivers and lakes", f"{wa['places']} places, against the land cover map", f"{wa['also_on_land_cover_pct']}% of the water was also on the other map", "Shown"),
    ("Monsoon rain", f"{ra['places']} places, against NASA's record", f"Correlation of {ra['match']}, lowest {ra['lowest_match']}. Typical difference {ra['typical_difference_pct']}%", "Shown, with a note that a gauge can differ by a fifth or more"),
    ("Soil type from a world map", f"{so['spots']} soil pits with a published analysis", f"The map's error was {so['map_error']}, and one guess for all places had {so['one_guess_error']}", "Left out. A test by hand instead"),
], [3.0, 4.4, 5.2, 3.6], "Checks of the sources behind About this land.")
para("The soil result disappointed us most, because a soil type would have saved the farmer a question. But a map that is worse than a guess would make the water advice worse too. The agreement for winters is only moderate. One reason may be that we compared small places with the figure of a whole district.")
H2("How good is the leaf scan on cotton and sugarcane?")
para("We tested our model on 946 photos that we had kept aside from the start.")
picture("leaf_results", "Test photos for which the model's first choice was the right condition. These photos were never used for training or tuning.")
table(["", "Sugarcane", "Cotton"], [
    ("Test photos", n(cane["photos"]), n(cotton["photos"])),
    ("Right condition, first choice", f"{cane['right_condition']} ({pct(cane['right_condition'], cane['photos'])})", f"{cotton['right_condition']} ({pct(cotton['right_condition'], cotton['photos'])})"),
    ("Sick leaves called sick", f"{cane['sick_right']} of {cane['sick']}", f"{cotton['sick_right']} of {cotton['sick']}"),
    ("Healthy leaves called healthy", f"{cane['healthy_right']} of {cane['healthy']}", f"{cotton['healthy_right']} of {cotton['healthy']}"),
    ("Healthy leaves answered \"not sure\"", str(cane["healthy_unsure"]), str(cotton["healthy_unsure"])),
    ("Right disease among the causes shown", f"{cane['named_listed']} of {cane['said_sick']}", f"{cotton['named_listed']} of {cotton['said_sick']}"),
], [7.0, 4.8, 4.4], "Test results of the cotton and sugarcane model. From the third row on, they are as the farmer would see them, with the \"not sure\" answer in use.")
jas = cotton["by_condition"]["Jassid damage"]
mos = cane["by_condition"]["Mosaic"]
para(f"Our model also refused {REFUSED} of {OTHERS} photos of other plants.")
para(f"We found two clear weak points. Jassid damage in cotton was named in only {jas['right']} of {jas['photos']} photos. It was most often taken for leaf reddening, which can look similar, because jassids also turn leaves red. Sugarcane mosaic was named in {mos['right']} of {mos['photos']}, and {mos['mistaken_for']['Healthy']} were taken for healthy leaves.")
para("**These scores are from photos of the same collections that our model learned from.** The cotton photos were taken in Bangladesh. A new field, phone or variety can give worse results, so we call the scan a trial on the site.")
H2("How good is the leaf scan on the older five crops?")
para("We ran the older model on the 55 field photos in its stored test set, 46 of sick leaves and 9 of healthy ones.")
table(["", "All photos", "Clear answer given"], [
    ("Photos", "55", "27"),
    ("Sick leaves called sick", "43 of 46", "24 of 25"),
    ("Healthy leaves called healthy", "7 of 9", "2 of 2"),
    ("Right disease, first choice", "21 of 46", "12 of 25"),
    ("Right disease among the first three", "36 of 46", "19 of 25"),
], [7.4, 3.2, 4.2], "The older model on field photos, without naming the crop. An answer is clear when the model's confidence is 60% or more.")
para("When the farmer picks the crop, the model has fewer conditions to choose from. It then gave a clear answer for 44 of the 55 photos. 41 of these were right about sick or healthy, and the right disease was named for 22 of 37 sick leaves. So the older model tells sick from healthy well, but names the right disease only a little more than half the time. This is why we show possible causes and not a single verdict.")
H2("How much of My farm is covered?")
para(f"We looked for official prices, doses and dates for all {len(RECS)} combinations of district, crop and season. Where we found none, we say so on the page and point to the Soil Health Card or the KVK. [[Coverage of My farm for a farmer with some irrigation]] gives the shares.")
table(["My farm can show", "Share of combinations"], [
    ("Likely harvest", "100%"),
    ("A government price", has["price"]),
    ("A published fertiliser dose, from any region", has["dose"]),
    ("A dose for the farmer's own region or the whole state", has["own"]),
    ("At least one dated or staged step", has["dates"]),
    ("A week-by-week roadmap with water", share(lambda r: r["crop"] in ROAD["crops"])),
    ("Survey costs as a guide", share(lambda r: r["crop"] in COSTS)),
    ("Past bad seasons of the district", share(lambda r: bool(money.seasons(farm.advisor.crop_detail(r["district"], r["crop"], r["season"]))))),
], [10.0, 4.4], "Coverage of My farm for a farmer with some irrigation.")
H2("What we tried and left out")
para("Some of our ideas sounded good and then failed a test, or could not be done properly. We list them here because knowing what does not work is also a result.")
table(["Idea", "What we found", "Decision"], [
    ("Machine learning for yield", f"Typical error {p1(met['ml']['median_ape'])} against {p1(met['mean']['median_ape'])} for a plain average", "Not used"),
    ("Satellite greenness in the yield estimate", "The gain was small and may be chance", "Used only to describe a season"),
    ("Separate water and nitrogen maps of a field", "They ranked fields 94 to 96% the same as the plain greenness map, so they would have repeated it under a new name", "Dropped"),
    ("Leaf water from satellite", "It did not follow soil moisture well enough to say where to water", "Soil moisture from a weather model instead, for the area"),
    ("Soil wetness from radar", "It agreed with the weather model only moderately, with a correlation of about 0.4 to 0.6", "Dropped"),
    ("Nitrogen amount or soil type from satellite", "We have no measurements to check it against", "Replaced by a hint about pale leaves"),
    ("Live mandi prices on the site", "The state marketing board's terms do not allow republishing. The national service needs a registered key that makes its owner responsible for all use", "A link, and steps to enter the price"),
    ("Government cost data for profit", "It ends in 2021-22 and is too old to work out a profit", "Shown as a reminder beside the farmer's own costs"),
    ("Soil type and low spots from world maps", "They failed the checks above", "Dropped"),
    ("Machine prices", "We found no official list for Maharashtra", "The farmer types the price and rent"),
    ("The extra harvest of two crops in rows", "Trial farms report one, but no district record exists", "Trials are shown beside the plan, not counted"),
    ("Soybean in the leaf scan", "Photos are ready, but we stopped at two crops to limit the heat and time on a laptop", "We left it for later"),
], [4.4, 7.6, 4.2], "Ideas we tested or considered and did not use.")
H2("Limits of the figures")
para("The results above also show where our figures should be used with care:")
bullets(
    "**We tested the district figures, but not the farm figures.** Soil, seed, sowing date and care can put one field far from the average. My farm adjusts for this with the farmer's own harvests, but we have no farm records to check the result.",
    "**A severe drought breaks the range.** In 2015-16 most harvests fell outside it.",
    "**Horticulture is less certain.** For these ten crops we use a state yield, and their district area is from 2015-16.",
    "**Our irrigation figures are old.** Most are from 2015-16. For tur and sesamum we used 2002-03, because later figures in that table look filled in.",
    "**The market may pay less than the support price**, and not every farmer can sell to a government centre. We do not let income change the order of the crops.",
    f"**Gaps in the advice.** We found a fertiliser dose for the farmer's own region or the whole state for only {has['own']} of combinations. Some doses and dates are several years old.",
    "**The water count is untested in the field.** It uses published values and real weather, but nobody has measured the soil of a farm beside it.",
    "**Five seasons are few.** The bad seasons come from one weather point and one yearly harvest for each district. They show what happened, not what will happen.",
    "**Old sources.** The contingency plans are from around 2011 and the cost survey is from 2021-22. Varieties and prices have changed since.",
    "**Two crops in rows** are counted without any gain or loss from growing together, because we found no record to measure it.",
    "**Our ranking favours what is already grown.** It will not discover a promising new crop.",
)
H2("Limits of the tools")
para("The other tools have limits too:")
bullets(
    "**Satellite views are hints.** They do not give the cause, the yield or the nitrogen in the soil. Monsoon cloud can hide a field for weeks. Small fields have few pixels.",
    "**Soil moisture is for an area** about 10 km wide, about a week old, and from a model.",
    "**A green field is not a named crop.** The past seasons show that something grew. Weeds and trees look green too.",
    "**The plan is only as good as the answers.** If the farmer forgets a watering or a tick, the plan does not know.",
    "**The farm report is a picture of one day.** It has to be made again when the weather or the plan changes, and it does not cover two crops together yet.",
    "**The leaf scan is a trial**, with the weak points we showed above.",
    "**AI can word things badly.** Our number check does not catch a wrong sentence with correct numbers.",
    "**Free limits.** Our Gemini key has a small daily limit. When it is used up, the plan, the helper and new summaries stop for a while. The rest works.",
    "**We check the scheme list by hand**, so it becomes old if nobody checks it again.",
    "**We have not yet tried it with farmers.** No agriculture officer or farmer has checked our Hindi and Marathi text.",
)


# ---------- 8 conclusions ----------
H1("Summary, Conclusions, and Future Scope")
H2("Summary of the work")
para("We began with models that had high scores and data that could not be trusted. Our most important step was to check those scores and start again from official records.")
para(f"The site we have now covers {len(P['districts'])} districts and {len(CROPS)} crops in three languages. Before sowing, it gives a ranked list, a comparison of crops, what is known about the land, and a plan for one crop or two. While the crop grows, it goes with the farmer week by week with jobs, bags and water, and it changes the plan when the farmer tells what really happened. A satellite check and a leaf scan help to find trouble. It shows the costs, the income and what a bad season would do, and gives all of it as a PDF. Around these we added schemes, news and a helper that answers in the farmer's language.")
H2("Conclusions")
para("We met our objectives, with the limits given in Chapter 7. Our conclusions are:")
numbered(
    f"**Coverage.** Official records were enough to cover {len(P['districts'])} districts and {len(CROPS)} crops. Every figure on the site can be traced to a table or document.",
    f"**Good data mattered more than a complex model.** A seven-year average of real harvests had a typical error of {p1(met['mean']['median_ape'])}, against {p1(met['ml']['median_ape'])} for machine learning, and anyone can check it.",
    f"**A range is more honest than one number.** Our range held {p0(rng['measured_pct'])} of real harvests against a target of {rng['target_pct']}%. It does not hold in a severe drought.",
    f"**Satellite images help inside a field, but not with the yield.** They did not clearly improve our yield estimates. Patches that we marked as weak were weak again in {weak['weak_again_pct']}% of cases, against {weak['any_patch_pct']}% of all patches.",
    f"**The leaf scan is useful as a first check.** Our model named the right condition for {pct(cane['right_condition'], cane['photos'])} of sugarcane and {pct(cotton['right_condition'], cotton['photos'])} of cotton test photos. Those photos came from the same collections that it learned from, so we call it a trial.",
    "**One farm can be planned from a few answers.** My farm turns the district record, the weather and published guides into a plan for the whole season. We could not test this step, because we found no public farm records.",
    f"**A map must be checked before it is used.** The slope and nearby water from world maps agreed with other sources in our checks. The world soil map had an error of {so['map_error']}, against {so['one_guess_error']} for a single guess, so we left it out.",
    "**The usual year is not enough.** In our example a usual year leaves money, and a bad harvest with a low price leaves a loss. A farmer should see both.",
    "**Saying \"not sure\" is a feature.** We show ranges, refusals and missing figures as they are, because the farmer pays for a wrong answer.",
)
para("Our next step is outside the laptop. We want to sit with farmers and officers and see what helps them.")
# ---------- references ----------
H2("Future scope")
para("These are the steps that we think should come next:")
bullets(
    "**Try it with farmers and a KVK.** We want to watch 10 to 15 farmers use it, voice helper included, and ask an agriculture officer to review the crop lists and wording.",
    "**Collect real farm harvests.** A few hundred plots with location, sowing date and weighed yield would let us test My farm, and satellite images of single fields for yield.",
    "**Measure in a few fields.** We want to check the water count with soil samples, and the weak and pale patches with soil and leaf tests.",
    "**Add soybean to the leaf scan**, and two crops to the farm report.",
    "**Fill the gaps in the advice.** We plan to ask the agricultural universities for missing doses and dates.",
    "**Add market prices** from an official service, and reminders by SMS or WhatsApp.",
    "**Go below the district.** We would like taluka-level yields, and soil tests for all districts instead of 8.",
    "**Prepare for public use.** We have to host it with HTTPS, put leaf photos behind a login, and check the map licence and the limits of the AI service.",
)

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


appendix("Running the Project and Server Addresses")
H3("Starting it")
para("Python 3.11 or newer and Node.js 18 or newer are needed. We run the commands from the project folder. The first two are needed once, and the third again after a change in the frontend folder. When the last one is running, the site opens at http://127.0.0.1:8000.")
listing("Commands to install, build and start the website", [
    "python -m pip install -r backend/requirements.txt",
    "npm --prefix frontend install",
    "npm --prefix frontend run build",
    "python run_server.py",
])
para("For the plan in words, the news summaries and the helper, we write a Gemini key into a file named .env. Without it, these parts are off and everything else works. Our README has the full steps, including opening the site on a phone.")
H3("Yearly and seasonal upkeep")
para("The site stays correct only if a few things are repeated.")
table(["When", "What to do"], [
    ("When new official harvests appear, about once a year", "Run the pipeline again. It downloads the tables, repeats the tests and rebuilds the product file"),
    ("Each kharif and rabi price announcement", "Enter the new support prices in farm_guide.json"),
    ("When a university or ICAR publishes new doses", "Enter them with source and page"),
    ("When ICAR or a university publishes new row ratios, or CRIDA a new contingency plan", "Enter them in pairs.json and contingency.json, with source and page"),
    ("When a newer cost survey comes out", "Run the script that builds the cost figures"),
    ("Before each season", "Check the nine schemes and their dates"),
    ("After any change", "Run the automated tests and build this report again, so that its numbers match the site"),
], [6.2, 10.0], "Yearly and seasonal upkeep.")
H3("Folders")
para("The code and the data are kept in separate folders.")
table(["Folder", "Contents"], [
    ("backend", "The server: ranking, farm calculations, season roadmap, land, two crops, money, report, weather, field view, news, helper"),
    ("frontend", "The website, with texts in three languages"),
    ("data/official", "Source tables, the manifest with checksums, and the hand-typed guides for farm, roadmap, pairs and bad seasons"),
    ("data/product", "The file behind the district pages, the schemes, costs and weather of past seasons, and the results of the field and land checks"),
    ("data/fonts", "The Mukta font for the farm report, with its licence"),
    ("pipeline", "Scripts that download, clean, test and build, and that train and test the leaf model"),
    ("Crop health", "The leaf scan and its two models"),
    ("tests", "Automated tests"),
    ("docs", "This report, the scripts that build it, two sample farm reports, and our plans"),
    ("legacy", "The first version, kept for reference and not loaded"),
], [3.6, 12.6], "The project folder.")
H3("What the server offers")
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
    ("POST /api/farm/roadmap", "The season week by week, with water and the farmer's answers"),
    ("POST /api/farm/money", "Costs, target, rent or buy, and bad seasons"),
    ("GET /api/farm/pairs", "Pairs of crops with an advised row ratio for a district"),
    ("POST /api/farm/two", "Two crops on one field"),
    ("POST /api/farm/report", "The farm report as a PDF in English or Marathi"),
    ("POST /api/farm/land", "Rain, dry spells, slope and water at the marked land"),
    ("POST /api/farm/land/years", "Past seasons of the marked land, and /progress for how far the reading is"),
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
appendix("Crops Covered")
para("We cover 30 crops, each with its seasons, the number of districts and our error in tests.")
table(["Crop", "Seasons", "Districts", "Typical error in tests"],
      [(CROPS[i]["name"], ", ".join(say(s) for s in order if s in seasons[i]), len(dist[i]), errors(i)) for i in CROPS],
      [4.6, 4.4, 1.9, 5.3], "The 30 crops covered. Error is the middle error for that crop and season, shown where there are at least 60 tested cases.")
appendix("Government Prices Used")
para("We use these government prices for the income in My farm.")
rows = []
for c, pr in G["prices"].items():
    v = defaultdict(list)
    for s in order:
        if s in pr:
            v[pr[s]].append(say(s))
    rows.append((short(c), "; ".join(rupees(x) + (f" ({', '.join(ss)})" if len(v) > 1 else "") for x, ss in v.items()), pr["year"], "FRP" if pr["src"] == "frp" else "MSP"))
table(["Crop", "Price for one quintal", "Season", "Kind"], rows, [5.2, 6.6, 2.6, 1.8],
      "Minimum Support Prices (MSP) and the Fair and Remunerative Price of sugarcane (FRP). Cotton is for seed cotton and rice for paddy. Horticulture crops have no support price.")
appendix("Fertiliser Doses Used")
para("We typed these doses from the published documents, and note the page for each where there is one.")
REG = {"vidarbha": "Vidarbha", "marathwada": "Marathwada", "western": "Western", "khandesh": "Khandesh", "konkan": "Konkan", "state": "Whole state"}
PUB = {"icar_kharif": "ICAR kharif 2025", "icar_rabi": "ICAR rabi 2021-22", "pdkv2017": "PDKV 2017", "pdkv2020": "PDKV 2020", "pdkv2021": "PDKV 2021",
       "pdkv2023": "PDKV 2023", "mpkv_ar": "MPKV 2021-22", "cotton_state": "Cotton package"}


def span(v):
    return str(v[0]) if v[0] == v[1] else f"{v[0]}-{v[1]}"


table(["Crop and season", "Region", "N", "P2O5", "K2O", "Source"],
      [(f"{short(d['crop'])}, {say(d['season']).lower()}" + (f" ({'rain only' if d['water'] == 'rainfed' else 'irrigated'})" if d.get("water") else ""),
        REG[d["region"]], span(d["n"]), span(d["p"]), span(d["k"]), PUB[d["src"]] + (f", p. {d['page']}" if d.get("page") else "")) for d in G["doses"]],
      [4.2, 2.8, 1.9, 1.5, 1.5, 4.9], "Published doses in kilograms per hectare, before any soil test. Western means Western Maharashtra, and the page is that of the PDF.")
appendix("Schemes Listed")
para("We list these nine schemes on the site.")
table(["Scheme", "What it gives", "Source"],
      [(s["en"]["name"], s["en"]["gives"], s["source"]["name"]) for s in SCHEMES["schemes"]], [4.4, 8.2, 3.6],
      f"The nine schemes as shown on the site, checked on {int(SCHEMES['checked'][8:])} December 2026. Rules change, so check the official page before applying.")

appendix("Pairs of Crops for Mixed Rows")
para("We typed these pairs from the published documents. On the site, a pair appears only in a district where both crops have an official record in that season.")
AREA = {None: "Whole state", "akola": "Vidarbha", "parbhani": "Marathwada", "solapur": "Western and Khandesh", "khandesh": "Khandesh and Nashik"}
DOC = {"icar_pairs": "Indian Farming 2022", "icar_kharif": "ICAR kharif 2025", "cotton_state": "Cotton package", "mpkv_ar": "MPKV 2021-22"}
table(["Crops", "Rows", "Season", "Area", "Source"],
      [(f"{short(q['a'])} and {short(q['b']).lower()}", f"{q['rows'][0]} : {q['rows'][1]}", q["season"], AREA[q["place"]], f"{DOC[q['src']]}, p. {q['page']}") for q in PAIRS["pairs"]],
      [4.6, 1.5, 1.8, 4.5, 3.8], "Pairs of crops with an advised row ratio. The areas are the districts around the research centre that tested the ratio, and Western means Western Maharashtra.")

# ---------- references: one list in alphabetical order ----------
PAPERS = [
    "Allen, R.G., Pereira, L.S., Raes, D. & Smith, M. 1998. Crop evapotranspiration: Guidelines for computing crop water requirements. FAO Irrigation and Drainage Paper 56. Food and Agriculture Organization of the United Nations, Rome. Available from: https://www.fao.org/4/x0490e/x0490e00.htm. [December 2026].",
    "Artifex Software. PyMuPDF (GNU AGPL). Available from: https://pymupdf.readthedocs.io. [December 2026].",
    "Ek Type. Mukta font family (SIL Open Font License 1.1). Available from: https://fonts.google.com/specimen/Mukta. [December 2026].",
    "Breiman, L. 2001. Random forests. Machine Learning, 45(1): 5-32.",
    "Burke, M. & Lobell, D.B. 2017. Satellite-based assessment of yield variation and its determinants in smallholder African systems. Proceedings of the National Academy of Sciences, 114(9): 2189-2194.",
    "Drusch, M., Del Bello, U., Carlier, S. et al. 2012. Sentinel-2: ESA's optical high-resolution mission for GMES operational services. Remote Sensing of Environment, 120: 25-36.",
    "Ferentinos, K.P. 2018. Deep learning models for plant disease detection and diagnosis. Computers and Electronics in Agriculture, 145: 311-318.",
    "Gebbers, R. & Adamchuk, V.I. 2010. Precision agriculture and food security. Science, 327(5967): 828-831.",
    "Gitelson, A.A., Merzlyak, M.N. & Lichtenthaler, H.K. 1996. Detection of red edge position and chlorophyll content by reflectance measurements near 700 nm. Journal of Plant Physiology, 148(3-4): 501-508.",
    "Huete, A., Didan, K., Miura, T., Rodriguez, E.P., Gao, X. & Ferreira, L.G. 2002. Overview of the radiometric and biophysical performance of the MODIS vegetation indices. Remote Sensing of Environment, 83(1-2): 195-213.",
    "Hughes, D.P. & Salathé, M. 2015. An open access repository of images on plant health to enable the development of mobile disease diagnostics. arXiv:1511.08060. PlantVillage photos available from: https://github.com/spMohanty/PlantVillage-Dataset. [December 2026].",
    "Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q. & Liu, T.-Y. 2017. LightGBM: A highly efficient gradient boosting decision tree. Advances in Neural Information Processing Systems, 30: 3146-3154.",
    "Lewis, P., Perez, E., Piktus, A. et al. 2020. Retrieval-augmented generation for knowledge-intensive NLP tasks. Advances in Neural Information Processing Systems, 33. arXiv:2005.11401.",
    "Mohanty, S.P., Hughes, D.P. & Salathé, M. 2016. Using deep learning for image-based plant disease detection. Frontiers in Plant Science, 7: 1419.",
    "Muñoz-Sabater, J., Dutra, E., Agustí-Panareda, A. et al. 2021. ERA5-Land: a state-of-the-art global reanalysis dataset for land applications. Earth System Science Data, 13(9): 4349-4383.",
    "Paudel, D., Boogaard, H., de Wit, A., Janssen, S., Osinga, S., Pylianidis, C. & Athanasiadis, I.N. 2021. Machine learning for large-scale crop yield forecasting. Agricultural Systems, 187: 103016.",
    "Pudumalar, S., Ramanujam, E., Rajashree, R.H., Kavya, C., Kiruthika, T. & Nisha, J. 2017. Crop recommendation system for precision agriculture. 2016 Eighth International Conference on Advanced Computing (ICoAC), pp. 32-36.",
    "Rouse, J.W., Haas, R.H., Schell, J.A. & Deering, D.W. 1974. Monitoring vegetation systems in the Great Plains with ERTS. NASA SP-351, Vol. 1, pp. 309-317.",
    "Sandler, M., Howard, A., Zhu, M., Zhmoginov, A. & Chen, L.-C. 2018. MobileNetV2: Inverted residuals and linear bottlenecks. IEEE/CVF Conference on Computer Vision and Pattern Recognition, pp. 4510-4520.",
    "Singh, D., Jain, N., Jain, P., Kayal, P., Kumawat, S. & Batra, N. 2020. PlantDoc: A dataset for visual plant disease detection. Proceedings of the 7th ACM IKDD CoDS and 25th COMAD, pp. 249-253. Photos available from: https://github.com/pratikkayal/PlantDoc-Dataset. [December 2026].",
    "Tan, M. & Le, Q.V. 2019. EfficientNet: Rethinking model scaling for convolutional neural networks. International Conference on Machine Learning. arXiv:1905.11946.",
    "van Klompenburg, T., Kassahun, A. & Catal, C. 2020. Crop yield prediction using machine learning: A systematic literature review. Computers and Electronics in Agriculture, 177: 105709.",
    "Daphal, S. & Koli, S. 2022. Sugarcane Leaf Disease Dataset. Savitribai Phule Pune University. Mendeley Data. https://doi.org/10.17632/9424skmnrk.1",
    "Bishshash, P., Nirob, M.A.S., Shikder, M.H. & Sarower, A. 2024. SAR-CLD-2024: A Comprehensive Dataset for Cotton Leaf Disease Detection. Daffodil International University. Mendeley Data. https://doi.org/10.17632/b3jy2p6k8w.2",
    "Shinde, S. & Attar, V. 2024. MH-SoyaHealthVision. COEP Technological University. Mendeley Data. https://doi.org/10.17632/hkbgh5s3b7.1",
    "Open-Meteo. Weather forecast and archive, with ERA5-Land soil moisture (CC BY 4.0). Available from: https://open-meteo.com. [December 2026].",
    "Copernicus Sentinel-2 Level-2A. Microsoft Planetary Computer. Available from: https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a. [December 2026].",
    "European Space Agency. WorldCover 2021. Microsoft Planetary Computer. Available from: https://planetarycomputer.microsoft.com/dataset/esa-worldcover. [December 2026].",
    "Mahasamvad, Government of Maharashtra. Press releases. Available from: https://mahasamvad.in. [December 2026].",
    "Maharashtra State Agricultural Marketing Board. Market prices (linked, not copied). Available from: https://www.msamb.com. [December 2026].",
    "Google. Gemini API. Available from: https://ai.google.dev. [December 2026].",
    "India Science and Technology Portal. Meghdoot: mobile app for weather-based agro-advisories. Available from: https://www.indiascienceandtechnology.gov.in/stihighlights/meghdoot-mobile-app-weather-based-agro-advisories. [December 2026].",
    "Press Information Bureau. Kisan e-Mitra. Available from: https://pib.gov.in/PressReleasePage.aspx?PRID=1982790. [December 2026].",
    "eGov magazine (May 2025). Maharashtra launches MahaVISTAAR-AI. Available from: https://egov.eletsonline.com/2025/05/maharashtra-launches-mahavistaar-ai-to-digitally-empower-farmers-with-ai-driven-services/. [December 2026].",
    "Business Standard (16 August 2024). Government launches satellite-based agricultural decision support system. Available from: https://www.business-standard.com/india-news/govt-launches-satellite-based-agricultural-decision-support-system-124081600826_1.html. [December 2026].",
]
PAPERS += [f"{M[k]['publisher'].rstrip('.')}. {M[k]['title']}. Available from: {M[k]['page']}. [{int(M[k]['retrieved_utc'][8:10])} December 2026]." for k, _, _ in SRC]
PAPERS += [f"{s['publisher'].rstrip('.')}. {s['title']}. Available from: {s['url']}. [December 2026]." for k, s in G["sources"].items() if not k.startswith("pdkv")]
PAPERS.append("Dr. Panjabrao Deshmukh Krishi Vidyapeeth (PDKV), Akola. Research recommendations 2017, 2020, 2021 and 2023. Available from: " + ", ".join(s["url"] for k, s in G["sources"].items() if k.startswith("pdkv")) + ". [December 2026].")
from backend.services import land
more = {k: v for d in (ROAD["sources"], PAIRS["sources"], BADYEARS["sources"], land.SOURCES) for k, v in d.items() if k not in ("fao56", "cost_survey", "nasa_power", "land_rain")}
PAPERS += [f"{v['publisher'].rstrip('.')}. {v['title']}. Available from: {v['url']}. [December 2026]." for v in more.values()]
opener(None, "REFERENCES")
for s in sorted(PAPERS, key=str.casefold):
    q = spaced(doc.add_paragraph(), 0, 5, 1, LEFT)
    q.paragraph_format.left_indent, q.paragraph_format.first_line_indent = Cm(0.75), Cm(-0.75)
    q.paragraph_format.keep_together = True
    q.add_run(s)

# ---------- the lists at the front, now that every table and figure is known ----------
for kind, spot in (("Table", spot_tables), ("Figure", spot_figures)):
    t = doc.add_table(rows=1, cols=3)
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    borders(t, "top", "bottom", "insideH")
    for c, v, w in zip(t.rows[0].cells, (kind, "Title", "Page"), (1.6, WIDTH - 3.1, 1.5)):
        cell(c, v, w, 11, True, pad=(0, 70), line=1.5)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for num, title, mark in LISTS[kind]:
        row = t.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        cell(row.cells[0], num, 1.6, 11, pad=(0, 70), line=1.5)
        cell(row.cells[1], title, WIDTH - 3.1, 11, pad=(0, 70), line=1.5)
        field(cell(row.cells[2], "", 1.5, 11, pad=(0, 70), line=1.5), f"PAGEREF {mark} \\h", "-", 11)
    for row in t.rows:
        for c in row.cells:
            spaced(c.paragraphs[0], 0, 0)
    spot._p.addnext(t._tbl)
    spot._p.getparent().remove(spot._p)

mention()
import report_layout

if FIT:
    LAYOUT_FILE.write_text(json.dumps(report_layout.fit(doc, FLOATS), indent=1, ensure_ascii=False), encoding="utf8")
    sys.exit()
report_layout.apply(doc, FLOATS, LAYOUT)

doc.core_properties.title = TITLE
doc.core_properties.author = ", ".join(a for a, _ in TEAM)
doc.save(OUT)

try:
    import win32com.client
except ImportError:
    print("Open the file in Word, press Ctrl+A and then F9 to fill in the page numbers.")
else:
    word = win32com.client.DispatchEx("Word.Application")
    try:
        d = word.Documents.Open(str(OUT))
        d.TablesOfContents(1).Update()
        for k, left in ((-20, 0), (-21, 2.4), (-22, 2.4)):  # Word sets its own look for the contents
            f = d.Styles(k).ParagraphFormat
            f.SpaceBefore = f.SpaceAfter = 0
            f.LineSpacingRule, f.LeftIndent = 1, left / 2.54 * 72
        d.Fields.Update()
        d.TablesOfContents(1).UpdatePageNumbers()
        d.Save()
        print(d.ComputeStatistics(2), "pages")
        if "--pdf" in sys.argv:
            d.ExportAsFixedFormat(str(Path(sys.argv[sys.argv.index("--pdf") + 1]).resolve()), 17)
        d.Close(False)
    finally:
        word.Quit()
print(OUT, {k: len(v) for k, v in LISTS.items()})
