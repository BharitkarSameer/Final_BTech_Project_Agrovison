"""Decide where the pictures and tables of the report go, so that pages are full.

The text of a chapter keeps its order, and so do the pictures and tables. A picture that does not fit at the foot of a page
moves a little further on, and the text after it moves up, as in a printed book. It never comes before the paragraph that
mentions it and never leaves its chapter. A screenshot may also shrink by up to a quarter.

fit()   measures every paragraph, row and picture in Word and returns the best layout for each chapter
apply() puts the pictures and tables where the layout says
"""
from __future__ import annotations

import tempfile
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

PAGE = 29.7 / 2.54 * 72 - 2 * 2.5 / 2.54 * 72  # height of the text area in points
SLACK = 5.0  # Word and this model may differ by a few points
CM = 72 / 2.54
LINE = 20.7
SCALES = (1.0, 0.94, 0.88, 0.82, 0.76)


def chapters(doc, floats):
    """For each chapter and appendix: its text blocks and its floats, in order."""
    mine = {id(e): f for f in floats for e in f["els"]}
    out, cur, seen = [], None, set()
    for e in doc.element.body:
        if e.tag == qn("w:sectPr"):
            continue
        f = mine.get(id(e))
        if cur is not None and f is not None:
            if id(f) not in seen:
                seen.add(id(f))
                cur["floats"].append(f)
                f["home"] = len(cur["text"])
            continue
        p = Paragraph(e, doc) if e.tag == qn("w:p") else None
        if p is not None and p.text.startswith("Chapter ") and len(p.text) < 11 and p.runs[0].font.size and p.runs[0].font.size.pt == 18:
            cur = {"name": p.text, "text": [], "floats": []}
            out.append(cur)
        elif p is not None and p.text == "Appendix I":
            cur = None
        if cur is not None and not (p is not None and not p.text and e.find(".//" + qn("w:sectPr")) is not None):
            cur["text"].append(e)
    return out


def spacing(e, doc):
    """Space before and after a paragraph, from itself or its style."""
    if e.tag != qn("w:p"):
        return 0, 0
    p, got = Paragraph(e, doc), []
    for what in ("space_before", "space_after"):
        v, s = getattr(p.paragraph_format, what), p.style
        while v is None and s is not None:
            v, s = getattr(s.paragraph_format, what), s.base_style
        got.append(v.pt if v is not None else 0)
    return got


def measure(doc, groups):
    """Height of each group of elements, and for tables the place of each row. Every group gets a page of its own."""
    import win32com.client

    body = doc.element.body
    last = body[-1]
    for e in list(body)[:-1]:
        body.remove(e)
    for tag in ("w:pgNumType", "w:titlePg", "w:footerReference"):
        for x in last.findall(qn(tag)):
            last.remove(x)
    last.find(qn("w:pgSz")).set(qn("w:h"), "31000")
    k = 0

    def mark(p):
        nonlocal k
        for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
            b = OxmlElement(tag)
            b.set(qn("w:id"), str(9000 + k))
            if tag.endswith("Start"):
                b.set(qn("w:name"), f"probe{k}")
            p.append(b)
        k += 1
        return k - 1

    def probe(new_page):
        p = doc.add_paragraph()
        f = p.paragraph_format
        f.space_before = f.space_after = Pt(0)
        f.line_spacing = Pt(10)
        f.page_break_before = new_page
        p.add_run(".")
        return mark(p._p)

    spots = []
    for els in groups:
        a, rows = probe(True), []
        for e in els:
            c = deepcopy(e)
            for x in c.findall(".//" + qn("w:pageBreakBefore")):
                x.getparent().remove(x)
            last.addprevious(c)
            if c.tag == qn("w:tbl"):
                rows = [mark(tr.find(qn("w:tc")).find(qn("w:p"))) for tr in c.findall(qn("w:tr"))]
        spots.append((a, rows, probe(False)))
    path = Path(tempfile.mkdtemp()) / "measure.docx"
    doc.save(path)
    word = win32com.client.DispatchEx("Word.Application")
    try:
        d = word.Documents.Open(str(path), ReadOnly=True)
        y = [d.Bookmarks(f"probe{i}").Range.Information(6) for i in range(k)]
        d.Close(False)
    finally:
        word.Quit()
    return [(y[b] - y[a] - 10, [y[r] - y[a] - 10 for r in rows]) for a, rows, b in spots]


def units(doc, ch, size):
    """Text that must stay together becomes one unit: a heading with its paragraph, an introduction with its first point."""
    out, head, glue = [], [], False
    for k, e in enumerate(ch["text"]):
        p = Paragraph(e, doc) if e.tag == qn("w:p") else None
        before, after = spacing(e, doc)
        h = size[id(e)]
        name = p.style.name if p is not None else ""
        bullet = name.startswith("List")
        block = {"h": h - before - after, "before": before, "after": after, "last": k}
        block["lines"] = round(block["h"] / LINE) if p is not None and name in ("Normal", "List Bullet", "List Number") and abs(block["h"] / LINE - round(block["h"] / LINE)) < 0.06 else 0
        if head and not glue:
            glue = True
        head.append(block)
        stays = p is not None and (name.startswith("Heading") or (p.runs and p.runs[0].font.size and p.runs[0].font.size.pt == 18) or p.text.rstrip().endswith(":"))
        if stays:
            continue
        # a point in a list does not let a picture come between it and the point before
        out.append({"blocks": head, "last": k, "joined": bullet and len(head) == 1})
        head = []
    if head:
        out.append({"blocks": head, "last": len(ch["text"]) - 1, "joined": False})
    return out


def settle(y, after, b, top):
    """Where the body of a block starts. Word uses the larger of the two spaces between paragraphs."""
    return y + max(0, b["before"] - after) if not top else b["before"]


def put(unit, y, after):
    """Place a unit from y. Returns (pages turned, new y, space after, empty space left behind)."""
    pages = gap = 0
    for i, b in enumerate(unit["blocks"]):
        start = y + max(0, b["before"] - after)
        end = start + b["h"]
        if end > PAGE - SLACK:
            fit = int((PAGE - SLACK - start) // LINE)
            n = b["lines"]
            take = min(fit, n - 2)
            if n >= 4 and take >= 2:
                y, after = (n - take) * LINE + b["after"], b["after"]
                pages += 1
                continue
            if i:  # the heading goes along
                first = unit["blocks"][0]
                return turn(unit, gap_at(unit, i, y, after))
            return turn(unit, max(0, PAGE - y))
        y, after = end + b["after"], b["after"]
    return pages, y, after, gap


def gap_at(unit, i, y, after):
    used = sum(b["h"] + max(b["before"], 0) for b in unit["blocks"][:i])
    return max(0, PAGE - y + used)


def turn(unit, gap):
    y = after = 0
    for b in unit["blocks"]:
        y += max(0, b["before"] - after) + b["h"] + b["after"]
        after = b["after"]
    return 1, y, after, gap


def best(ch, us):
    fl = ch["floats"]
    ready = []  # a float may follow once this many units are placed
    for f in fl:
        ready.append(next(i for i, u in enumerate(us) if u["last"] >= f["cited"]) + 1)

    def bad(g):
        return (g / 6) ** 2 if g > 14 else 0

    @lru_cache(None)
    def go(i, j, y, after, tops):
        """Least cost from here: i units and j floats are placed, and the page is filled down to y."""
        if i == len(us) and j == len(fl):
            return (0.0 if y > 150 else 60.0), ()
        ans = (1e18, ())
        late = sum(1 for k in range(j, len(fl)) if ready[k] <= i)
        if i < len(us):
            turned, y2, a2, gap = put(us[i], y, after)
            c, rest = go(i + 1, j, round(y2, 1), a2, 0)
            c += bad(gap) + 150 * turned + 9 * late + (25 * late if len(us[i]["blocks"]) > 1 else 0)
            ans = min(ans, (c, (("t",),) + rest), key=lambda x: x[0])
        if j < len(fl) and ready[j] <= i and (i == len(us) or not us[i]["joined"]):
            f = fl[j]
            for s in SCALES if f["img"] else (1.0,):
                h = f["h"] - f["img"] * CM * (1 - s)
                small = {1.0: 0, 0.94: 4, 0.88: 14, 0.82: 40, 0.76: 70}[s]
                start = y + max(0, f["before"] - after)
                if start + h - f["before"] - f["after"] <= PAGE - SLACK:
                    c, rest = go(i, j + 1, round(start + h - f["before"], 1), f["after"], 0)
                    ans = min(ans, (c + small, (("f", s),) + rest), key=lambda x: x[0])
                    continue
                if h <= PAGE - SLACK:
                    c, rest = go(i, j + 1, round(h, 1), f["after"], 0)
                    ans = min(ans, (c + small + bad(PAGE - y) + 150, (("f", s),) + rest), key=lambda x: x[0])
                rows = f["rows"]
                if len(rows) > 8 and s == 1.0:  # a long table may run on to the next page, with its heading row again
                    top = rows[1] - rows[0]
                    for cut in range(len(rows) - 3, 3, -1):
                        if start - f["before"] + rows[cut] <= PAGE - SLACK:
                            y2 = top + h - rows[cut]
                            if y2 > PAGE - SLACK:
                                break
                            c, rest = go(i, j + 1, round(y2, 1), f["after"], 0)
                            ans = min(ans, (c + 45 + 150 + bad(max(0, PAGE - (start - f["before"] + rows[cut]) - 30)), (("f", s),) + rest), key=lambda x: x[0])
                            break
        return ans

    return go(0, 0, 0.0, 0, 0)


def fit(doc, floats):
    import sys

    sys.setrecursionlimit(20000)
    chs = chapters(doc, floats)
    groups = [[e] for c in chs for e in c["text"]] + [f["els"] for c in chs for f in c["floats"]]
    sizes = measure(doc, groups)
    size = {id(g[0]): s for g, s in zip(groups, sizes)}
    out = {}
    for c in chs:
        us = units(doc, c, {id(e): size[id(e)][0] for e in c["text"]})
        for f in c["floats"]:
            f["h"], f["rows"] = size[id(f["els"][0])]
            f["before"], f["after"] = spacing(f["els"][0], doc)[0], spacing(f["els"][-1], doc)[1]
            f["cited"] = next((k for k, e in enumerate(c["text"]) if f["talk"] is not None and e is f["talk"]._p), f["home"] - 1)
        cost, steps = best(c, us)
        i = j = 0
        for s in steps:
            if s[0] == "t":
                i += 1
            else:
                f = c["floats"][j]
                out[f["key"]] = {"after": us[i - 1]["last"], "scale": s[1]}
                j += 1
        print(c["name"], "cost", round(cost), "floats", len(c["floats"]), "smaller", sum(1 for s in steps if s[0] == "f" and s[1] < 1))
    return out


def apply(doc, floats, layout):
    if not layout:
        return
    for c in chapters(doc, floats):
        spot = {}
        for f in c["floats"]:
            k = layout.get(f["key"], {}).get("after", f["home"] - 1)
            k = min(max(k, 0), len(c["text"]) - 1)
            at = spot.get(k, c["text"][k])
            for e in f["els"]:
                at.addnext(e)
                at = e
            spot[k] = at
