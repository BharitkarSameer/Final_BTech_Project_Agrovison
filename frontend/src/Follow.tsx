import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { farmField, type Change, type Check, type Road, type Seen } from "./api";
import { LEAF_CROPS, read, useDates, type CropNotes } from "./farmText";
import { useUnits } from "./units";

type Props = {
  road: Road;
  notes: CropNotes;
  today: string;
  corners: [number, number][];
  seen: Seen | null;
  onNote: (next: Partial<CropNotes>) => void;
  onSeen: (s: Seen) => void;
};

const LOOKS = ["good", "yellow", "wilted", "patchy"] as const;
const PESTS = ["none", "few", "many"] as const;

export default function Follow(p: Props) {
  const { t } = useTranslation();
  const d = useDates();
  const { road, notes } = p;
  const f = road.follow!;
  const [asking, setAsking] = useState(false);
  const week = road.weeks.find((w) => w.state === "now");
  const ago = f.last_check ? Math.round((Date.parse(p.today) - Date.parse(f.last_check)) / 86400000) : null;
  const changes = f.changes.filter((c) => !(c.key === "wilted" && c.same));
  const waterings = notes.waterings.filter((w) => w.date >= road.sowing && w.date <= p.today);
  const checks = notes.checks.filter((c) => c.date >= road.sowing && c.date <= p.today);

  function save(c: Check, watering: { date: string; light: boolean } | null, flowered: string) {
    p.onNote({
      checks: [...notes.checks.filter((x) => x.date !== c.date), c],
      ...(watering && { waterings: [...notes.waterings.filter((x) => x.date !== watering.date), watering] }),
      ...(flowered && { flowered }),
    });
    setAsking(false);
  }

  return (
    <section className="panel follow" id="farm-follow">
      <h2>{t("farm.parts.follow")}</h2>
      <p>
        <strong>{t("follow.week", { n: week?.n, of: road.weeks.length })}</strong> {f.due > 0 && t("follow.jobs", { n: f.done, of: f.due })}
      </p>
      {f.due > 0 && <progress value={f.done} max={f.due} aria-label={t("follow.jobs", { n: f.done, of: f.due })} />}

      {asking ? (
        <CheckForm road={road} today={p.today} askFlower={f.asks_flowering && !notes.flowered} onSave={save} onCancel={() => setAsking(false)} />
      ) : (
        <div className="follow-ask">
          <p>{ago === null ? t("follow.first") : ago >= 7 ? t("follow.due", { date: d.day(f.last_check!) }) : t("follow.last", { date: d.day(f.last_check!) })}</p>
          <button type="button" className={ago === null || ago >= 7 ? "btn" : "btn btn-ghost"} onClick={() => setAsking(true)}>
            {t(ago !== null && ago < 7 ? "follow.again" : "follow.start")}
          </button>
        </div>
      )}

      {f.findings.length > 0 && (
        <>
          <h3>{t("follow.findingsTitle")}</h3>
          <ul className="jobs">
            {f.findings.map((x) => (
              <li key={x.key} className={["good", "wiltWatered", "satEarly"].includes(x.key) ? "" : "warn"}>
                {t(`follow.find.${x.key === "wiltDry" && !road.irrigated ? "wiltDryRain" : x.key}`, { ...x, date: x.date ? d.day(x.date) : "" })}
                {x.key.endsWith("Scan") && <> <Link to={`/health?crop=${encodeURIComponent(LEAF_CROPS[road.crop])}`}>{t("home.leafLink")}</Link></>}
              </li>
            ))}
          </ul>
        </>
      )}

      {changes.length > 0 && (
        <>
          <h3>{t("follow.changesTitle")}</h3>
          <ul className="changes">{changes.map((c) => <ChangeLine key={c.key} c={c} irrigated={road.irrigated} />)}</ul>
        </>
      )}

      <Space {...p} />

      {waterings.length + checks.length > 0 && (
        <details>
          <summary>{t("follow.log")}</summary>
          <ul className="log">
            {[...waterings].sort((a, b) => b.date.localeCompare(a.date)).map((w) => (
              <li key={`w${w.date}`}>
                <span>{d.day(w.date)}</span>
                <span>{t(w.light ? "follow.logLight" : "follow.logWater")}</span>
                <button type="button" className="text-btn" onClick={() => p.onNote({ waterings: notes.waterings.filter((x) => x !== w) })}>{t("follow.remove")}</button>
              </li>
            ))}
            {[...checks].sort((a, b) => b.date.localeCompare(a.date)).map((c) => (
              <li key={`c${c.date}`}>
                <span>{d.day(c.date)}</span>
                <span>
                  {t("follow.logCheck", { look: t(`follow.look.${c.look}`), pests: t(`follow.pests.${c.pests}`) })}
                  {c.rain !== null && ` ${t("follow.logRain", { mm: c.rain })}`}
                </span>
                <button type="button" className="text-btn" onClick={() => p.onNote({ checks: notes.checks.filter((x) => x !== c) })}>{t("follow.remove")}</button>
              </li>
            ))}
            {notes.flowered && (
              <li>
                <span>{d.day(notes.flowered)}</span>
                <span>{t("follow.logFlower")}</span>
                <button type="button" className="text-btn" onClick={() => p.onNote({ flowered: "" })}>{t("follow.remove")}</button>
              </li>
            )}
          </ul>
        </details>
      )}
      <p className="muted small">{t("follow.note")}</p>
    </section>
  );
}

function ChangeLine({ c, irrigated }: { c: Change; irrigated: boolean }) {
  const { t } = useTranslation();
  const d = useDates();
  const { num } = useUnits();
  const next = (s: string | null) => (s ? d.day(s) : t("follow.none"));
  return (
    <li>
      <strong>{t(`follow.change.${c.key}`)}</strong>
      {c.was && c.now && (
        <span>
          {c.same && t("follow.same")}
          {c.was.used !== c.now.used && t("follow.missing", { a: num(c.was.used), b: num(c.now.used) })}{" "}
          {irrigated && c.was.next !== c.now.next && t("follow.next", { a: next(c.was.next), b: next(c.now.next) })}
        </span>
      )}
    </li>
  );
}

/** The satellite reading of the marked field, next to what the farmer sees. */
function Space({ corners, seen, onSeen }: Props) {
  const { t } = useTranslation();
  const d = useDates();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function look() {
    setBusy(true);
    setFailed(false);
    try {
      const r = await farmField(corners);
      onSeen({ date: r.latest.date, class: r.latest.class, bare: r.bare, weak_pct: r.weak_pct });
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space">
      <h3>{t("follow.space.title")}</h3>
      {corners.length < 3 ? (
        <p className="muted">{t("follow.space.noField")} <a href="#farm-field">{t("follow.space.mark")}</a></p>
      ) : (
        <>
          {seen && (
            <p>
              {t("follow.space.on", { date: d.full(seen.date) })} <strong>{t(seen.bare ? "fieldMap.bare" : `fieldMap.class.${seen.class}`)}</strong>{" "}
              {!seen.bare && seen.weak_pct >= 5 && t("fieldMap.weak", { pct: seen.weak_pct })}
            </p>
          )}
          <button type="button" className="btn btn-ghost" disabled={busy} onClick={look}>{t(busy ? "fieldMap.busy" : seen ? "follow.space.again" : "follow.space.look")}</button>
          {busy && <p className="muted small" role="status">{t("fieldMap.wait")}</p>}
          {failed && <p className="error" role="alert">{t("fieldMap.errors.failed")}</p>}
        </>
      )}
      <p className="muted small">{t("follow.space.note")}</p>
    </div>
  );
}

function CheckForm(p: {
  road: Road;
  today: string;
  askFlower: boolean;
  onSave: (c: Check, watering: { date: string; light: boolean } | null, flowered: string) => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const { road, today } = p;
  const weekAgo = new Date(Date.parse(today) - 7 * 86400000).toISOString().slice(0, 10);
  const from = weekAgo > road.sowing ? weekAgo : road.sowing;
  const [watered, setWatered] = useState("");
  const [date, setDate] = useState(today);
  const [amount, setAmount] = useState("full");
  const [rain, setRain] = useState("unsure");
  const [mm, setMm] = useState("");
  const [look, setLook] = useState("");
  const [pests, setPests] = useState("");
  const [flower, setFlower] = useState("");
  const [flowerDate, setFlowerDate] = useState(today);
  const [tried, setTried] = useState(false);

  const mmValue = read(mm, 0.5, 700);
  const dateBad = watered === "yes" && !(date >= from && date <= today);
  const mmBad = rain === "some" && (mmValue === null || Number.isNaN(mmValue));
  const flowerBad = flower === "yes" && !(flowerDate >= road.sowing && flowerDate <= today);
  const missing = (!road.ponded && !watered) || !look || !pests;

  function save() {
    setTried(true);
    if (missing || dateBad || mmBad || flowerBad) return;
    p.onSave(
      {
        date: today,
        watered: watered ? watered === "yes" : null,
        rain: rain === "none" ? 0 : rain === "some" ? mmValue : null,
        look: look as Check["look"],
        pests: pests as Check["pests"],
        flowering: flower === "no" ? false : null,
      },
      watered === "yes" ? { date, light: amount === "light" } : null,
      flower === "yes" ? flowerDate : ""
    );
  }

  return (
    <div className="check-form">
      {!road.ponded && (
        <>
          <Ask name="watered" legend={t("follow.q.water")} options={["no", "yes"]} text="follow.yesNo" value={watered} onPick={setWatered}>
            {watered === "yes" && (
              <div className="two">
                <div className="field">
                  <label htmlFor="check-water">{t("follow.q.waterDate")}</label>
                  <input id="check-water" type="date" value={date} min={from} max={today} aria-invalid={dateBad} onChange={(e) => setDate(e.target.value)} />
                  {dateBad && <p className="error small">{t("follow.q.dateBad")}</p>}
                </div>
                <Ask name="amount" legend={t("follow.q.amount")} options={["full", "light"]} text="follow.amount" value={amount} onPick={setAmount} />
              </div>
            )}
          </Ask>
          <Ask name="rain" legend={t("follow.q.rain")} options={["unsure", "none", "some"]} text="follow.rain" value={rain} onPick={setRain}>
            {rain === "some" && (
              <div className="field narrow">
                <label htmlFor="check-rain">{t("follow.q.mm")}</label>
                <input id="check-rain" inputMode="decimal" autoComplete="off" value={mm} aria-invalid={tried && mmBad} onChange={(e) => setMm(e.target.value)} />
                <p className={tried && mmBad ? "error small" : "muted small"}>{t(tried && mmBad ? "follow.q.mmBad" : "follow.q.mmHint")}</p>
              </div>
            )}
          </Ask>
        </>
      )}
      <Ask name="look" legend={t("follow.q.look")} options={LOOKS} text="follow.look" value={look} onPick={setLook} />
      <Ask name="pests" legend={t("follow.q.pests")} options={PESTS} text="follow.pests" value={pests} onPick={setPests} />
      {p.askFlower && (
        <Ask name="flower" legend={t("follow.q.flower")} options={["no", "yes"]} text="follow.flower" value={flower} onPick={setFlower}>
          {flower === "yes" && (
            <div className="field narrow">
              <label htmlFor="check-flower">{t("follow.q.flowerDate")}</label>
              <input id="check-flower" type="date" value={flowerDate} min={road.sowing} max={today} aria-invalid={flowerBad} onChange={(e) => setFlowerDate(e.target.value)} />
              {flowerBad && <p className="error small">{t("follow.q.flowerBad")}</p>}
            </div>
          )}
        </Ask>
      )}
      {tried && missing && <p className="error" role="alert">{t("follow.q.missing")}</p>}
      <div className="action-row">
        <button type="button" className="btn" onClick={save}>{t("follow.save")}</button>
        <button type="button" className="btn btn-ghost" onClick={p.onCancel}>{t("follow.cancel")}</button>
      </div>
    </div>
  );
}

function Ask(p: { name: string; legend: string; options: readonly string[]; text: string; value: string; onPick: (v: string) => void; children?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <>
      <fieldset className="choice">
        <legend>{p.legend}</legend>
        <div>
          {p.options.map((o) => (
            <label key={o} className={o === p.value ? "on" : ""}>
              <input type="radio" name={`check-${p.name}`} value={o} checked={o === p.value} onChange={() => p.onPick(o)} />
              <strong>{t(`${p.text}.${o}`)}</strong>
            </label>
          ))}
        </div>
      </fieldset>
      {p.children}
    </>
  );
}
