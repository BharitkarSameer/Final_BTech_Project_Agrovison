"""What the farmer reports while the crop grows, turned into facts for the roadmap and into advice.

Every rule is plain: an answer corrects the water balance, moves the flowering stage, or picks a sentence of advice."""
from __future__ import annotations

from copy import copy
from datetime import date

FRESH = 7  # days for which a weekly check still describes the field
OLD_IMAGE = 12  # days after which a satellite reading is not set against this week's answers
WET = 50  # mm in a week that can leave a field too wet
# Days after its date during which a job is still worth doing. Our own judgement, said so on the page.
STILL = {"feed": 14, "feed_total": 14, "weed": 14, "thin": 7, "stand": 7, "scout": 7}
STAGE_STEPS = {"flowering", "podfill", "boll"}


class Reports:
    """The answers that belong to this crop: from its sowing day until today, counted in days after sowing."""

    def __init__(self, f: dict, sowing: date, today: date):
        mine = lambda d: sowing <= d <= today
        day = lambda d: (d - sowing).days
        self.day = day(today)
        told = [(w["date"], w["light"]) for w in f.get("waterings") or []]
        if f.get("last_water"):
            told.append((f["last_water"], False))
        self.told = {day(d): light for d, light in told if mine(d)}
        self.checks = [{**c, "day": day(c["date"])} for c in sorted(f.get("checks") or [], key=lambda c: c["date"]) if mine(c["date"])]
        self.dry = [max(c["day"] - 7, 0) for c in self.checks if c["watered"] is False]
        self.rain = [(c["day"], c["rain"]) for c in self.checks if c["rain"] is not None]
        self.flowered = day(f["flowered"]) if f.get("flowered") and mine(f["flowered"]) else None
        self.not_yet = max((c["day"] for c in self.checks if c["flowering"] is False), default=None)
        self.latest = self.checks[-1] if self.checks and self.day - self.checks[-1]["day"] <= FRESH else None

    @property
    def known(self) -> int | None:
        """From this day only the waterings the farmer named count. Before it, watering on time is assumed."""
        return min([*self.told, *self.dry], default=None)

    @property
    def wilted(self) -> bool:
        """Wilting seen, and no watering since."""
        return bool(self.latest) and self.latest["look"] == "wilted" and not any(d >= self.latest["day"] for d in self.told)

    def without(self, *parts: str) -> Reports:
        """The same answers with some left out, to see what each one changed."""
        out = copy(self)
        for p in parts:
            setattr(out, p, {} if p == "told" else [])
        return out

    def rained(self, days: list[tuple[float, float]]) -> list[tuple[float, float]]:
        """The weather with the farmer's own rain. Each figure is the total of the seven days before that check."""
        out = list(days)
        for end, mm in self.rain:
            span = range(max(end - 7, 0), min(end, len(out)))
            had = sum(out[i][1] for i in span)
            for i in span:
                out[i] = (out[i][0], out[i][1] * mm / had if had else mm if i == span[-1] else 0.0)
        return out


def asks_flowering(steps: list[dict]) -> bool:
    """Only where the official schedule ties a job to flowering or what follows it."""
    return any(s["stage"] in STAGE_STEPS for s in steps)


def flowering(rep: Reports, ends: list[int]) -> tuple[int | None, str | None]:
    """Where the peak stage really starts, and what to call the change. A date far outside the crop's stages is not used."""
    a, b, c, _ = ends
    if rep.flowered is not None:
        if not a <= rep.flowered < c:
            return None, "flowerOdd"
        if abs(rep.flowered - b) < 3:
            return None, None
        return rep.flowered, "flowerEarly" if rep.flowered < b else "flowerLate"
    if rep.not_yet is not None and rep.not_yet >= b:
        return min(rep.not_yet + 1, c - 1), "flowerWait"
    return None, None


def job_state(kind: str, to: int, peak: int, day: int) -> str | None:
    """late: its date has passed and it is still worth doing. A crop that covers the ground shades out new weeds."""
    if kind in STILL and to + 2 < day <= to + STILL[kind] and not (kind == "weed" and day > peak + 7):
        return "late"
    return None


def findings(rep: Reports, jobs: list[dict], now: dict | None, rain_week: float | None, seen: dict | None, stage: str, scan: bool) -> list[dict]:
    """Advice from the latest check, the records and the satellite. Each entry is a key for the page with its figures."""
    out = []
    c = rep.latest
    say = lambda key, **more: out.append({"key": key, **more})
    due = next((j for j in jobs if j["kind"] == "feed" and j["state"] in ("late", "missed", "now")), None)
    if c:
        if c["look"] == "wilted":
            if now is None:
                say("wiltAsk")
            elif any(d >= c["day"] for d in rep.told):
                say("wiltWatered")
            else:
                say("wiltDry" if now["state"] != "fine" else "wiltWet", mm=now["used"])
        if c["look"] == "yellow":
            if rain_week is not None and rain_week >= WET:
                say("yellowWet", mm=round(rain_week))
            if due:
                say("yellowFeed", n=due["round"])
            if stage == "ripening":
                say("yellowRipe")
            else:
                say("yellowScan" if scan else "yellowAsk")
        if c["look"] == "patchy":
            say("patchMap", pct=seen["weak_pct"]) if seen and seen["weak_pct"] >= 5 else say("patchWalk")
        if c["pests"] == "many":
            say("pestsMany")
        elif c["pests"] == "few":
            say("pestsScan" if scan else "pestsFew")
    if seen:
        fresh = (rep.day - seen["day"]) <= OLD_IMAGE
        if seen["bare"] and stage in ("growth", "peak"):
            say("satBare", date=seen["date"].isoformat())
        elif fresh and not seen["bare"] and seen["kind"] == "weaker" and c and c["look"] == "good":
            say("satDiffers", date=seen["date"].isoformat())
        elif fresh and not seen["bare"] and seen["kind"] != "weaker" and c and c["look"] in ("yellow", "patchy", "wilted"):
            say("satEarly", date=seen["date"].isoformat())
    if c and c["look"] == "good" and c["pests"] == "none" and not out:
        say("good")
    return out
