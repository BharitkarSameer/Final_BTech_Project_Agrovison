import { Trans, useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import AnalyzePanel from "./AnalyzePanel";
import { farmNotes, type FarmBody, type FarmResult, type FarmStep, type FarmWeather, type Products, type Road, type RoadBody, type Seen } from "./api";
import { LEAF_CROPS, money, saleUnit, SOWN_ONCE, useDates, type CropNotes, type MachineNotes, type WhoNotes } from "./farmText";
import Follow from "./Follow";
import MoneyPlan from "./MoneyPlan";
import ReportPanel from "./ReportPanel";
import Roadmap from "./Roadmap";
import SourceLine from "./SourceLine";
import { useUnits } from "./units";

type Props = {
  r: FarmResult;
  weather: FarmWeather | null | "failed";
  body: FarmBody;
  advice: boolean;
  /** null while it is being worked out. */
  road: Road | { available: false } | null | "failed";
  notes: CropNotes;
  today: string;
  corners: [number, number][];
  seen: Seen | null;
  onNote: (next: Partial<CropNotes>) => void;
  onSeen: (s: Seen) => void;
  onTick: (id: string, on: boolean) => void;
  machine: MachineNotes;
  onMachine: (next: Partial<MachineNotes>) => void;
  plan: RoadBody;
  who: WhoNotes;
  onWho: (next: Partial<WhoNotes>) => void;
};

const THREE = ["low", "mid", "high"] as const;

export default function FarmResults(p: Props) {
  const { t } = useTranslation();
  const { r, body, road } = p;
  const hasRoad = road === null || (road !== "failed" && road.available);
  const full = road && road !== "failed" && road.available ? road : null;
  const parts = [...(full?.follow ? ["follow"] : []), hasRoad ? "road" : "dates", "now", "money", "costs", "risk", "feed", "field", ...(p.advice ? ["plan"] : []), "report"];
  return (
    <div className="farm-results">
      <h2 className="farm-name">
        {t("farm.resultTitle", { crop: t(`crops.${r.crop}`), acres: r.acres, district: t(`districts.${body.district}`) })}
      </h2>
      <nav className="chips" aria-label={t("farm.jump")}>
        {parts.map((k) => (
          <a key={k} className={k === "report" ? "chip on" : "chip"} href={`#farm-${k}`}>{t(`farm.parts.${k}`)}</a>
        ))}
      </nav>
      {road === null && (
        <section className="panel" id="farm-road">
          <h2>{t("farm.parts.road")}</h2>
          <p className="muted" role="status">{t("road.wait")}</p>
        </section>
      )}
      {road === "failed" && <p className="error" role="alert">{t("road.failed")}</p>}
      {full?.follow && <Follow key={`f${full.crop}${full.sowing}`} road={full} notes={p.notes} today={p.today} corners={p.corners} seen={p.seen} onNote={p.onNote} onSeen={p.onSeen} />}
      {full && <Roadmap key={`${full.crop}${full.sowing}`} road={full} r={r} notes={p.notes} today={p.today} onNote={p.onNote} onTick={p.onTick} />}
      {!hasRoad && <Dates r={r} />}
      <Now r={r} weather={p.weather} />
      <Money r={r} body={body} />
      <MoneyPlan r={r} body={body} notes={p.notes} machine={p.machine} onNote={p.onNote} onMachine={p.onMachine} />
      <Feed r={r} />
      {p.advice && (
        <section className="panel" id="farm-plan">
          <h2>{t("farm.parts.plan")}</h2>
          <p className="muted">{t("farmPlan.intro")}</p>
          <AnalyzePanel context={body} k="farmPlan" send={farmNotes} />
        </section>
      )}
      <ReportPanel plan={p.plan} notes={p.notes} machine={p.machine} corners={p.corners} who={p.who} onWho={p.onWho} />
      {LEAF_CROPS[r.crop] && (
        <p className="notice-line">{t("farm.leaf")} <Link to={`/health?crop=${encodeURIComponent(LEAF_CROPS[r.crop])}`}>{t("home.leafLink")}</Link></p>
      )}
    </div>
  );
}

/** Words for one job: what to do, and how much when the dose is known. */
function useStep(r: FarmResult) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const d = useDates();
  const range = (a: string, b: string) => (a === b ? d.day(a) : t("farm.between", { a: d.day(a), b: d.day(b) }));
  return {
    what(s: FarmStep) {
      if (s.kind !== "feed") return t(`farm.steps.${s.kind}`);
      if (s.pk_pct) return t("farm.steps.feedAll", { n: s.n_pct, pk: s.pk_pct });
      const kgN = ((r.fertiliser.kg?.n ?? 0) * (s.n_pct ?? 0)) / 100;
      return t("farm.steps.feedN", { n: s.n_pct, kg: num(Math.round(kgN / 0.46)) });
    },
    when(s: FarmStep) {
      if (s.dates) return range(...s.dates);
      if (s.stage) return t(`farm.stages.${s.stage}`);
      if (s.from === 0) return t("farm.atSowing");
      return s.from === s.to ? t("farm.afterDay", { n: s.from }) : t("farm.afterDays", { a: s.from, b: s.to });
    },
  };
}

function Now({ r, weather: w }: { r: FarmResult; weather: Props["weather"] }) {
  const { t } = useTranslation();
  const d = useDates();
  const step = useStep(r);
  const due = r.calendar.steps.filter((s) => s.state === "now");
  const day = r.calendar.day;
  const ok = w && w !== "failed" ? w : null;
  return (
    <section className="panel" id="farm-now">
      <h2>{t("farm.parts.now")}</h2>
      {day !== null && <p className="muted">{day >= 0 ? t("farm.dayN", { n: day }) : t("farm.dayBefore", { n: -day })}</p>}
      {(due.length > 0 || Boolean(ok?.alerts.length)) && (
        <ul className="jobs">
          {due.map((s, i) => (
            <li key={i}><strong>{step.what(s)}</strong> <span>{step.when(s)}</span></li>
          ))}
          {ok?.alerts.map((a) => (
            <li key={a.key} className="warn">{t(`farm.alerts.${a.key}`, { date: a.date ? d.day(a.date) : "", v: a.value })}</li>
          ))}
        </ul>
      )}
      {!due.length && (
        <p className="muted">
          {t(SOWN_ONCE.includes(r.crop) ? "farm.noSteps" : r.calendar.sowing ? "farm.nothingDue" : "farm.needSowing")}
        </p>
      )}

      {w === null && <p className="muted" role="status">{t("farm.weatherWait")}</p>}
      {w === "failed" && <p className="error">{t("farm.weatherFailed")}</p>}
      {ok && (
        <>
          <ul className="days">
            {ok.days.map((x) => (
              <li key={x.date} className={x.rain >= 5 ? "wet" : ""}>
                <strong>{d.week(x.date)}</strong>
                <span>{d.day(x.date)}</span>
                <b>{Math.round(x.rain)} {t("farm.mm")}</b>
                <span>{Math.round(x.max)}° / {Math.round(x.min)}°</span>
                <em>{t(x.spray ? "farm.sprayYes" : "farm.sprayNo")}</em>
              </li>
            ))}
          </ul>
          <p className="muted small">{t("farm.sprayNote")}</p>
          {ok.rain && (
            <p>
              {t(ok.rain.since_sowing ? "farm.rainSown" : "farm.rainMonth", { mm: ok.rain.mm, normal: ok.rain.normal_mm, years: ok.rain.years })}{" "}
              {ok.rain.pct !== null && (
                <strong>
                  {t(ok.rain.pct <= -20 ? "farm.rainLess" : ok.rain.pct >= 20 ? "farm.rainMore" : "farm.rainUsual", { pct: Math.abs(ok.rain.pct) })}
                </strong>
              )}
            </p>
          )}
          {ok.soil && (
            <div className="soil-wet">
              <h3>{t("farm.wet.title")}</h3>
              <ul>
                {(["top", "root"] as const).map((k) => (
                  <li key={k} className={ok.soil![k].class}>
                    <span>{t(`farm.wet.${k}`)}</span>
                    <strong>{t(`farm.wet.${ok.soil![k].class}`)}</strong>
                    <span>{t("farm.wet.years", { n: ok.soil![k].wetter_years, of: ok.soil![k].years })}</span>
                  </li>
                ))}
              </ul>
              <p className="muted small">{t("farm.wet.note", { date: d.full(ok.soil.date) })}</p>
            </div>
          )}
          <p className="muted small src">
            {t(ok.from_field ? "farm.weatherField" : "farm.weatherDistrict")}{" "}
            <a href="https://open-meteo.com/" target="_blank" rel="noreferrer" lang="en">Weather data by Open-Meteo.com (CC BY 4.0)</a>
          </p>
        </>
      )}
    </section>
  );
}

function Money({ r, body }: { r: FarmResult; body: FarmBody }) {
  const { t } = useTranslation();
  const u = useUnits();
  const unit = saleUnit(r.crop);
  const amount = (quintals: number) => {
    const v = quintals / unit.quintals;
    return u.num(v >= 20 ? Math.round(v) : v);
  };
  /** Official kg per hectare to the weight a farmer sells from one acre. */
  const perAcre = (kgHa: number) => amount((kgHa * r.sold_factor) / 247.105);
  const y = r.yield;
  const i = r.income;
  const odd = y.used.filter((h) => h.odd);
  const query = new URLSearchParams({ water: body.water, ...(body.soil.ph ? { ph: String(body.soil.ph) } : {}) });
  const unitName = t(`farm.unit.${["cotton", "rice"].includes(r.crop) ? r.crop : unit.key}`);
  return (
    <section className="panel" id="farm-money">
      <h2>{t("farm.parts.money")}</h2>
      <div className="estimate">
        <div>
          <p className="muted">{t("farm.expect", { acres: r.acres })}</p>
          <p className="big">
            {t("results.range", { low: amount(r.quintals.low), high: amount(r.quintals.high) })}{" "}
            <span>{unitName}</span>
          </p>
          <p className="muted small">
            {t(r.tier === "field" ? "farm.perAcreYield" : "farm.perAcreState", { v: perAcre(y.mid), d: perAcre(r.district_yield.yield), unit: t(`farm.unit.${unit.key}`) })}
          </p>
        </div>
        <div className="estimate-notes">
          {y.n === 0 && <p>{t(r.tier === "field" ? "farm.onlyDistrict" : "farm.onlyState")}</p>}
          {y.n > 0 && (
            <p>{t(y.pct > 0 ? "farm.movedUp" : y.pct < 0 ? "farm.movedDown" : "farm.movedNone", { pct: Math.abs(y.pct) })} {t("farm.movedWhy")}</p>
          )}
          {y.used.filter((h) => !h.odd).map((h, k) => (
            <p className="small" key={k}>
              {t(h.same_year ? "farm.cmpYear" : r.tier === "field" ? "farm.cmpMean" : "farm.cmpState", { year: h.year, mine: perAcre(h.farm), theirs: perAcre(h.district), unit: t(`farm.unit.${unit.key}`) })}
            </p>
          ))}
          {odd.length > 0 && <p className="error small">{t("farm.odd", { years: odd.map((h) => h.year).join(", ") })}</p>}
          {r.standing && <p className="small">{t("why.standing")}.</p>}
          <p className="small">{t("farm.untested")}</p>
          <Link className="more-link" to={`/crop/${encodeURIComponent(body.district)}/${body.season}/${r.crop}?${query}`}>{t("farm.record")}</Link>
        </div>
      </div>

      <h3>{t("farm.moneyHead")}</h3>
      {!i && <p className="muted">{t("farm.noOfficial")}</p>}
      {i && (
        <>
          <div className="table-scroll">
            <table className="sums">
              <thead>
                <tr><th />{THREE.map((k) => <th className="n" key={k}>{t(`farm.${k}`)}</th>)}</tr>
              </thead>
              <tbody>
                <tr><td>{t(i.at_official ? "farm.salesOwn" : "farm.sales")}</td>{THREE.map((k) => <td className="n" key={k}>{money(i.gross[k])}</td>)}</tr>
                {i.at_official && <tr><td>{t("farm.salesGov")}</td>{THREE.map((k) => <td className="n" key={k}>{money(i.at_official!.gross[k])}</td>)}</tr>}
                {i.net && <tr><td>{t("farm.costs")}</td>{THREE.map((k) => <td className="n" key={k}>{money(i.cost!)}</td>)}</tr>}
                {i.net && <tr className="total"><td>{t(i.at_official ? "farm.leftOwn" : "farm.left")}</td>{THREE.map((k) => <td className={i.net![k] < 0 ? "n loss" : "n"} key={k}>{money(i.net![k])}</td>)}</tr>}
                {i.at_official?.net && <tr><td>{t("farm.leftGov")}</td>{THREE.map((k) => <td className={i.at_official!.net![k] < 0 ? "n loss" : "n"} key={k}>{money(i.at_official!.net![k])}</td>)}</tr>}
              </tbody>
            </table>
          </div>
          <p>
            {t(i.own_price ? "farm.atOwn" : `farm.atOfficial.${r.official_price!.kind}`, {
              price: money(i.price * unit.quintals),
              unit: t(`farm.unitShort.${unit.key}`),
              year: r.official_price?.year,
            })}{" "}
            {i.break_even_quintals !== null && t("farm.breakEven", { v: amount(i.break_even_quintals), unit: t(`farm.unit.${unit.key}`) })}
          </p>
          {i.at_official && (
            <p>
              <strong>
                {t(i.at_official.pct > 0 ? "farm.priceAbove" : i.at_official.pct < 0 ? "farm.priceBelow" : "farm.priceSame", {
                  pct: Math.abs(i.at_official.pct), price: money(r.official_price!.rs * unit.quintals), year: r.official_price!.year,
                })}
              </strong>
            </p>
          )}
          {!i.net && <p className="muted">{t("farm.addCost")}</p>}
          {!i.own_price && <p className="notice-line">{t(`farm.priceWarn.${r.official_price!.kind}`)}</p>}
        </>
      )}
      <Mandi crop={r.crop} />
      {i && (!i.own_price || i.at_official) && <SourceLine s={r.official_price!.source} />}
    </section>
  );
}

/** The crop's name in the state marketing board's list, which opens in Marathi. Linseed and niger are not on it, and mills buy sugarcane. */
const BOARD: Record<string, string> = {
  rice: "भात - धान", wheat: "गहू", jowar: "ज्वारी", bajra: "बाजरी", maize: "मका", ragi: "नाचणी/ नागली", gram: "हरभरा", tur: "तूर",
  moong: "मूग", urad: "उडीद", soybean: "सोयाबिन", groundnut: "भुईमुग शेंग (सुकी)", sunflower: "सुर्यफुल", safflower: "करडई", sesamum: "तील",
  castor: "एरंडी", cotton: "कापूस", onion: "कांदा", tomato: "टोमॅटो", grapes: "द्राक्ष", banana: "केळी", pomegranate: "डाळींब", mango: "आंबा",
  orange: "संत्री", mosambi: "मोसंबी", turmeric: "हळद/ हळकुंड", potato: "बटाटा",
};

/** The board allows links to its prices but not copies of them, so the farmer reads the price there and types it here. */
function Mandi({ crop }: { crop: string }) {
  const { t } = useTranslation();
  if (crop === "sugarcane") return <p className="muted small">{t("farm.mandi.cane")}</p>;
  const name = BOARD[crop];
  const enter = () => {
    const box = document.getElementById("my-price") as HTMLDetailsElement | null;
    if (!box) return;
    box.open = true;
    const input = document.getElementById("price");
    input?.focus({ preventScroll: true });
    input?.scrollIntoView({ block: "center" });
  };
  return (
    <div className="mandi">
      <h3>{t("farm.mandi.title")}</h3>
      <ol>
        <li>
          {name ? <Trans i18nKey="farm.mandi.pick" values={{ name }} components={{ b: <strong lang="mr" /> }} /> : t("farm.mandi.search")}
        </li>
        <li>{t(name ? "farm.mandi.note" : "farm.mandi.noteModal")}</li>
        <li>{t("farm.mandi.type")}</li>
      </ol>
      <div className="action-row">
        <a
          className="btn btn-ghost"
          href={name ? "https://www.msamb.com/ApmcDetail/APMCPriceInformation" : "https://agmarknet.gov.in/"}
          target="_blank"
          rel="noreferrer"
        >
          {t("farm.mandi.open")}
        </a>
        <button type="button" className="btn btn-ghost" onClick={enter}>{t("farm.mandi.enter")}</button>
      </div>
      <p className="muted small">{t(name ? "farm.mandi.board" : "farm.mandi.agmark")} {t("farm.mandi.today")}</p>
    </div>
  );
}

function Feed({ r }: { r: FarmResult }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const f = r.fertiliser;
  const span = ([a, b]: [number, number]) => (a === b ? num(a) : `${num(a)}–${num(b)}`);
  const bags = (x?: Products) => (
    <ul className="bags">
      {Object.entries(x ?? {}).map(([k, v]) => (
        <li key={k}>
          <strong>{t(`farm.products.${k}`)}</strong>
          <span>{num(v!.kg)} {t("farm.kg")}</span>
          <em>{t("farm.bags", { n: num(v!.bags) })}</em>
        </li>
      ))}
    </ul>
  );
  return (
    <section className="panel" id="farm-feed">
      <h2>{t("farm.parts.feed")}</h2>
      {Object.values(f.ratings).some(Boolean) && (
        <p className="ratings">
          {(["n", "p", "k"] as const).map(
            (k) => f.ratings[k] && <span key={k}>{t(`soil.${k.toUpperCase()}`)}: <strong>{t(`soil.${f.ratings[k]}`)}</strong></span>
          )}
        </p>
      )}
      {r.ph_check && <p>{t(`why.ph.${r.ph_check}`)}</p>}
      {!f.dose ? (
        <p className="muted">{t("farm.noDose")}</p>
      ) : (
        <>
          <p>{t(f.tested ? "farm.doseTested" : "farm.doseGeneral", { acres: r.acres })}</p>
          {!f.dose.own_region && <p className="notice-line">{t("farm.otherRegion", { from: t(`farm.regions.${f.dose.region}`) })}</p>}
          <div className="split options">
            <div><h3>{t("farm.withDap")}</h3>{bags(f.with_dap)}</div>
            <div><h3>{t("farm.noDap")}</h3>{bags(f.plain)}</div>
          </div>
          <p className="muted small">
            {t("farm.doseHa", { n: span(f.dose.adjusted.n), p: span(f.dose.adjusted.p), k: span(f.dose.adjusted.k) })}{" "}
            {f.tested && t("farm.doseRule", { n: span(f.dose.general.n), p: span(f.dose.general.p), k: span(f.dose.general.k) })}
          </p>
          <SourceLine s={f.dose.source} page={f.dose.page} />
        </>
      )}
      <p className="notice-line">{t("farm.cardFirst")}</p>
    </section>
  );
}

function Dates({ r }: { r: FarmResult }) {
  const { t } = useTranslation();
  const d = useDates();
  const step = useStep(r);
  const c = r.calendar;
  return (
    <section className="panel" id="farm-dates">
      <h2>{t("farm.parts.dates")}</h2>
      {c.window && (
        <p>
          {t("farm.window", { a: d.monthDay(c.window[0]), b: d.monthDay(c.window[1]) })}{" "}
          {c.late && t("farm.lateLimit", { d: d.monthDay(c.late) })}{" "}
          {c.timing && <strong>{t(`farm.timing.${c.timing}`)}</strong>}
        </p>
      )}
      {c.steps.length === 0 ? (
        <p className="muted">{t("farm.noSteps")}</p>
      ) : (
        <>
          <ol className="plan">
            {c.steps.map((s, i) => (
              <li key={i} className={s.state ?? "later"}>
                <span>{step.when(s)}</span>
                <strong>{step.what(s)}</strong>
                {s.state && s.state !== "later" && <em>{t(`farm.state.${s.state}`)}</em>}
              </li>
            ))}
          </ol>
          <p className="muted small">{t("farm.datesNote")}</p>
        </>
      )}
      <SourceLine s={c.source} page={c.page} />
      {c.steps.some((s) => s.kind === "feed") && r.fertiliser.dose?.source.url !== c.source?.url && (
        <SourceLine s={r.fertiliser.dose!.source} page={r.fertiliser.dose!.page} />
      )}
    </section>
  );
}
