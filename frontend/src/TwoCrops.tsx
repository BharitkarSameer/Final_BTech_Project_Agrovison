import L from "leaflet";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { MapContainer, Polygon, Rectangle, TileLayer, Tooltip } from "react-leaflet";
import { farmFieldDeep, farmPairs, farmTwo, type CropChoice, type FieldDeep, type Pair, type RoadBody, type TwoPlan } from "./api";
import { acresOf } from "./FieldMap";
import { money, SOWN_ONCE, useDates } from "./farmText";
import { Job } from "./Roadmap";
import SourceLine from "./SourceLine";
import { splitField } from "./split";
import { useUnits } from "./units";

type Corner = [number, number];
type Way = "rows" | "parts";
const TILES = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
const COLOUR = { a: "#c27c0e", b: "#7b57b2" };
const AB = ["a", "b"] as const;
/** Crops without growth stages in the roadmap. */
const NO_ROAD = [...SOWN_ONCE, "turmeric"];
const HEAVY = ["sow", "plant", "weed", "thin", "feed", "feed_total", "harvest"];
const DAY = 86400000;
/** Two decimals, so that both parts add up to the field. */
const land = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 });

/** An optional plan for two crops in one season. The plan of the first crop on the whole field stays as it is. */
export default function TwoCrops(p: {
  choices: CropChoice[];
  chosen: string;
  district: string;
  season: string;
  corners: Corner[];
  planFor: (crop: string) => RoadBody | null;
  deep: FieldDeep | null;
  onDeep: (d: FieldDeep) => void;
}) {
  const { t } = useTranslation();
  const d = useDates();
  const [open, setOpen] = useState(false);
  const [pairs, setPairs] = useState<Pair[] | null>(null);
  const [way, setWay] = useState<Way | null>(null);
  const [second, setSecond] = useState<Partial<Record<Way, string>>>({});
  const [share, setShare] = useState<number | null>(null);
  const [plan, setPlan] = useState<TwoPlan | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!open || pairs) return;
    let stale = false;
    farmPairs({ district: p.district, season: p.season })
      .then((x) => {
        if (stale) return;
        setPairs(x);
        setFailed(false);
      })
      .catch(() => !stale && setFailed(true));
    return () => {
      stale = true;
    };
  }, [open, attempt]);

  const mine = (pairs ?? []).filter((x) => x.a === p.chosen || x.b === p.chosen);
  const partner = (x: Pair) => (x.a === p.chosen ? x.b : x.a);
  const others = p.choices.filter((c) => c.crop !== p.chosen && !NO_ROAD.includes(c.crop));
  const now: Way = way ?? (mine.length ? "rows" : "parts");
  const list = now === "rows" ? mine.map(partner) : others.map((c) => c.crop);
  const other = second[now] && list.includes(second[now]!) ? second[now]! : null;

  const first = open && other ? p.planFor(p.chosen) : null;
  const key = first ? JSON.stringify({ first, second: p.planFor(other!), way: now, share: now === "parts" ? share : null }) : "";
  useEffect(() => {
    if (!key) {
      setPlan(null);
      return;
    }
    let stale = false;
    const wait = setTimeout(() => {
      farmTwo(JSON.parse(key))
        .then((r) => {
          if (stale) return;
          setPlan(r);
          setFailed(false);
        })
        .catch(() => {
          if (stale) return;
          setPlan(null);
          setFailed(true);
        });
    }, 300);
    return () => {
      stale = true;
      clearTimeout(wait);
    };
  }, [key, attempt]);

  if (!others.length || NO_ROAD.includes(p.chosen)) return null;
  const name = (c: string) => t(`crops.${c}`);
  const shown = plan && plan.way === now && plan.crops[0].crop === p.chosen && plan.crops[1].crop === other ? plan : null;

  return (
    <section className="panel two-crops" id="two-crops">
      <h2>{t("two.title")}</h2>
      <p className="muted">{t("two.text")}</p>
      {!open && <button type="button" className="btn btn-ghost" onClick={() => setOpen(true)}>{t("two.open")}</button>}
      {open && !pairs && !failed && <p className="status" role="status">{t("two.wait")}</p>}
      {open && pairs && (
        <>
          <div className="two-ways" role="group" aria-label={t("two.wayAsk")}>
            {(["rows", "parts"] as const).map((w) => (
              <button key={w} type="button" aria-pressed={now === w} className={now === w ? "on" : ""} onClick={() => setWay(w)}>
                <strong>{t(`two.way.${w}`)}</strong>
                <span>{t(`two.wayText.${w}`)}</span>
              </button>
            ))}
          </div>
          <h3>{t("two.second", { crop: name(p.chosen) })}</h3>
          {now === "rows" && !mine.length && (
            <>
              <p className="notice-line">{t("two.noPair", { crop: name(p.chosen) })}</p>
              {pairs.length > 0 && <p className="muted small">{t("two.pairsHere", { list: pairs.map((x) => `${name(x.a)} + ${name(x.b)}`).join(", ") })}</p>}
            </>
          )}
          <fieldset className="chips compare-pick">
            <legend className="sr">{t("two.second", { crop: name(p.chosen) })}</legend>
            {list.map((c) => (
              <label key={c} className={c === other ? "chip on" : "chip"}>
                <input
                  type="radio"
                  name="two-second"
                  checked={c === other}
                  onChange={() => {
                    setSecond({ ...second, [now]: c });
                    setShare(null);
                  }}
                />
                {name(c)}
              </label>
            ))}
          </fieldset>
          {list.length > 0 && !other && <p className="muted" role="status">{t("two.pick")}</p>}
          {other && !first && <p className="status" role="status">{t("farm.needAcres")}</p>}
          {key && !shown && !failed && <p className="status" role="status">{t("two.wait")}</p>}
        </>
      )}
      {open && failed && (
        <p className="error" role="alert">
          {t("errors.failed")} <button type="button" className="text-btn" onClick={() => setAttempt((n) => n + 1)}>{t("errors.retry")}</button>
        </p>
      )}
      {shown && (
        <>
          <ul className="two-who">
            {shown.crops.map((c, i) => (
              <li key={c.crop} style={{ borderColor: COLOUR[AB[i]] }}>
                <strong>{name(c.crop)}</strong>
                <span>{t(shown.pair?.added && c.share < 1 ? "two.landLike" : shown.pair?.added ? "two.landAll" : "two.land", { acres: land(c.acres), pct: Math.round(c.share * 100) })}</span>
                <span>{t(c.assumed_sowing ? "two.sowAbout" : "two.sow", { a: d.full(c.sowing), b: d.full(c.harvest) })}</span>
              </li>
            ))}
          </ul>
          {shown.way === "rows" && <Rows plan={shown} />}
          {shown.way === "parts" && <Parts plan={shown} share={share} onShare={setShare} corners={p.corners} deep={p.deep} onDeep={p.onDeep} />}
          <Money plan={shown} onShare={setShare} />
          {shown.apart ? <p className="notice-line">{t("two.apart", { a: name(shown.crops[0].crop), b: name(shown.crops[1].crop) })}</p> : <Timeline plan={shown} />}
          <p className="notice-line">{t("two.caution")}</p>
          {shown.pair && <SourceLine s={shown.pair.source} page={shown.pair.page} />}
          {shown.pair?.trial && <SourceLine s={shown.pair.trial.source} />}
          <details className="land-sources">
            <summary>{t("two.sources")}</summary>
            {shown.sources.filter((s) => s.url !== shown.pair?.source.url).map((s) => <SourceLine key={s.url} s={s} />)}
          </details>
        </>
      )}
    </section>
  );
}

const Dot = ({ who }: { who: "a" | "b" | "both" }) => (
  <i className="two-dot" style={{ background: who === "both" ? `linear-gradient(90deg, ${COLOUR.a} 50%, ${COLOUR.b} 50%)` : COLOUR[who] }} />
);

/** The row pattern as a small picture, and what trials found for it. */
function Rows({ plan }: { plan: TwoPlan }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const pair = plan.pair!;
  const who = (crop: string) => (crop === plan.crops[0].crop ? "a" : "b");
  const name = (c: string) => t(`crops.${c}`);
  const one = [...Array<string>(pair.rows[0]).fill(pair.a), ...Array<string>(pair.rows[1]).fill(pair.b)];
  const rows = Array.from({ length: Math.max(2, Math.round(16 / one.length)) }, () => one).flat();
  const trial = pair.trial;
  const growing = plan.crops[0].day > 14;
  return (
    <>
      <h3>{t("two.pattern")}</h3>
      <p>{t(pair.added ? "two.ratioAdded" : "two.ratio", { a: name(pair.a), b: name(pair.b), x: pair.rows[0], y: pair.rows[1] })} {t(pair.for_area ? "two.forArea" : "two.forState")}</p>
      <div className="two-rows" role="img" aria-label={t("two.ratio", { a: name(pair.a), b: name(pair.b), x: pair.rows[0], y: pair.rows[1] })}>
        {rows.map((c, i) => <i key={i} style={{ background: COLOUR[who(c)] }} />)}
      </div>
      <p className="legend">
        {plan.crops.map((c, i) => <span key={c.crop}><i style={{ background: COLOUR[AB[i]] }} />{name(c.crop)}</span>)}
      </p>
      {growing && <p className="notice-line">{t("two.rowsLate", { n: plan.crops[0].day })}</p>}
      <p className="muted">{t(pair.added ? "two.countAdded" : "two.count", { a: name(pair.a), b: name(pair.b), pct: Math.round(pair.shares[1] * 100) })}</p>
      {trial && (
        <div className="todo">
          <strong>{t("two.trial", { a: name(pair.a), b: name(pair.b), x: trial.rows[0], y: trial.rows[1] })}</strong>
          <ul>
            {[pair.a, pair.b].map((c) => (
              <li key={c}>
                {trial.alone[c]
                  ? t("two.trialPct", { crop: name(c), pct: Math.round((100 * trial.together[c]) / trial.alone[c]) })
                  : t("two.trialKg", { crop: name(c), q: num(Math.round(trial.together[c] / 24.71) / 10) })}
              </li>
            ))}
          </ul>
          <p>{t("two.trialNote")}</p>
        </div>
      )}
    </>
  );
}

/** The land of each crop, and where it lies on the field. */
function Parts(p: { plan: TwoPlan; share: number | null; onShare: (s: number) => void; corners: Corner[]; deep: FieldDeep | null; onDeep: (d: FieldDeep) => void }) {
  const { t } = useTranslation();
  const { plan, corners } = p;
  const name = (i: number) => t(`crops.${plan.crops[i].crop}`);
  const share = p.share ?? plan.share;
  const [flip, setFlip] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const size = corners.length >= 3 ? acresOf(corners) : 0;
  const ready = size >= 0.25 && size <= 50;
  const weak = p.deep?.years.enough && p.deep.years.weak_pct >= 5 ? p.deep.years : null;
  const weakTo = plan.thirsty ? (plan.thirsty === "a" ? "b" : "a") : null;
  const parts = useMemo(() => (ready ? splitField(corners, share, flip, weak, weakTo) : null), [corners, share, flip, weak, weakTo, ready]);

  async function past() {
    setBusy(true);
    setError(null);
    try {
      p.onDeep(await farmFieldDeep(corners));
    } catch (e) {
      const key = (e as Error).message;
      setError(key === "field.small" || key === "field.cloud" ? `fieldMap.deep.errors.${key.slice(6)}` : "fieldMap.errors.failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h3>{t("two.shareTitle")}</h3>
      <div className="two-share">
        <span><Dot who="a" />{name(0)}: <strong>{t("two.acres", { n: land(plan.acres * share) })}</strong></span>
        <span><Dot who="b" />{name(1)}: <strong>{t("two.acres", { n: land(plan.acres * (1 - share)) })}</strong></span>
        <input
          type="range"
          min={0}
          max={100}
          step={5}
          value={Math.round(share * 100)}
          aria-label={t("two.shareAsk", { crop: name(0) })}
          aria-valuetext={`${name(0)} ${Math.round(share * 100)}%, ${name(1)} ${Math.round((1 - share) * 100)}%`}
          style={{ background: `linear-gradient(90deg, ${COLOUR.a} ${share * 100}%, ${COLOUR.b} ${share * 100}%)` }}
          onChange={(e) => p.onShare(Math.min(90, Math.max(10, Number(e.target.value))) / 100)}
        />
      </div>
      <h3>{t("two.mapTitle")}</h3>
      {!ready && <p className="muted">{t("two.mapNeed")} <a href="#farm-field">{t("two.mapGo")}</a></p>}
      {ready && parts && (
        <>
          <div className="field-map two-map">
            <MapContainer key={JSON.stringify(corners)} bounds={L.latLngBounds(corners)} boundsOptions={{ padding: [30, 30], maxZoom: 18 }} maxZoom={19} scrollWheelZoom={false}>
              <TileLayer url={TILES} maxNativeZoom={18} maxZoom={19} attribution="Imagery © Esri, Maxar, Earthstar Geographics" />
              {AB.map((k, i) => (
                <Polygon key={`${k}${JSON.stringify(parts[k])}`} positions={parts[k]} interactive={false} pathOptions={{ color: "#ffffff", weight: 2, fillColor: COLOUR[k], fillOpacity: 0.62 }}>
                  <Tooltip permanent direction="center" className="two-tag">{name(i).split(" (")[0]}</Tooltip>
                </Polygon>
              ))}
              {weak?.weak.map((c, i) => (
                <Rectangle key={i} bounds={[[c[0], c[1]], [c[2], c[3]]]} interactive={false} pathOptions={{ stroke: true, color: "#ffffff", weight: 1, dashArray: "3 3", fillColor: "#15241b", fillOpacity: 0.3 }} />
              ))}
            </MapContainer>
          </div>
          <p className="legend">
            {AB.map((k, i) => <span key={k}><i style={{ background: COLOUR[k] }} />{name(i)}</span>)}
            {weak && <span><i className="key-weak" />{t("two.weakKey")}</span>}
          </p>
          <div className="action-row">
            <button type="button" className="btn btn-ghost" onClick={() => setFlip((v) => !v)}>{t("two.flip")}</button>
            {!p.deep && <button type="button" className="btn btn-ghost" disabled={busy} onClick={past}>{t(busy ? "fieldMap.busy" : "two.weakAsk")}</button>}
          </div>
          {busy && <p className="muted small" role="status">{t("fieldMap.deep.wait")}</p>}
          {error && <p className="error" role="alert">{t(error)}</p>}
          {p.deep && !p.deep.years.enough && <p>{t("two.weakFew")}</p>}
          {p.deep?.years.enough && !weak && <p>{t("two.weakNone")}</p>}
          {weak && parts.weakIn && (
            <p>
              {t("two.weakIn", { a: name(0), x: parts.weakIn.a, b: name(1), y: parts.weakIn.b })}{" "}
              {!flip && weakTo && t("two.weakWhy", { crop: name(weakTo === "a" ? 0 : 1) })}
            </p>
          )}
          <p className="notice-line">{t("two.mapCaution")}</p>
        </>
      )}
    </>
  );
}

/** What each way of sharing the land brings in an ordinary year and in bad ones, and the water it takes. */
function Money({ plan, onShare }: { plan: TwoPlan; onShare: (s: number) => void }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const name = (i: number) => t(`crops.${plan.crops[i].crop}`);
  const label = ([x, y]: [number, number]) =>
    !y ? t("two.only", { crop: name(0) }) : !x ? t("two.only", { crop: name(1) }) : plan.way === "rows" ? t("two.both") : `${name(0)} ${Math.round(x * 100)}%, ${name(1)} ${Math.round(y * 100)}%`;
  const same = (x: number) => Math.abs(x - plan.share) < 0.001;
  const inList = plan.way === "rows" || plan.options.some((o) => same(o.share[0]));
  const rows = inList ? plan.options : [...plan.options, { share: [plan.share, 1 - plan.share] as [number, number], ...plan.chosen }].sort((a, b) => b.share[0] - a.share[0]);
  const m = plan.money;
  const best = (k: "mid" | "bad") => {
    if (!m || rows.some((o) => o.money?.[k] == null)) return null;
    const by = [...rows].sort((a, b) => b.money![k]! - a.money![k]!);
    return by[0].money![k]! > by[1].money![k]! ? by[0] : null;
  };
  const mids = rows.map((o) => o.money?.mid ?? 0);
  const alike = m !== null && Math.max(...mids) > 0 && Math.max(...mids) - Math.min(...mids) < 0.05 * Math.max(...mids);
  const [mid, bad] = [alike ? null : best("mid"), best("bad")];
  const water = plan.irrigated && rows.every((o) => o.litres !== null);
  const alone = (i: 0 | 1) => rows.find((o) => !o.share[1 - i])!;
  const spread = m?.years && plan.chosen.money?.bad != null ? plan.chosen.money.bad - Math.min(alone(0).money!.bad!, alone(1).money!.bad!) : null;
  return (
    <>
      <h3>{t("two.moneyTitle")}</h3>
      {!m && <p className="notice-line">{t("two.noPrice")}</p>}
      {(m || water) && (
        <div className="two-scroll">
          <table className="two-money">
            <thead>
              <tr>
                <th scope="col">{t("two.landHead")}</th>
                {m && <th scope="col">{t(`two.mid.${m.kind}`)}</th>}
                {m?.years && <th scope="col">{t(`two.bad.${m.kind}`)}</th>}
                {water && <th scope="col">{t("two.water")}</th>}
              </tr>
            </thead>
            <tbody>
              {rows.map((o) => {
                const on = plan.way === "rows" ? o.share[0] > 0 && o.share[1] > 0 : same(o.share[0]);
                const pick = plan.way === "parts" && !on && o.share[0] > 0 && o.share[1] > 0;
                return (
                  <tr key={o.share[0] + o.share[1] * 10} className={on ? "on" : ""}>
                    <th scope="row">
                      {label(o.share)}
                      {on && <small>{t("two.this")}</small>}
                      {pick && <button type="button" className="text-btn" onClick={() => onShare(o.share[0])}>{t("two.use")}</button>}
                    </th>
                    {m && <td>{money(o.money!.mid)}</td>}
                    {m?.years && <td>{money(o.money!.bad!)}</td>}
                    {water && <td>{t("two.litres", { l: num(o.litres!) })}</td>}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {m && (
        <>
          {(alike || mid || bad) && (
            <p role="status">
              <strong>
                {alike && t("two.same")} {mid && t("two.bestMid", { what: label(mid.share) })} {bad && t("two.bestBad", { what: label(bad.share) })}
              </strong>
            </p>
          )}
          {spread !== null && spread > 0 && <p>{t("two.spread", { v: money(spread) })}</p>}
          <p className="muted small">{m.years ? t("two.howBad", { years: m.years, bad: m.bad_years }) : t("two.noYears")}</p>
          {m.kind === "gross" && <p className="notice-line">{t("two.addCosts")}</p>}
          {m.own_price[0] !== m.own_price[1] && <p className="notice-line">{t("compare.mixed")}</p>}
        </>
      )}
      {water && plan.way === "rows" && <p className="muted small">{t("two.waterRows", { crop: name(plan.longer === "a" ? 0 : 1) })}</p>}
      {water && plan.way === "parts" && plan.thirsty && <p className="muted small">{t("two.thirsty", { crop: name(plan.thirsty === "a" ? 0 : 1) })}</p>}
    </>
  );
}

/** Both roadmaps against one calendar, with the weeks that need care. */
function Timeline({ plan }: { plan: TwoPlan }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const d = useDates();
  const name = (i: number) => t(`crops.${plan.crops[i].crop}`);
  const at = (iso: string) => new Date(`${iso}T00:00`).getTime();
  const start = at(plan.weeks[0].from);
  const total = at(plan.weeks[plan.weeks.length - 1].to) + DAY - start;
  const x = (iso: string) => ((at(iso) - start) / total) * 100;
  const months: string[] = [];
  for (let m = new Date(new Date(start).getFullYear(), new Date(start).getMonth() + 1, 1); m.getTime() < start + total; m = new Date(m.getFullYear(), m.getMonth() + 1, 1)) {
    months.push(`${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}-01`);
  }
  const watch = plan.weeks.filter((w) => w.clash.length && w.state !== "past");
  const busy = plan.weeks.filter((w) => w.jobs.length || w.waterings.length);
  const tag = (who: "a" | "b" | "both") => <b className="two-of"><Dot who={who} />{who === "both" ? t("two.bothShort") : name(who === "a" ? 0 : 1)}</b>;
  const first = plan.crops[0].harvest <= plan.crops[1].harvest ? 0 : 1;
  return (
    <>
      <h3>{t("two.timeTitle")}</h3>
      <div className="two-time">
        {plan.crops.map((c, i) => (
          <div key={c.crop} className="two-lane">
            <span>{name(i)}</span>
            <div className="two-track">
              {c.stages.map((s, n) => (
                <i
                  key={s.key}
                  title={`${name(i)}: ${t(`road.stage.${s.key}`)}, ${d.day(s.from)} – ${d.day(s.to)}`}
                  style={{ left: `${x(s.from)}%`, width: `calc(${x(s.to) - x(s.from)}% + 1px)`, background: COLOUR[AB[i]], opacity: [0.45, 0.7, 1, 0.6][n] }}
                />
              ))}
              {plan.weeks.flatMap((w) => w.waterings.filter((y) => y.who === AB[i]).map((y) => (
                <em key={y.date} title={t("road.waterAbout", { date: d.day(y.date), l: num(y.litres), mm: num(y.mm) })} style={{ left: `${x(y.date)}%` }} />
              )))}
            </div>
          </div>
        ))}
        <div className="two-lane marks">
          <span>{t("two.watchShort")}</span>
          <div className="two-track">
            {plan.weeks.filter((w) => w.clash.length).map((w) => <i key={w.from} className={w.clash[0]} title={`${d.day(w.from)} – ${d.day(w.to)}`} style={{ left: `${x(w.from)}%`, width: `${(7 * DAY * 100) / total}%` }} />)}
          </div>
        </div>
        <div className="two-lane months" aria-hidden="true">
          <span />
          <div className="two-track">{months.map((m) => <span key={m} style={{ left: `${x(m)}%` }}>{d.month(m)}</span>)}</div>
        </div>
      </div>
      <p className="legend">
        <span>{t("two.keyShade")}</span>
        {plan.irrigated && <span><i className="key-drop" />{t("two.keyWater")}</span>}
        {watch.length > 0 && <span><i className="key-watch" />{t("two.keyWatch")}</span>}
      </p>
      {plan.weather_failed && <p className="error">{t("road.noWeather")}</p>}

      <h3>{t("two.watchTitle")}</h3>
      {!watch.length && <p>{t("two.calm")}</p>}
      {watch.length > 0 && (
        <ul className="two-watch">
          {watch.map((w) => (
            <li key={w.from}>
              <strong>{d.day(w.from)} – {d.day(w.to)}</strong>
              {w.clash.includes("work") && (
                <span>
                  {t("two.clash.work")}{" "}
                  {AB.map((k, i) => `${name(i)}: ${[...new Set(w.jobs.filter((j) => HEAVY.includes(j.kind) && (j.who === k || j.who === "both")).map((j) => t(`two.job.${j.kind}`)))].join(", ")}`).join("; ")}
                </span>
              )}
              {w.clash.includes("water") && <span>{t("two.clash.water", { l: num(w.litres) })}</span>}
              {w.clash.includes("between") && <span>{t("two.clash.between", { a: name(first), b: name(1 - first) })}</span>}
            </li>
          ))}
        </ul>
      )}
      {plan.easier && <p><strong>{t("two.easier", { crop: name(1), date: d.day(plan.easier.date), n: plan.easier.days, was: plan.easier.was, now: plan.easier.now })}</strong></p>}
      {plan.way === "parts" && watch.some((w) => w.clash.includes("work")) && <p className="muted">{t("two.hands")}</p>}
      {plan.way === "rows" && <p className="muted">{t("two.rowsCare")}</p>}
      {!plan.irrigated && plan.crops.some((c) => c.dry) && (
        <ul>
          {plan.crops.map((c, i) => c.dry && <li key={c.crop}>{name(i)}: {t("road.dryTime", { a: d.day(c.dry[0]), b: d.day(c.dry[1]) })}</li>)}
        </ul>
      )}

      <details className="two-weeks">
        <summary>{t("two.weeksTitle")}</summary>
        <p className="muted small">{t("two.weeksText")}</p>
        {plan.before.length > 0 && (
          <>
            <h4>{t("road.stage.before")}</h4>
            <ul className="road-jobs solo">{plan.before.map((j) => <Job key={j.who + j.id} j={j} crop={plan.crops[j.who === "b" ? 1 : 0].crop} tag={tag(j.who)} />)}</ul>
          </>
        )}
        <ol className="road-weeks">
          {busy.map((w) => (
            <li key={w.from} className={w.state}>
              <div className="when">
                <strong>{d.day(w.from)} – {d.day(w.to)}</strong>
                {w.state === "now" && <em>{t("road.thisWeek")}</em>}
              </div>
              <ul className="road-jobs">
                {w.jobs.filter((j) => j.kind !== "water" || !w.waterings.length).map((j) => <Job key={j.who + j.id} j={j} crop={plan.crops[j.who === "b" ? 1 : 0].crop} tag={tag(j.who)} />)}
                {w.waterings.map((y) => (
                  <li key={y.who + y.date} className="water">
                    {tag(plan.way === "rows" ? "both" : y.who)}
                    {t(plan.way === "rows" ? (y.forecast ? "road.waterOn" : "road.waterAbout") : y.forecast ? "two.waterOn" : "two.waterAbout", { date: d.day(y.date), l: num(y.litres), mm: num(y.mm) })}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      </details>
    </>
  );
}
