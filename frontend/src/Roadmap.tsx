import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { FarmResult, Products, Road, RoadJob, RoadWeek, Watering } from "./api";
import { LEAF_CROPS, useDates, type CropNotes } from "./farmText";
import SourceLine from "./SourceLine";
import { useUnits } from "./units";

type Own = { notes: CropNotes; today: string; onNote: (next: Partial<CropNotes>) => void; onTick: (id: string, on: boolean) => void };

export default function Roadmap({ road, r, ...own }: { road: Road; r: FarmResult } & Own) {
  const { t } = useTranslation();
  const d = useDates();
  const { num } = useUnits();
  const now = road.weeks.find((w) => w.state === "now");
  const [open, setOpen] = useState<string[]>([now?.stage ?? (road.state === "before" ? "before" : "ripening")]);
  const groups = [...(road.before.length ? ["before"] : []), ...road.stages.map((s) => s.key)];
  const everything = groups.every((g) => open.includes(g));
  const c = r.calendar;
  const shown = [c.source?.url, r.fertiliser.dose?.source.url];
  const left = road.water?.left;

  return (
    <section className="panel road" id="farm-road">
      <h2>{t("farm.parts.road")}</h2>
      <p>
        <strong>{t("road.span", { a: d.full(road.sowing), b: d.full(road.harvest), n: road.days })}</strong>{" "}
        {t(road.state === "before" ? "farm.dayBefore" : road.state === "over" ? "road.over" : "farm.dayN", { n: Math.abs(road.day) })}
      </p>
      {road.assumed_sowing && <p className="notice-line">{t("road.assumed", { date: d.full(road.sowing) })}</p>}
      {c.window && (
        <p>
          {t("farm.window", { a: d.monthDay(c.window[0]), b: d.monthDay(c.window[1]) })}{" "}
          {c.late && t("farm.lateLimit", { d: d.monthDay(c.late) })}{" "}
          {c.timing && <strong>{t(`farm.timing.${c.timing}`)}</strong>}
        </p>
      )}

      <div className="road-bar">
        <ol aria-label={t("road.stagesTitle")}>
          {road.stages.map((s) => (
            <li key={s.key} className={now?.stage === s.key ? `${s.key} on` : s.key} style={{ flexGrow: s.days }}>
              <strong>{t(`road.stage.${s.key}`)}</strong>
              <span>{d.day(s.from)}</span>
            </li>
          ))}
        </ol>
        {road.state === "growing" && <i style={{ left: `${(road.day / road.days) * 100}%` }} />}
      </div>

      <WaterNow road={road} {...own} />

      {left && left.count > 0 && road.state !== "over" && (
        <div className="road-total">
          <h3>{t(road.state === "before" ? "road.totalSeason" : "road.totalLeft")}</h3>
          <p>
            <strong>{t("road.total", { n: left.count, l: num(left.litres), acre: num(Math.round(left.litres / r.acres / 1000) * 1000) })}</strong>{" "}
            {left.wet_litres < left.dry_litres && t("road.totalRange", { a: num(left.wet_litres), b: num(left.dry_litres) })}
          </p>
          <p className="muted small">{t("road.totalNote", { method: t(`road.methods.${road.method}`) })} {road.method === "drip" && t("road.drip")}</p>
        </div>
      )}
      {left && left.count === 0 && road.state !== "over" && road.water?.now?.state !== "late" && <p>{t("road.noWater")}</p>}
      {road.water?.dry && road.state !== "over" && <p className="notice-line">{t("road.dryTime", { a: d.day(road.water.dry[0]), b: d.day(road.water.dry[1]) })}</p>}
      {road.few && (
        <div className="notice-line">
          {t("road.few")}
          <ul>
            {Object.entries(road.few).map(([n, days]) => (
              <li key={n}>{t("road.fewRow", { n, days: days.map(([a, b]) => `${a}–${b}`).join(", ") })}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="road-head">
        <h3>{t("road.weeksTitle")}</h3>
        <button type="button" className="text-btn" onClick={() => setOpen(everything ? [] : groups)}>{t(everything ? "road.closeAll" : "road.openAll")}</button>
      </div>
      {groups.map((g) => {
        const weeks = road.weeks.filter((w) => w.stage === g);
        const s = road.stages.find((x) => x.key === g);
        const isOpen = open.includes(g);
        if (g !== "before" && !weeks.length) return null;
        return (
          <div className="road-stage" key={g}>
            <button type="button" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? open.filter((x) => x !== g) : [...open, g])}>
              <strong>{t(`road.stage.${g}`)}</strong>
              <span>{s ? `${d.day(s.from)} – ${d.day(s.to)}` : t("road.beforeWhen", { date: d.day(road.sowing) })}</span>
            </button>
            {isOpen && g === "before" && <ul className="road-jobs solo">{road.before.map((j) => <Job key={j.id} j={j} crop={road.crop} onTick={own.onTick} />)}</ul>}
            {isOpen && g !== "before" && <ol className="road-weeks">{weeks.map((w) => <Week key={w.n} w={w} road={road} {...own} />)}</ol>}
          </div>
        );
      })}

      <details className="road-how">
        <summary>{t("road.how")}</summary>
        <ul>
          <li>{t("road.notes.days", { n: road.usual_days })}</li>
          <li>{t("road.notes.jobs")}</li>
          {road.follow && <li>{t("road.notes.late")}</li>}
          {road.like && <li>{t("road.notes.like", { like: t(`road.like.${road.like}`) })}</li>}
          {road.water && (
            <>
              <li>{t("road.notes.balance")}</li>
              <li>{t("road.notes.soil", { soil: t(`road.soils.${road.soil_type}`) })}</li>
              <li>{t("road.notes.ahead", { n: road.water.years, year: road.water.typical_year })}</li>
              {road.published && <li>{t("road.notes.published")}</li>}
              {road.irrigated && <li>{t("road.notes.once", { mm: road.water.once })}</li>}
              {road.irrigated && <li>{t("road.notes.method")}</li>}
            </>
          )}
        </ul>
      </details>
      <SourceLine s={c.source} page={c.page} />
      {r.fertiliser.dose && r.fertiliser.dose.source.url !== c.source?.url && <SourceLine s={r.fertiliser.dose.source} page={r.fertiliser.dose.page} />}
      {road.sources.filter((s) => !shown.includes(s.url)).map((s) => <SourceLine key={s.url} s={s} />)}
      {road.water && (
        <p className="muted small src">
          <a href="https://open-meteo.com/" target="_blank" rel="noreferrer" lang="en">Weather data by Open-Meteo.com (CC BY 4.0)</a>
        </p>
      )}
    </section>
  );
}

function WaterNow({ road, notes, today, onNote }: { road: Road } & Own) {
  const { t } = useTranslation();
  const d = useDates();
  const { num } = useUnits();
  if (road.ponded) return <p className="notice-line">{t("road.ponded")}</p>;
  if (!road.water) return <p className="error">{t("road.noWeather")}</p>;
  const n = road.water.now;
  if (!n) return null;
  return (
    <div className={`water-now ${n.state}`}>
      <div>
        <p className="muted small">{t("road.now.title")}</p>
        <p className="big">{t(`road.now.${n.state}${road.irrigated || n.state === "late" ? "" : "Rain"}`)}</p>
      </div>
      <div>
        <p>
          {t("road.now.missing", { mm: num(n.used), easy: num(n.easy) })}{" "}
          {n.litres !== null && (n.state === "soon" || n.state === "dry") && <strong>{t("road.now.litres", { l: num(n.litres) })}</strong>}
        </p>
        {n.state === "wait" && <p>{t("road.now.waitWhy")}</p>}
        {road.irrigated && n.state !== "late" && <p>{n.next ? t(n.next.forecast ? "road.now.next" : "road.now.nextAbout", { date: d.day(n.next.date), l: num(n.next.litres) }) : t("road.now.noNext")}</p>}
        {n.state !== "late" && (
          notes.waterings.some((w) => w.date === today)
            ? <p><strong>{t("road.now.noted")}</strong></p>
            : <button type="button" className="btn btn-ghost" onClick={() => onNote({ waterings: [...notes.waterings, { date: today, light: false }] })}>{t("road.now.gave")}</button>
        )}
        <p className="muted small">{t(`road.now.${n.basis}`)} {n.assumed_last && t("road.now.assumedLast", { date: d.day(n.assumed_last) })}</p>
      </div>
    </div>
  );
}

function Week({ w, road, notes, today, onTick }: { w: RoadWeek; road: Road } & Own) {
  const { t } = useTranslation();
  const d = useDates();
  const { num } = useUnits();
  // The amounts already say when to water, so the bare reminder is only needed where there are none.
  const jobs = w.jobs.filter((j) => j.kind !== "water" || !w.waterings.length);
  const given = road.follow ? notes.waterings.filter((x) => x.date >= w.from && x.date <= w.to && x.date <= today) : [];
  const line = (x: Watering) => t(x.forecast ? "road.waterOn" : "road.waterAbout", { date: d.day(x.date), l: num(x.litres), mm: num(x.mm) });
  return (
    <li className={w.state}>
      <div className="when">
        <strong>{t("road.week", { n: w.n })}</strong>
        <span>{d.day(w.from)} – {d.day(w.to)}</span>
        {w.state === "now" && <em>{t("road.thisWeek")}</em>}
      </div>
      <div>
        <ul className="road-jobs">
          {jobs.map((j) => <Job key={j.id} j={j} crop={road.crop} onTick={onTick} />)}
          {given.map((x) => <li key={`g${x.date}`} className="water">{t(x.light ? "road.gaveLight" : "road.gaveOn", { date: d.day(x.date) })}</li>)}
          {w.waterings.map((x) => <li key={x.date} className="water">{line(x)}</li>)}
          {!jobs.length && !w.waterings.length && !given.length && <li className="none">{t("road.nothing")}</li>}
          {(w.dry_years ?? 0) >= 4 && w.stage !== "ripening" && <li className="dry">{t("road.dryWeek", { n: w.dry_years, of: road.water?.years })}</li>}
        </ul>
        {w.need !== undefined && <p className="muted small">{t(w.rain_real ? "road.needPast" : "road.need", { need: num(w.need), rain: num(w.rain ?? 0) })}</p>}
      </div>
    </li>
  );
}

/** Without onTick the job is only shown. tag names the crop where two are on one list. */
export function Job({ j, crop, onTick, tag }: { j: RoadJob; crop: string; onTick?: Own["onTick"]; tag?: React.ReactNode }) {
  const { t } = useTranslation();
  const d = useDates();
  const { num } = useUnits();
  const kg = (v: number) => num(v >= 10 ? Math.round(v) : v);
  const span = ([a, b]: [number, number]) => (kg(a) === kg(b) ? kg(a) : `${kg(a)}–${kg(b)}`);
  const bags = (p: Products) =>
    Object.entries(p)
      .filter(([, v]) => v!.kg > 0)
      .map(([k, v]) => `${t(`farm.products.${k}`)} ${num(v!.kg)} ${t("farm.kg")} (${t("farm.bags", { n: num(v!.bags) })})`)
      .join(", ");
  const dap = j.with_dap && bags(j.with_dap);
  const plain = j.plain && bags(j.plain);
  const key = j.kind === "treat" && j.legume ? "treatPulse" : j.kind;
  return (
    <li className={j.state}>
      {tag}
      <strong>{t(`road.jobs.${key}`, { n: j.round })}</strong>
      {(j.state === "late" || j.state === "missed") && <em>{t(`road.state.${j.state}`)}</em>}
      {onTick && j.tick && (j.state !== "later" || j.day < 0) && (
        <label className="tick">
          <input type="checkbox" checked={j.state === "done"} onChange={(e) => onTick(j.id, e.target.checked)} />
          {t("road.done")}
        </label>
      )}
      {j.kind === "seed" && j.kg && <span>{t("road.seedKg", { kg: span(j.kg) })}</span>}
      {j.spacing && <span>{t("road.spacing", { cm: j.spacing })}</span>}
      {j.stage && <span>{t(`farm.stages.${j.stage}`)}</span>}
      {dap && <span>{dap === plain ? dap : `${t("farm.withDap")}: ${dap}`}</span>}
      {plain && dap !== plain && <span>{t("farm.noDap")}: {plain}</span>}
      {j.state === "late" && <span>{t("road.lateHelp", { date: d.day(j.dates[1]) })}</span>}
      {j.state === "missed" && <span>{t("road.missedHelp")}</span>}
      {j.kind === "scout" && LEAF_CROPS[crop] && <Link to={`/health?crop=${encodeURIComponent(LEAF_CROPS[crop])}`}>{t("home.leafLink")}</Link>}
    </li>
  );
}
