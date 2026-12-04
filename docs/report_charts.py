"""Charts, maps and diagrams for the project report. Every number is read from the files the website uses.

Three pictures need local files that are too large for the repository (field_images/ and leaf_photos/).
Without them the copies already in docs/report_figures/ are kept.
"""
from __future__ import annotations

import io
import json
import pickle
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.services import advisor, farm, roadmap  # noqa: E402  the same code the website runs

FIG = ROOT / "docs" / "report_figures"
P = json.loads((ROOT / "data/product/cropsense.json").read_text(encoding="utf8"))
SHAPES = json.loads((ROOT / "data/official/districts.geojson").read_text(encoding="utf8"))["features"]
LEAF = json.loads((ROOT / "Crop health/plant-health-monitor/artifacts/field_crops/field_crops_test.json").read_text(encoding="utf8"))
CHECK = json.loads((ROOT / "data/product/field_check.json").read_text(encoding="utf8"))
EV, RECS, CROPS = P["evaluation"], P["records"], P["crops"]
GREEN, DEEP, SUN, PALE, TINT, INK, MUTED, LINE, RUST = "#17663c", "#0e3322", "#f5b52e", "#b3ccb8", "#e6efe6", "#15241b", "#5a685f", "#dfe6de", "#b8431a"
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "text.color": INK, "axes.edgecolor": LINE, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})
RAMP = matplotlib.colors.LinearSegmentedColormap.from_list("g", ["#e3ede2", "#8fb596", GREEN, DEEP])
W = 6.4  # inches: the text width of the report


def short(crop: str) -> str:
    return CROPS[crop]["name"].split(" (")[0]


def save(fig, name):
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=200, bbox_inches="tight", facecolor="white", pad_inches=0.06)
    plt.close(fig)
    path = FIG / f"{name}.png"
    # Windows sometimes locks a picture for a moment, so leave unchanged ones alone.
    if not path.exists() or path.read_bytes() != out.getvalue():
        path.write_bytes(out.getvalue())


def bare(ax, x=False):
    ax.xaxis.set_visible(x)
    for s in ("bottom", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(left=False, bottom=False)


# ---------- results ----------
def methods():
    names = {"mean": "Seven-year average (used)", "shrunk": "Average pulled to the state", "ml": "Machine learning (LightGBM)",
             "median": "Seven-year median", "last": "Last known harvest", "state": "State average"}
    rows = sorted(((EV["methods"][k]["median_ape"], v, k) for k, v in names.items()), reverse=True)
    fig, ax = plt.subplots(figsize=(W, 2.5))
    ax.barh([r[1] for r in rows], [r[0] for r in rows], height=0.55, color=[GREEN if r[2] == "mean" else PALE for r in rows])
    for i, r in enumerate(rows):
        ax.text(r[0] + 0.4, i, f"{r[0]:.1f}%", va="center")
    ax.set_xlim(0, 36)
    bare(ax)
    save(fig, "methods")


def range_by_year():
    by = EV["range"]["by_year"]
    fig, ax = plt.subplots(figsize=(W, 2.6))
    low = min(by, key=by.get)
    ax.bar([k[2:] for k in by], list(by.values()), width=0.55, color=[RUST if k == low else PALE for k in by], zorder=2)
    for i, v in enumerate(by.values()):
        ax.text(i, 3, f"{v:.0f}%", ha="center", fontsize=9, color="white" if v == by[low] else INK)
    ax.axhline(80, color=INK, lw=1, ls=(0, (4, 3)), zorder=3)
    ax.text(len(by) - 0.4, 80, "Target\n80%", va="center", color=MUTED, fontsize=9)
    ax.set_xlim(-0.6, len(by) - 0.5)
    ax.set_ylim(0, 103)
    bare(ax, x=True)
    ax.yaxis.set_visible(False)
    save(fig, "range")


def crop_error():
    rows = sorted((e for e in EV["per_crop"] if e["cases"] >= 60), key=lambda e: -e["median_ape"])
    fig, ax = plt.subplots(figsize=(W, 0.235 * len(rows) + 0.3))
    label = lambda e: f"{short(e['crop'])}, {'year-round' if e['season'] == 'Annual' else e['season'].lower()}"
    ax.barh(range(len(rows)), [e["median_ape"] for e in rows], height=0.6, color=GREEN)
    for i, e in enumerate(rows):
        ax.text(e["median_ape"] + 0.5, i, f"{e['median_ape']:.0f}%", va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [label(e) for e in rows], fontsize=9)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    bare(ax)
    save(fig, "crop_error")


def season_records():
    n = Counter(r["season"] for r in RECS)
    order = ["Kharif", "Rabi", "Annual", "Summer"]
    fig, ax = plt.subplots(figsize=(W, 1.5))
    names = [{"Annual": "Year-round"}.get(s, s) for s in order][::-1]
    v = [n[s] for s in order][::-1]
    ax.barh(names, v, height=0.55, color=GREEN)
    for i, x in enumerate(v):
        ax.text(x + 4, i, str(x), va="center")
    bare(ax)
    save(fig, "season_records")


# ---------- maps ----------
def state(ax, value, cmap, lo, hi, text=None, size=7.5, lw=0.8):
    for f in SHAPES:
        d, g = f["properties"]["district"], shape(f["geometry"])
        v = value.get(d)
        c = "#f1f2ee" if v is None else cmap(float(min(1, max(0, (v - lo) / (hi - lo)))))
        for poly in getattr(g, "geoms", [g]):
            ax.fill(*poly.exterior.xy, facecolor=c, edgecolor="white", lw=lw)
        if text and v is not None:
            pt = g.representative_point()
            ax.text(pt.x, pt.y, text(v), ha="center", va="center", fontsize=size, color="white" if sum(c[:3]) < 1.6 else INK)
    ax.set_aspect(1.06)
    ax.axis("off")


def coverage():
    cover = {d: len({r["crop"] for r in RECS if r["district"] == d}) for d in P["districts"]}
    fig, ax = plt.subplots(figsize=(W, 4.4))
    state(ax, cover, RAMP, min(cover.values()), max(cover.values()) + 4, str, 9, 1)
    save(fig, "coverage_map")
    return cover


def then_now():
    fig, axs = plt.subplots(1, 2, figsize=(W, 2.5))
    old = {d: 1 for d in P["soil"]}
    flat = matplotlib.colors.ListedColormap([GREEN])
    state(axs[0], old, flat, 0, 1)
    state(axs[1], {d: 1 for d in P["districts"]}, flat, 0, 1)
    axs[0].set_title("First version: 8 districts, 13 crops", fontsize=10, loc="left", color=INK)
    axs[1].set_title(f"Now: {len(P['districts'])} districts, {len(CROPS)} crops", fontsize=10, loc="left", color=INK)
    save(fig, "then_now")


def yield_maps():
    pairs = [("soybean", "Kharif"), ("cotton", "Kharif"), ("gram", "Rabi"), ("jowar", "Rabi")]
    fig, axs = plt.subplots(2, 2, figsize=(W, 5.0))
    for ax, (c, s) in zip(axs.flat, pairs):
        v = {r["district"]: r["yield"] for r in RECS if r["crop"] == c and r["season"] == s and not r["standing"]}
        state(ax, v, RAMP, min(v.values()), max(v.values()) * 1.12, lambda x, c=c: f"{x / 100:.{1 if c == 'cotton' else 0}f}", 6)
        ax.set_title(f"{short(c)}{' (lint)' if c == 'cotton' else ''}, {s.lower()}", fontsize=10, loc="left", color=INK)
    save(fig, "yield_maps")


def season_signal():
    sat = P["satellite"]
    fig = plt.figure(figsize=(W, 2.9))
    ax = fig.add_axes([0.0, 0.0, 0.52, 0.9])
    v = {d: s["pct"] for d, s in sat.items()}
    state(ax, v, RAMP, min(0, min(v.values())), max(v.values()), lambda x: f"{x:+.0f}", 6.5)
    ax.set_title("Monsoon 2026 against the usual, %", fontsize=10, loc="left", color=INK)
    ax = fig.add_axes([0.59, 0.14, 0.40, 0.72])
    for d, c, ls in (("Latur", GREEN, "-"), ("Solapur", "#7b55a8", "--"), ("Nagpur", "#c07c08", "-.")):
        if d not in sat:
            continue
        h = {**sat[d]["history"], str(sat[d]["year"]): sat[d]["now"]}
        x = range(2016, sat[d]["year"] + 1)  # monsoon 2025 is missing from the archive, so the line breaks there
        ax.plot(x, [h.get(str(i), np.nan) for i in x], color=c, ls=ls, lw=1.8, marker="o", ms=3.5, label=d)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1), columnspacing=1, handlelength=1.8)
    ax.set_title("Greenness (NDVI), 2016 to 2026", fontsize=10, loc="left", color=INK)
    ax.yaxis.grid(True, color=LINE)
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False, bottom=False, labelsize=8)
    save(fig, "season_signal")


# ---------- one farm ----------
FARM_EXAMPLE = [{"year": "2024-25", "quintals": 26.0, "acres": 5.0}, {"year": "2023-24", "quintals": 23.0, "acres": 5.0}, {"year": "2022-23", "quintals": 22.0, "acres": 5.0}]


def farm_steps():
    rec = advisor.crop_detail("Latur", "gram", "Rabi")
    to = lambda kg: kg / 247.105
    rows = [("District figure", rec["yield"], rec["low"], rec["high"])]
    for k in range(4):
        y = farm.my_yield(rec, FARM_EXAMPLE[:k])
        rows.append((["My farm, no harvest entered", "After one harvest", "After two harvests", "After three harvests"][k], y["mid"], y["low"], y["high"]))
    fig, ax = plt.subplots(figsize=(W, 2.5))
    for i, (_, m, lo, hi) in enumerate(rows[::-1]):
        first = i == len(rows) - 1
        ax.plot([to(lo), to(hi)], [i, i], color=MUTED if first else PALE, lw=9 if not first else 5, solid_capstyle="round", zorder=1)
        ax.plot(to(m), i, "o", color=INK if first else GREEN, ms=8, mec="white", mew=1.5, zorder=2)
        ax.text(to(m), i + 0.3, f"{to(m):.1f}", ha="center", fontsize=9)
        ax.text(to(lo) - 0.2, i, f"{to(lo):.1f}", ha="right", va="center", fontsize=8.5, color=MUTED)
        ax.text(to(hi) + 0.2, i, f"{to(hi):.1f}", ha="left", va="center", fontsize=8.5, color=MUTED)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]])
    ax.set_xlim(0, max(to(r[3]) for r in rows) + 1)
    ax.set_ylim(-0.5, len(rows) - 0.3)
    bare(ax)
    save(fig, "farm_steps")
    return rows


def score_parts(district="Latur", season="Rabi", water="limited"):
    crops = advisor.recommend(district, season, water)["crops"][:6]
    names = {"local": "Grown locally (40)", "yield": "Yield (25)", "stable": "Steadiness (20)", "water": "Water fit (15)"}
    cols = [GREEN, "#e0a020", "#7b55a8", "#4d8fc4"]
    fig, ax = plt.subplots(figsize=(W, 2.9))
    for i, c in enumerate(crops[::-1]):
        x = 0
        for (k, _), col in zip(names.items(), cols):
            w = c["parts"][k] * advisor.WEIGHTS[k]
            ax.barh(i, max(0, w - 0.4), left=x, height=0.55, color=col)
            if w >= 4:
                ax.text(x + w / 2, i, f"{w:.0f}", ha="center", va="center", fontsize=8.5, color=INK if col == cols[1] else "white")
            x += w
        ax.text(x + 1, i, f"{c['score']}", va="center", fontweight="bold")
    ax.set_yticks(range(len(crops)), [short(c["crop"]) for c in crops[::-1]])
    ax.set_xlim(0, 103)
    bare(ax)
    ax.legend([Rectangle((0, 0), 1, 1, color=c) for c in cols], names.values(), frameon=False, ncol=4, fontsize=8.5, loc="upper center",
              bbox_to_anchor=(0.45, 0.02), handlelength=1, columnspacing=1.2)
    save(fig, "score_parts")


def water_balance(crop="soybean", place=(18.4, 76.6), year=2023, soil="medium"):
    """The daily water count of the roadmap, played through for one finished season with the weather that came."""
    kept = sorted((ROOT / "data/cache").glob(f"sky_{place[0]}_{place[1]}_*.json"))
    if not kept:
        print("water_balance: no stored weather for this place, keeping the picture")
        return
    sky = json.loads(kept[-1].read_text(encoding="utf8"))
    c, sown = roadmap.Crop(crop, roadmap.usual_days(crop, "Kharif")[0]), date(year, 6, 20)
    days = [sky[(sown + timedelta(i)).isoformat()] for i in range(c.days)]
    used, left, line, full, given = 0.0, [], [], [], {}
    for i, (e, rain) in enumerate(days):
        used, g, _ = roadmap.run(c, soil, i, used, [(e, rain)], True)
        taw, raw = c.store(i, soil)
        if g:
            given[i] = g[i]
        left.append(taw - used), line.append(taw - raw), full.append(taw)
    fig, (a, b) = plt.subplots(2, 1, figsize=(W, 4.0), sharex=True, height_ratios=[3, 1.5], gridspec_kw={"hspace": 0.12})
    x = range(c.days)
    a.fill_between(x, full, color=TINT, lw=0)
    a.fill_between(x, left, color="#8fb7cf", lw=0)
    a.plot(x, line, color=RUST, lw=1.6, ls=(0, (4, 2)))
    for i in given:
        a.annotate("", (i, left[i]), (i, line[i] - 4), arrowprops=dict(arrowstyle="-|>", color=DEEP, lw=1.6, shrinkA=0, shrinkB=0))
        a.text(i, line[i] - 8, f"watering\n{given[i]:.0f} mm", ha="center", va="top", fontsize=8.5, color=INK)
    a.text(2, full[-1] * 0.95, "Room for water grows with the roots", fontsize=8.5, color=MUTED)
    a.text(c.days * 0.22, line[0] * 0.5, "Water in the soil", fontsize=9, color=INK, ha="center")
    a.text(c.days - 1, line[-1] - 3, "too dry below\nthis line", fontsize=8.5, color=RUST, ha="right", va="top")
    a.set_ylabel("mm of water", fontsize=8.5)
    a.set_ylim(0, full[-1] * 1.04)
    b.bar(x, [r for _, r in days], width=0.9, color="#3f7fa3")
    b.set_ylabel("rain, mm a day", fontsize=8.5)
    b.set_xlabel("Days after sowing", fontsize=8.5)
    b.set_xlim(0, c.days)
    for ax in (a, b):
        ax.tick_params(left=False, bottom=False, labelsize=8.5)
        ax.yaxis.grid(True, color=LINE, lw=0.6)
        ax.set_axisbelow(True)
    save(fig, "water_balance")
    print("water_balance", {"rain": sum(r for _, r in days), "given": given, "days": c.days})


def report_pages():
    """Pages of the two sample reports."""
    import fitz
    for lang, pages in (("English", (0, 3, 7)), ("Marathi", (0, 1, 5))):
        d = fitz.open(ROOT / f"docs/Sample_Farm_Report_{lang}.pdf")
        fig, axes = plt.subplots(1, len(pages), figsize=(W, W / len(pages) * 1.43))
        for ax, i in zip(axes, pages):
            p = d[i].get_pixmap(dpi=130)
            ax.imshow(np.frombuffer(p.samples, np.uint8).reshape(p.height, p.width, p.n))
            ax.set_xticks([]), ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(True), s.set_color("#b9c4bb")
        fig.subplots_adjust(0, 0, 1, 1, wspace=0.04)
        fig.savefig(FIG / f"report_{lang.lower()}.png", dpi=260, bbox_inches="tight", facecolor="white", pad_inches=0.04)
        plt.close(fig)


def sowing():
    rows = [c for c in farm.guide()["calendar"] if c.get("window")]
    seen, keep = set(), []
    for c in rows:
        k = (c["crop"], c["season"], c.get("water"))
        if k not in seen:
            seen.add(k)
            keep.append(c)
    day = lambda md: date(2026, int(md[:2]), int(md[3:])).timetuple().tm_yday
    keep.sort(key=lambda c: day(c["window"][0]), reverse=True)
    fig, ax = plt.subplots(figsize=(W, 0.25 * len(keep) + 0.5))
    col = {"Kharif": GREEN, "Rabi": "#e0a020", "Summer": RUST, "Annual": "#7b55a8"}
    for i, c in enumerate(keep):
        a, b = day(c["window"][0]), day(c["window"][1])
        if b < a:
            b += 365
        ax.barh(i, b - a + 1, left=a, height=0.5, color=col[c["season"]])
        txt = " to ".join(f"{int(w[3:])} {MONTHS[int(w[:2]) - 1]}" for w in c["window"])
        ax.text(b + 4, i, txt, va="center", fontsize=8.5, color=MUTED)
    ax.set_yticks(range(len(keep)), [short(c["crop"]) + {"rainfed": ", rain only", "irrigated": ", irrigated"}.get(c.get("water"), "") for c in keep], fontsize=9)
    starts = [date(2026, m, 1).timetuple().tm_yday for m in range(1, 13)]
    ax.set_xticks(starts, MONTHS, fontsize=8.5, ha="left")
    ax.set_xlim(0, 400)
    ax.xaxis.grid(True, color=LINE)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False, bottom=False)
    used = [s for s in col if any(c["season"] == s for c in keep)]
    ax.legend([Rectangle((0, 0), 1, 1, color=col[s]) for s in used], [{"Annual": "Year-round"}.get(s, s) for s in used], frameon=False, ncol=4, fontsize=8.5,
              loc="upper center", bbox_to_anchor=(0.5, -0.07), handlelength=1)
    save(fig, "sowing")
    return len(keep)


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


# ---------- leaf scan ----------
def leaf_results():
    fig, axs = plt.subplots(1, 2, figsize=(W, 2.7), gridspec_kw={"wspace": 0.75})
    for ax, crop in zip(axs, ("Sugarcane", "Cotton")):
        by = sorted(LEAF["crops"][crop]["by_condition"].items(), key=lambda x: x[1]["right"] / x[1]["photos"])
        for i, (k, v) in enumerate(by):
            s = 100 * v["right"] / v["photos"]
            ax.barh(i, s, height=0.55, color=RUST if s < 60 else GREEN)
            ax.text(s + 2, i, f"{v['right']} of {v['photos']}", va="center", fontsize=8.5)
        ax.set_yticks(range(len(by)), [k for k, _ in by], fontsize=9)
        ax.set_xlim(0, 135)
        t = LEAF["crops"][crop]
        ax.set_title(f"{crop}: {t['right_condition']} of {t['photos']} right", fontsize=10, loc="left", color=INK)
        bare(ax)
    save(fig, "leaf_results")


def leaf_samples():
    folder = ROOT / "leaf_photos"
    if not (folder / "split.csv").exists():
        return
    import pandas as pd
    from PIL import Image

    d = pd.read_csv(folder / "split.csv")
    for crop, cols in (("sugarcane", 5), ("cotton", 4)):
        t = d[(d.crop == crop) & (d.part == "test")]
        labels = sorted(t.label.unique(), key=lambda x: (x != "Healthy", x))
        rows = -(-len(labels) // cols)
        fig, axs = plt.subplots(rows, cols, figsize=(W, rows * (W / cols + 0.25)))
        for ax in np.ravel(axs):
            ax.axis("off")
        for ax, l in zip(np.ravel(axs), labels):
            im = Image.open(folder / t[t.label == l].file.iloc[4]).convert("RGB")
            s = min(im.size)
            im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)).resize((340, 340))
            ax.imshow(im)
            ax.set_title(l, fontsize=9, loc="left", color=INK, pad=3)
        fig.subplots_adjust(wspace=0.05, hspace=0.16)
        save(fig, f"leaf_samples_{crop}")


# ---------- satellite ----------
def field_check():
    w, p = CHECK["weak"], CHECK["pale"]
    fig, axs = plt.subplots(1, 2, figsize=(W, 1.7), gridspec_kw={"wspace": 0.45})
    for ax, t, a, b, names in ((axs[0], "Weak again in later seasons", w["weak_again_pct"], w["any_patch_pct"], ("Marked patch", "Any patch")),
                               (axs[1], "Pale again in the next picture", p["pale_again_pct"], p["any_patch_pct"], ("Marked patch", "Any patch"))):
        ax.barh([1, 0], [a, b], height=0.55, color=[GREEN, PALE])
        for y, v, nm in ((1, a, names[0]), (0, b, names[1])):
            ax.text(v + 2, y, f"{v}%", va="center", fontweight="bold")
        ax.set_yticks([1, 0], names, fontsize=9)
        ax.set_xlim(0, 85)
        ax.set_title(t, fontsize=10, loc="left", color=INK)
        bare(ax)
    save(fig, "field_check")


JALNA = [[19.94867, 75.7993], [19.94866, 75.80121], [19.94703, 75.8012], [19.94704, 75.79929]]


def satellite_seasons():
    """The same farmland near Jalna in eight seasons, and the share of seasons in which each patch was weak."""
    path = ROOT / "field_images" / "years_jalna.pkl"
    if not path.exists():
        return
    import warnings

    from pipeline.check_field import bands
    from rasterio.warp import transform

    from backend.services.field_deep import ratio, season_of

    got, pics = pickle.load(path.open("rb")), defaultdict(list)
    crs, x0, y0 = got[0]["key"]
    for r in got:
        b, ok = bands(r, r["date"])
        key = season_of(date.fromisoformat(r["date"]))
        if key:
            pics[key].append(np.where(ok, ratio(b["B08"], b["B04"]), np.nan))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        pics = {k: np.nanmedian(np.array(v), 0) for k, v in pics.items()}
    size = got[0]["B04"].shape[0]
    xy = list(zip(*transform("EPSG:4326", crs, [c[1] for c in JALNA], [c[0] for c in JALNA])))
    px = [((x - x0) / 20 - 0.5, size - (y - y0) / 20 - 0.5) for x, y in xy]
    keys = [k for k in sorted(pics) if k[1] == "monsoon"][:9][-8:]
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("v", ["#a8793f", "#e9dcae", "#8cc07a", "#1d7a3f", "#083d1f"])
    fig, axs = plt.subplots(2, 4, figsize=(W, 3.75))
    for ax, k in zip(axs.flat, keys):
        im = ax.imshow(pics[k], cmap=cmap, vmin=0.1, vmax=0.85, interpolation="nearest")
        ax.plot(*zip(*px, px[0]), color="white", lw=2.6)
        ax.plot(*zip(*px, px[0]), color="#111", lw=1.1)
        ax.set_title(f"Oct to Nov {k[0]}", fontsize=8.5, loc="left", color=INK, pad=3)
        ax.axis("off")
    fig.subplots_adjust(wspace=0.05, hspace=0.14, bottom=0.12)
    cb = fig.colorbar(im, cax=fig.add_axes([0.3, 0.06, 0.4, 0.022]), orientation="horizontal")
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=8, length=0)
    cb.ax.set_title("NDVI: bare soil to dense crop", fontsize=8, color=MUTED, pad=2)
    save(fig, "satellite_seasons")
    # the same farm, close up
    cx, cy = (int(np.mean([p[i] for p in px])) for i in (0, 1))
    s = np.s_[cy - 9:cy + 10, cx - 9:cx + 10]
    seen = [k for k in sorted(pics)]
    fig, axs = plt.subplots(3, 6, figsize=(W, 3.6))
    for ax in axs.flat:
        ax.axis("off")
    for ax, k in zip(axs.flat, seen[-18:]):
        ax.imshow(pics[k][s], cmap=cmap, vmin=0.1, vmax=0.85, interpolation="nearest")
        q = [(a - cx + 9, b - cy + 9) for a, b in px]
        ax.plot(*zip(*q, q[0]), color="white", lw=2.4)
        ax.plot(*zip(*q, q[0]), color="#111", lw=1)
        ax.set_title(f"{'Monsoon' if k[1] == 'monsoon' else 'Winter'} {k[0]}", fontsize=7.5, loc="left", color=INK, pad=2)
    fig.subplots_adjust(wspace=0.05, hspace=0.2)
    save(fig, "satellite_field")
    return len(seen)


# ---------- diagrams ----------
def box(ax, x, y, w, h, title, text="", fill=TINT, ink=INK, size=9, edge=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.9", facecolor=fill, edgecolor=edge or fill, lw=1))
    if text:
        top = y + h / 2 + (3.4 + 2.25 * (text.count(chr(10)) + 1)) / 2  # title and text together sit in the middle
        ax.text(x + w / 2, top, title, ha="center", va="top", fontsize=size, fontweight="bold", color=ink)
        ax.text(x + w / 2, top - 3.4, text, ha="center", va="top", fontsize=size - 1.2, color=ink, linespacing=1.3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=size, fontweight="bold", color=ink, linespacing=1.25)


def arrow(ax, a, b, both=False, text=None, dx=0, dy=1.2):
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=MUTED, lw=1.3, shrinkA=2, shrinkB=2, mutation_scale=10))
    if text:
        ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, text, ha="center", fontsize=7.8, color=MUTED)


def canvas(h):
    fig, ax = plt.subplots(figsize=(W, W * h / 100))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, h)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


def architecture():
    fig, ax = canvas(80)
    box(ax, 2, 64, 96, 14, "Farmer's phone or laptop", "React website in English, Hindi and Marathi. Installs like an app.\nMy farm answers are saved here, in the browser.", GREEN, "white", 10)
    arrow(ax, (50, 64), (50, 59.5), True)
    box(ax, 2, 25, 96, 34, "", "", "#f3f6f1", edge=LINE)
    ax.text(50, 56.8, "One Python server (FastAPI)", ha="center", va="top", fontsize=10, fontweight="bold")
    for i, (a, b) in enumerate((("My district", "ranking\nand records"), ("My farm", "season plan,\nmoney, risk, PDF"), ("Land and field", "satellite, slope,\npast seasons"), ("Leaf scan", "two image\nmodels"), ("News", "fetch and\nsummarise"), ("Helper", "voice and\ntext answers"))):
        box(ax, 4 + i * 15.5, 40, 14.5, 13, a, b, "white", edge=PALE, size=8.8)
    box(ax, 4, 27, 92, 10, "Files on the server", "790 district records   ·  prices, doses, dates  ·  crop stages and water  ·  crop pairs  ·  costs  ·  plans for bad seasons  ·  schemes", TINT, size=8.5)
    arrow(ax, (50, 25), (50, 20.5), True, "only when needed", 13, -0.6)
    for i, (a, b) in enumerate((("Open-Meteo", "weather, rain,\nevaporation"), ("Planetary\nComputer", ""), ("Esri", "map pictures"), ("Mahasamvad", "state press\nreleases"), ("Google Gemini", "wording\nand voice"))):
        box(ax, 2 + i * 19.5, 6, 18, 14, a if b else "Planetary Computer", b or "satellite, height,\nland and water", SUN, INK, 8.8)
    ax.text(50, 2, "If an outside service fails, district records, harvest, income, fertiliser and job dates still work.", ha="center", fontsize=8.5, color=MUTED)
    save(fig, "architecture")


def pipeline():
    fig, ax = canvas(47)
    steps = [("1. Download", "Official tables,\nsaved unchanged\nwith date and\nchecksum"), ("2. Clean", "One name for each\ndistrict and crop,\none unit, mark\nodd values"),
             ("3. Test", "Six ways to\nestimate, on 7,989\npast harvests not\nseen before"), ("4. Build", "790 records of\ndistrict, crop and\nseason in one\nfile"), ("5. Check", "Automated tests\nrun on the file\nand on every\npage's answer")]
    for i, (a, b) in enumerate(steps):
        x = 1 + i * 20
        box(ax, x, 22, 17.5, 23, a, b, GREEN if i == 3 else TINT, "white" if i == 3 else INK, 9.2)
        if i < 4:
            arrow(ax, (x + 17.4, 33), (x + 20.2, 33))
    box(ax, 1, 3, 37.5, 14, "Typed by hand, with a source each", "Prices, doses, dates, crop stages,\ncrop pairs, schemes", "#fdf0cf", size=8.8)
    box(ax, 41, 3, 57.5, 14, "Website", "Reads the built file and the hand-typed guide. It never\nreads a raw table, so the same figure shows everywhere.", DEEP, "white", 8.8)
    arrow(ax, (38.5, 10), (41, 10))
    arrow(ax, (69.7, 22), (69.7, 17))
    save(fig, "pipeline")


def journey():
    fig, ax = canvas(38)
    for i, (a, b, c) in enumerate((("Before sowing", "Which crop suits my\ndistrict and my land?\n\nMy district, about this\nland, one crop or two", TINT), ("At sowing", "What has to be done\nin which week?\n\nSeason roadmap,\nwater and fertiliser", TINT),
                                   ("While it grows", "What to do this week?\nWhere is it weak?\n\nWeekly check, weather,\nfield view, leaf scan", TINT), ("At harvest", "What may I earn, and\nif it goes wrong?\n\nIncome, target, bad\nseasons, PDF report", TINT))):
        box(ax, 1 + i * 25, 13, 22.5, 23, a, b, c, INK, 9.5)
        if i < 3:
            arrow(ax, (23.4 + i * 25, 25), (26.2 + i * 25, 25))
    box(ax, 1, 2, 97.5, 8, "At any time: ask by voice or text, read schemes and state farm news", fill=SUN, size=9.5)
    save(fig, "journey")


def helper_flow():
    fig, ax = canvas(46)
    top = [("Question", "spoken or typed, in\nthe chosen language"), ("Gemini", "decides what to\nlook up"), ("Site's records", "crops, doses, prices,\nweather, news"), ("Draft answer", "2 to 5 short\nsentences")]
    for i, (a, b) in enumerate(top):
        box(ax, 1 + i * 25, 30, 22.5, 13, a, b, SUN if i == 1 else TINT, size=9.2)
        if i < 3:
            arrow(ax, (23.4 + i * 25, 36.5), (26.2 + i * 25, 36.5), both=i == 1)
    arrow(ax, (87, 30), (87, 24))
    box(ax, 51, 10, 47.5, 14, "Check before the farmer sees it", "Is every amount in the records or the question?\nIs the script clean?", GREEN, "white", 9.2)
    arrow(ax, (51, 17), (47.5, 17), text="yes", dy=1.5)
    box(ax, 26, 10, 21.5, 14, "Shown and\nread aloud", fill=TINT, size=9.2)
    arrow(ax, (75, 10), (75, 6.4), text="no", dx=3, dy=-0.5)
    ax.text(75, 3, "Thrown away and tried again. If it still fails,\nthe farmer gets a plain message.", ha="center", va="center", fontsize=8.5, color=MUTED)
    save(fig, "helper_flow")


def timeline():
    fig, ax = canvas(24)
    ax.set_ylim(8, 32)
    pts = [("4 Oct", "First crop\nranking code"), ("2 Dec", "First full\nversion:\n8 districts"), ("3 Dec", "Rebuilt on\nofficial data,\n34 districts,\nMy farm"), ("3 Dec", "Field by\nlatitude and\nlongitude"), ("3 Dec", "Mandi price,\ncompare\ncrops"), ("3 Dec", "Cotton and\nsugarcane\nleaf scan"), ("4 Dec", "Field history,\nnews, voice,\nnew design"), ("4 Dec", "Season plan,\ntwo crops,\nmoney, risk,\nPDF report")]
    ax.plot([4, 96], [24, 24], color=PALE, lw=3, zorder=1)
    for i, (d, t) in enumerate(pts):
        x = 6 + i * 12.5
        ax.plot(x, 24, "o", ms=13, color=SUN if i == 2 else GREEN, mec="white", mew=2, zorder=2)
        ax.text(x, 28.2, d, ha="center", fontsize=9, fontweight="bold")
        ax.text(x, 20, t, ha="center", va="top", fontsize=8, linespacing=1.3)
    save(fig, "timeline")


def leaf_flow():
    fig, ax = canvas(30)
    box(ax, 1, 9, 19, 14, "Leaf photo", "and the crop\nthe farmer picks", TINT, size=9.2)
    arrow(ax, (20, 19), (26, 23))
    arrow(ax, (20, 13), (26, 8))
    box(ax, 26, 17, 33, 12, "Cotton or sugarcane", "EfficientNet-B0, 13 classes,\none of them \"another plant\"", GREEN, "white", 9)
    box(ax, 26, 1, 33, 12, "Five older crops, or not sure", "MobileNetV2, 18 classes", TINT, size=9)
    arrow(ax, (59, 23), (65, 18.5))
    arrow(ax, (59, 8), (65, 13))
    box(ax, 65, 5, 34, 22, "What the farmer sees", "Looks healthy, looks sick, or\nnot sure. Up to three likely causes\nand advice with its source.\nAlways: ask the KVK or officer\nbefore spraying.", "#fdf0cf", size=9.2)
    save(fig, "leaf_flow")


def make_all() -> dict:
    FIG.mkdir(parents=True, exist_ok=True)
    out = {"cover": coverage(), "farm_steps": farm_steps(), "sowing": sowing(), "sat_seasons": satellite_seasons()}
    for f in (methods, range_by_year, crop_error, season_records, then_now, yield_maps, season_signal, score_parts, leaf_results, leaf_samples,
              field_check, water_balance, report_pages, architecture, pipeline, journey, helper_flow, timeline, leaf_flow):
        f()
    return out


if __name__ == "__main__":
    print(make_all())
