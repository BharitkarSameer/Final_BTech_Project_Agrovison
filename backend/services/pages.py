"""Lays blocks of HTML out on A4 pages with PyMuPDF, which joins Devanagari letters correctly.

MuPDF can flow HTML over pages by itself, but then it cuts coloured rows in two and does not repeat the head of a table.
So each block is measured and placed here on its own, and a table is one block per row."""
from __future__ import annotations

import base64
import io
import re
from hashlib import md5
from threading import Lock

from backend.config import ROOT

W, H = 595.0, 842.0  # A4 in points
LEFT, TOP, BOTTOM = 44.0, 56.0, 46.0
WIDE = W - 2 * LEFT
PAD = 6  # left and right inside a table cell
GREEN, LEAF, DEEP, SUN, INK, MUTED, LINE, SOFT, SAND, RED = "#17663c", "#5c8f6c", "#0e3322", "#f5b52e", "#15241b", "#536258", "#dbe3d9", "#e4efe4", "#f6efe2", "#a5332d"
WATER = "#2f7fa8"
CSS = f"""
@font-face {{ font-family: M; src: url(Mukta-Regular.ttf); }}
@font-face {{ font-family: M; font-weight: bold; src: url(Mukta-Bold.ttf); }}
body {{ font-family: M; font-size: 10pt; line-height: 1.35; color: {INK}; margin: 0; }}
p, h1, h2, h3, ul, ol, li, table {{ margin: 0; padding: 0; }}
h2 {{ font-size: 17pt; line-height: 1.2; color: {GREEN}; }}
h3 {{ font-size: 11.5pt; line-height: 1.3; }}
a {{ color: {GREEN}; text-decoration: none; }}
table {{ border-collapse: collapse; }}
td {{ padding: 4pt {PAD}pt; }}
.line td {{ border-bottom: 0.6pt solid {LINE}; }}
.head td {{ color: {MUTED}; font-size: 9pt; font-weight: bold; border-bottom: 1pt solid {LEAF}; }}
.on td {{ background-color: {SOFT}; }}
.sum td {{ font-weight: bold; border-top: 1pt solid {LEAF}; }}
.r {{ text-align: right; }}
.c {{ text-align: center; }}
.m {{ color: {MUTED}; }}
.s {{ font-size: 8.5pt; }}
.g {{ color: {GREEN}; }}
.loss {{ color: {RED}; font-weight: bold; }}
.late {{ color: {RED}; }}
.w {{ color: {WATER}; }}
.big {{ font-size: 14pt; font-weight: bold; line-height: 1.25; }}
.note td {{ background-color: {SAND}; padding: 6pt 9pt; }}
.card td {{ background-color: {SOFT}; padding: 7pt 9pt; }}
.white {{ color: #ffffff; }}
.h1 {{ font-size: 30pt; font-weight: bold; line-height: 1.15; }}
"""
_one = Lock()  # MuPDF must not be used by two threads at once


def svg(w: float, h: float, inside: str, back: str = "#ffffff", sharp: int = 4) -> str:
    """A drawing. MuPDF turns it into a picture at its own size, so it is made larger and shown smaller to stay sharp in print."""
    x = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * sharp:g}" height="{h * sharp:g}" viewBox="0 0 {w:g} {h:g}">{rect(0, 0, w, h, back)}{inside}</svg>'
    return f'<img src="data:image/svg+xml;base64,{base64.b64encode(x.encode()).decode()}" style="width:{w:g}pt;height:{h:g}pt"/>'


def rect(x: float, y: float, w: float, h: float, fill: str, r: float = 0) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" rx="{r:g}" fill="{fill}"/>'


def row(cells: list[str], widths: list[float], cls: str = "line", right: tuple[int, ...] = ()) -> str:
    """One table row. Widths are shares of the page width."""
    all_ = sum(widths)
    pad = 9 if cls in ("note", "card") else PAD
    tds = "".join(f'<td style="width:{WIDE * w / all_ - 2 * pad:.1f}pt"{" class=" + chr(34) + "r" + chr(34) if i in right else ""}>{c}</td>' for i, (c, w) in enumerate(zip(cells, widths)))
    return f'<table class="{cls}"><tr>{tds}</tr></table>'


class Book:
    """Collects blocks, then makes the PDF."""

    def __init__(self):
        self.blocks: list[dict] = []
        self.parts: list[tuple[str, int]] = []  # title, number of its block

    def put(self, html: str, gap: float = 5, keep: bool = False, head: str | None = None, new: bool = False):
        """gap: space above. keep: stay on one page with the next block. head: table head to repeat on a new page."""
        self.blocks.append({"html": html, "gap": gap, "keep": keep, "head": head, "new": new})

    def part(self, title: str, new: bool = False):
        self.parts.append((title, len(self.blocks)))
        self.put(f"<h2>{title}</h2>", gap=20, keep=True, new=new)

    def h3(self, text: str):
        self.put(f"<h3>{text}</h3>", gap=10, keep=True)

    def p(self, text: str, cls: str = "", gap: float = 5, keep: bool = False):
        self.put(f'<p class="{cls}">{text}</p>', gap=gap, keep=keep)

    def note(self, text: str):
        self.put(row([text], [1], "note"), gap=7)

    def bullets(self, items: list[str]):
        for x in items:
            self.put(row(["•", x], [2.4, 97.6], "plain"), gap=-3)

    def table(self, head: list[str] | None, rows: list, widths: list[float], right: tuple[int, ...] = (), split: bool = False):
        """A row is a list of cells, or a pair of its class and the cells. A short table stays on one page unless split."""
        h = row(head, widths, "head", right) if head else None
        if h:
            self.put(h, gap=7, keep=True)
        for i, r in enumerate(rows):
            cls, cells = r if isinstance(r, tuple) else ("line", r)
            together = not split and len(rows) <= 12 and i < len(rows) - 1
            self.put(row(cells, widths, cls, right), gap=0 if h or i else 7, head=h, keep=together or (i == 0 and len(rows) > 1 and not split))

    def pdf(self, cover, foot, title: str, lang: str) -> bytes:
        """cover(number of the page for each part) and foot(page, pages) return [(html, x, y, width)]."""
        import fitz

        with _one:
            fonts = fitz.Archive(str(ROOT / "data" / "fonts"))
            have: set[str] = set()

            def picture(m) -> str:
                name = md5(m[1].encode()).hexdigest() + ".svg"
                if name not in have:
                    have.add(name)
                    fonts.add(base64.b64decode(m[1]), name)
                return f'src="{name}"'

            story = lambda html: fitz.Story(re.sub(r'src="data:image/svg\+xml;base64,([^"]+)"', picture, html), CSS, archive=fonts)  # MuPDF wants its pictures as files

            def height(html: str, wide: float = WIDE) -> float:
                return story(html).place(fitz.Rect(0, 0, wide, 4000))[1][3]

            tall = [height(b["html"]) for b in self.blocks]
            pages, y, at = [[]], TOP, {}
            end = H - BOTTOM
            for i, b in enumerate(self.blocks):
                j = i
                need = b["gap"] + tall[i]
                while self.blocks[j]["keep"] and j + 1 < len(self.blocks):
                    j += 1
                    need += self.blocks[j]["gap"] + tall[j]
                if pages[-1] and (b["new"] or y + min(need, end - TOP) > end):
                    pages.append([])
                    y = TOP
                    if b["head"] and (i and self.blocks[i - 1]["html"] != b["head"]):
                        pages[-1].append((b["head"], LEFT, y, WIDE))
                        y += height(b["head"])
                y += b["gap"] if pages[-1] else 0
                at[i] = len(pages) + 1  # the cover is page 1
                pages[-1].append((b["html"], LEFT, y, WIDE))
                y += tall[i]

            total = len(pages) + 1
            out = io.BytesIO()
            writer = fitz.DocumentWriter(out)
            links = []
            for n, page in enumerate([cover({t: at[i] for t, i in self.parts}), *pages], 1):
                dev = writer.begin_page(fitz.Rect(0, 0, W, H))
                for html, x, top, wide in [*page, *(foot(n, total) if n > 1 else [])]:
                    s = story(html)
                    s.place(fitz.Rect(x, top, x + wide, H + 400))
                    s.element_positions(lambda p: links.append((n - 1, p.rect, p.href)) if p.href else None)
                    s.draw(dev)
                writer.end_page()
            writer.close()
            doc = fitz.open("pdf", out.getvalue())
            for n, r, href in links:
                doc[n].insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(r), "uri": href})
            doc.set_metadata({"title": title, "author": "KrishiDrishti", "creator": "KrishiDrishti", "producer": "PyMuPDF"})
            doc.set_language(lang)
            doc.set_toc([[1, t, at[i]] for t, i in self.parts])
            doc = fitz.open("pdf", doc.tobytes(garbage=4))  # one copy of each font before it is cut down to the letters used
            doc.subset_fonts()
            return doc.tobytes(garbage=4, deflate=True)
