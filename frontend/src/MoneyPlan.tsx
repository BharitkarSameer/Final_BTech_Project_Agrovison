import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { farmMoney, type Case, type CostItem, type FarmBody, type FarmResult, type MoneyPlan as Plan } from "./api";
import { COST_ITEMS as ITEMS, costSheet, money, moneyAsk, MOST_COST as MOST, ok, read, saleUnit, SOWN_ONCE, type CropNotes, type MachineNotes } from "./farmText";
import Num from "./Num";
import { Choice } from "./Recommend";
import SourceLine from "./SourceLine";
import { useUnits } from "./units";

/** Cash crops pay the higher share of the insurance premium, in any season. */
const CASH = ["cotton", "sugarcane", "onion", "tomato", "potato", "turmeric", "banana", ...SOWN_ONCE];
const season = (y: number) => `${y}-${String((y + 1) % 100).padStart(2, "0")}`;

type Props = {
  r: FarmResult;
  body: FarmBody;
  notes: CropNotes;
  machine: MachineNotes;
  onNote: (next: Partial<CropNotes>) => void;
  onMachine: (next: Partial<MachineNotes>) => void;
};

/** Costs by item, an income target, rent or buy, and what past bad seasons would do to this field. */
export default function MoneyPlan({ r, body, notes, machine: m, onNote, onMachine }: Props) {
  const { t } = useTranslation();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  const key = JSON.stringify({ ...body, ...moneyAsk(notes, m) });
  useEffect(() => {
    let stale = false;
    const wait = setTimeout(() => {
      farmMoney(JSON.parse(key))
        .then((x) => {
          if (stale) return;
          setPlan(x);
          setFailed(false);
        })
        .catch(() => !stale && setFailed(true));
    }, 350);
    return () => {
      stale = true;
      clearTimeout(wait);
    };
  }, [key, attempt]);

  const shown = plan && plan.crop === r.crop && plan.district === r.district && plan.season === r.season ? plan : null;
  return (
    <>
      <section className="panel cash" id="farm-costs">
        <h2>{t("farm.parts.costs")}</h2>
        {failed && (
          <p className="error" role="alert">
            {t("errors.failed")} <button type="button" className="text-btn" onClick={() => setAttempt((n) => n + 1)}>{t("errors.retry")}</button>
          </p>
        )}
        {!shown && !failed && <p className="muted" role="status">{t("cash.wait")}</p>}
        {shown && (
          <>
            <Sheet plan={shown} crop={r.crop} notes={notes} onNote={onNote} />
            <Target plan={shown} r={r} notes={notes} onNote={onNote} />
            <Machines plan={shown} m={m} onMachine={onMachine} />
          </>
        )}
      </section>
      {shown && <Risk plan={shown} r={r} />}
    </>
  );
}

/** The weight in the unit that farmers sell this crop in. */
function useWeight(crop: string) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const unit = saleUnit(crop);
  return {
    show: (quintals: number) => num(quintals / unit.quintals >= 20 ? Math.round(quintals / unit.quintals) : quintals / unit.quintals),
    per: unit.quintals,
    name: t(`farm.unit.${unit.key}`),
    one: t(`farm.unitShort.${unit.key}`),
  };
}

function Sheet({ plan, crop, notes, onNote }: { plan: Plan; crop: string; notes: CropNotes; onNote: Props["onNote"] }) {
  const { t } = useTranslation();
  const w = useWeight(crop);
  const g = plan.guide;
  const sheet = notes.sheet;
  const add = (s: CropNotes["sheet"]) => Object.values(costSheet(s)).reduce((a, v) => a + v, 0);
  const sum = add(sheet);
  const typed = ITEMS.some((k) => (sheet[k] ?? "").trim());
  const used = ok(read(notes.cost, 0, 2000000));
  const still = g ? ITEMS.filter((k) => g.items[k] > 0 && sheet[k] === String(g.items[k])).length : 0;
  const put = (next: CropNotes["sheet"]) => onNote({ sheet: next, cost: add(next) ? String(add(next)) : "" });
  return (
    <details className="cash-part" id="cost-sheet">
      <summary>{t("cash.sheet")}{typed && `: ${money(sum)}`}</summary>
      <p className="muted">{t("cash.sheetText")}</p>
      <table className="cost-sheet">
        <thead>
          <tr>
            <th scope="col">{t("cash.itemHead")}</th>
            <th scope="col">{t("cash.mine")}</th>
            {g && <th scope="col" className="n">{t("cash.survey", { year: g.year })}</th>}
          </tr>
        </thead>
        <tbody>
          {ITEMS.map((k) => (
            <tr key={k}>
              <th scope="row">{t(`cash.item.${k}`)}{k === "family" && <small>{t("cash.familyHint")}</small>}</th>
              <td><Num bare id={`cost-${k}`} label={`${t(`cash.item.${k}`)}, ${t("cash.mine")}`} value={sheet[k] ?? ""} lo={0} hi={MOST} onChange={(v) => put({ ...sheet, [k]: v })} /></td>
              {g && <td className="n">{g.items[k] ? money(g.items[k]) : "–"}</td>}
            </tr>
          ))}
          <tr className="total">
            <th scope="row">{t("cash.total")}</th>
            <td>{money(sum)}</td>
            {g && <td className="n">{money(g.total)}</td>}
          </tr>
        </tbody>
      </table>
      <div className="action-row">
        {g && !typed && <button type="button" className="btn btn-ghost" onClick={() => put(Object.fromEntries(ITEMS.filter((k) => k !== "family" && g.items[k]).map((k) => [k, String(g.items[k])])))}>{t("cash.fill")}</button>}
        {typed && <button type="button" className="text-btn" onClick={() => put({})}>{t("cash.clear")}</button>}
      </div>
      {g && still > 0 && <p className="notice-line">{t("cash.still", { n: still, year: g.year })}</p>}
      {typed && used !== null && used !== sum && (
        <p className="notice-line">
          {t("cash.differs", { v: money(used), sum: money(sum) })} <button type="button" className="text-btn" onClick={() => onNote({ cost: String(sum) })}>{t("cash.useSum")}</button>
        </p>
      )}
      {g ? (
        <>
          <p className="muted small">{t("cash.surveyText", { farms: g.farms, year: g.year })} {t("cash.surveyYield", { theirs: w.show(g.quintals), mine: w.show(plan.usual_acre), unit: w.name })}</p>
          <SourceLine s={g.source} />
        </>
      ) : (
        <p className="muted small">{t("cash.noSurvey")}</p>
      )}
    </details>
  );
}

function Target({ plan, r, notes, onNote }: { plan: Plan; r: FarmResult; notes: CropNotes; onNote: Props["onNote"] }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const w = useWeight(r.crop);
  const x = plan.target;
  const reach = x && x.reached !== null ? (x.reached * 2 >= x.years! ? "most" : x.reached ? "few" : "none") : null;
  return (
    <>
      <h3>{t("cash.targetTitle")}</h3>
      {!plan.price && <p className="muted">{t("cash.noPrice")}</p>}
      {plan.price && (
        <div className="narrow">
          <Num id="target" label={t("cash.targetAsk")} value={notes.target} lo={1} hi={100000000} hint={t("cash.targetHint")} onChange={(v) => onNote({ target: v })} />
        </div>
      )}
      {x && (
        <div aria-live="polite">
          {!x.with_cost && <p className="notice-line">{t("cash.noCost")}</p>}
          <p><strong>{t(x.met ? "cash.met" : "cash.notMet", { now: money(x.now), acres: num(r.acres), want: money(x.want) })}</strong></p>
          {!x.met && (
            <dl className="levers">
              <dt>{t("cash.lever.harvest")}</dt>
              <dd>{t("cash.needHarvest", { need: w.show(x.quintals_acre), usual: w.show(x.usual_acre), unit: w.name, pct: x.more_pct })}</dd>
              <dt>{t("cash.lever.land")}</dt>
              <dd>{x.acres === null ? t("cash.needLandNever") : t("cash.needLand", { n: num(x.acres), acres: num(r.acres) })}</dd>
              <dt>{t("cash.lever.price")}</dt>
              <dd>{t("cash.needPrice", { need: money(x.price * w.per), now: money(x.price_now * w.per), unit: w.one })}</dd>
              {x.with_cost && (
                <>
                  <dt>{t("cash.lever.cost")}</dt>
                  <dd>{x.cost_acre === null ? t("cash.needCostNever") : t("cash.needCost", { need: money(x.cost_acre) })}</dd>
                </>
              )}
            </dl>
          )}
          {reach && <p className={x.met ? undefined : "notice-line"}>{t(`cash.reach.${reach}`, { n: x.reached, of: x.years })}</p>}
          {reach && <p className="muted small">{t("cash.reachNote")}</p>}
          {!x.met && (
            <p>
              {t("cash.others")} <a href="#compare">{t("cash.goCompare")}</a>{!SOWN_ONCE.includes(r.crop) && <>, <a href="#two-crops">{t("cash.goTwo")}</a></>}
            </p>
          )}
        </div>
      )}
    </>
  );
}

function Machines({ plan, m, onMachine }: { plan: Plan; m: MachineNotes; onMachine: Props["onMachine"] }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const x = plan.machine;
  return (
    <details className="cash-part">
      <summary>{t("cash.machineTitle")}</summary>
      <ul className="levels">
        {(["rent", "share", "own"] as const).map((k) => (
          <li key={k}><strong>{t(`cash.level.${k}`)}</strong><span>{t(`cash.levelText.${k}`)}</span></li>
        ))}
      </ul>
      {plan.guide && plan.guide.items.machine > 0 && <p>{t("cash.machineSurvey", { v: money(plan.guide.items.machine), year: plan.guide.year })}</p>}
      <p className="notice-line">{t("cash.beforeBuy")} <Link to="/news">{t("cash.schemes")}</Link></p>
      <h3>{t("cash.calc")}</h3>
      <p className="muted">{t("cash.calcText")}</p>
      <Choice legend={t("cash.kindAsk")} options={["tractor", "other"]} value={m.kind} k="cash.kind" onPick={(kind) => onMachine({ kind: kind as MachineNotes["kind"] })} />
      <div className="machine-form">
        <Num id="mc-price" label={t("cash.f.price")} value={m.price} lo={1} hi={20000000} onChange={(price) => onMachine({ price })} />
        <Num id="mc-rent" label={t("cash.f.rent")} value={m.rent} lo={1} hi={100000} onChange={(rent) => onMachine({ rent })} />
        <Num id="mc-run" label={t("cash.f.run")} value={m.run} lo={0} hi={100000} onChange={(run) => onMachine({ run })} />
        <Num id="mc-acres" label={t("cash.f.acres")} value={m.acres} lo={0.1} hi={20000} hint={t("cash.acresHint")} onChange={(acres) => onMachine({ acres })} />
        <Num id="mc-interest" label={t("cash.f.interest")} value={m.interest} lo={0} hi={40} placeholder="10" onChange={(interest) => onMachine({ interest })} />
      </div>
      {x && (
        <div aria-live="polite">
          <p><strong>{t(`cash.better.${x.better}`, { own: money(x.own), rent: money(x.rent) })}</strong></p>
          <p>{x.even_acres === null ? t("cash.evenNever") : t("cash.even", { n: num(Math.round(x.even_acres)) })} {x.farms !== null && t("cash.share", { n: x.farms })}</p>
          <table className="sums">
            <caption>{t("cash.year")}</caption>
            <tbody>
              {(["wear", "interest", "keep", "repair"] as const).map((k) => <tr key={k}><td>{t(`cash.part.${k}`, { n: k === "wear" ? x.life : num(x.interest_pct) })}</td><td className="n">{money(x.fixed[k])}</td></tr>)}
              <tr><td>{t("cash.part.run")}</td><td className="n">{money(x.run)}</td></tr>
              <tr className="total"><td>{t("cash.total")}</td><td className="n">{money(x.own)}</td></tr>
            </tbody>
          </table>
        </div>
      )}
      <p className="muted small">{t("cash.calcHow")}</p>
      {plan.machine_sources.map((s) => <SourceLine key={s.url} s={s} />)}
    </details>
  );
}

function Risk({ plan, r }: { plan: Plan; r: FarmResult }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const w = useWeight(r.crop);
  const cases = plan.cases;
  const kind = cases[0].net !== null ? "net" : "gross";
  const value = (c: Case) => c[kind];
  const top = Math.max(...cases.map((c) => Math.abs(value(c) ?? 0)), 1);
  const crop = t(`crops.${r.crop}`);
  const list = (cs: string[]) => cs.map((c) => t(`crops.${c}`)).join(", ");
  const s = plan.steps;
  const past = plan.seasons;
  const kinds = ["dry", "late", "wet", "heat"] as const;
  const insured = CASH.includes(r.crop) ? 5 : r.season === "Rabi" ? 1.5 : 2;
  const any = cases.length > 1;
  const cane = r.official_price?.kind === "frp";

  const why = (k: (typeof kinds)[number]) => {
    const x = past?.kinds[k];
    if (!past || !x) return null;
    return (
      <p className="muted">
        {t(`cash.since.${k}`, { of: past.of, years: x.years.map(season).join(", ") })}{" "}
        {x.pct < 0 ? t("cash.result", { pct: -x.pct, n: x.poor }) : t(x.poor ? "cash.resultNo" : "cash.resultFine", { n: x.poor })}{" "}
        {k === "heat" && x.also_dry ? t("cash.alsoDry", { n: x.also_dry }) : ""}
      </p>
    );
  };
  const todo: Record<(typeof kinds)[number], string[]> = {
    dry: s.dry
      ? [
          ...s.dry.steps.map((k) => t(`cash.step.${k}`)),
          ...(s.dry.resow ? [t("cash.resow", { pct: s.dry.resow })] : []),
          ...(s.dry.fodder ? [t("cash.fodder")] : []),
          ...(s.dry.then.length ? [t(r.season === "Kharif" ? "cash.then" : "cash.instead", { list: list(s.dry.then) })] : []),
        ]
      : [],
    late: [],
    wet: [...s.wet.steps.map((k) => t(`cash.step.${k}`)), ...(s.wet.feed ? [t("cash.feedAgain")] : [])],
    heat: (s.heat?.steps ?? []).map((k) => t(`cash.step.${k}`)),
  };
  const pages = { dry: s.dry?.pages, late: s.late?.pages, wet: s.wet.pages, heat: s.heat?.pages };
  const shown = kinds.filter((k) => k !== "late" || r.season === "Kharif");

  return (
    <section className="panel cash" id="farm-risk">
      <h2>{t("farm.parts.risk")}</h2>
      {any && <p>{t("cash.riskText", { acres: num(r.acres), district: t(`districts.${r.district}`) })}</p>}
      {!past && <p className="muted">{t("cash.riskNone")}</p>}
      {any && (
        <table className="cases">
          <thead>
            <tr>
              <th scope="col">{t("cash.caseHead")}</th>
              <th scope="col" className="n">{t("cash.harvestHead", { unit: w.name })}</th>
              {plan.price && <th scope="col" className="n">{t(`cash.moneyHead.${kind}`)}</th>}
              {plan.price && <th className="bar-col" aria-hidden="true" />}
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.kind} className={c.kind === "usual" ? "on" : ""}>
                <th scope="row">{t(`cash.case.${c.kind}`, { pct: plan.fall_pct })}</th>
                <td className="n">{w.show(c.quintals)}</td>
                {plan.price && <td className={value(c)! < 0 ? "n loss" : "n"}>{money(value(c)!)}</td>}
                {plan.price && <td className="bar-col" aria-hidden="true"><i className={value(c)! < 0 ? "loss" : ""} style={{ width: `${(100 * Math.abs(value(c)!)) / top}%` }} /></td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {plan.price && cases.some((c) => c.net !== null && c.net < 0) && <p className="notice-line">{t("cash.loss")}</p>}
      {any && plan.price && kind === "gross" && <p className="notice-line">{t("cash.noCost")} <a href="#farm-costs">{t("cash.sheet")}</a></p>}
      {past && plan.mostly_rain && <p>{t("cash.mostlyRain")}</p>}
      {any && <p className="muted small">{past && Object.values(past.kinds).some((x) => x.pct >= 0) && t("cash.asUsual")} {plan.years && t("cash.badNote", { bad: plan.bad_years, years: plan.years })} {cases.some((c) => c.kind === "price") && t("cash.fallNote")}</p>}

      <h3>{t("cash.todoTitle")}</h3>
      {shown.map((k) => {
        const x = past?.kinds[k];
        return (
          <details key={k} className="cash-part">
            <summary>
              {t(`cash.case.${k}`)}
              {x && <span>{x.pct < 0 ? t("cash.less", { pct: -x.pct }) : t("cash.noless")}</span>}
            </summary>
            {why(k)}
            {k === "late" && !s.late && <p>{t("cash.noLate", { crop })}</p>}
            {k === "late" && s.late && (
              <dl className="levers">
                {s.late.weeks.map((l) => (
                  <div key={l.weeks}>
                    <dt>{t("cash.weeks", { n: l.weeks })}<small>{t(`cash.about.${s.region === "konkan" ? "konkan" : "main"}.w${l.weeks}`)}</small></dt>
                    <dd>{t(`cash.do.${l.do === "keep" ? (l.or ? "keepOr" : l.early ? "early" : "keep") : l.do}`, { crop, list: list(l.with ?? l.to ?? l.or ?? []) })}</dd>
                  </div>
                ))}
              </dl>
            )}
            {k === "late" && s.late?.rare && <p className="muted">{t("cash.rare")}</p>}
            {k === "dry" && !todo.dry.length && <p>{t("cash.noDry")}</p>}
            {k === "heat" && !todo.heat.length && <p>{t(r.water === "rainfed" ? "cash.noHeatRain" : "cash.noHeat")}</p>}
            {todo[k].length > 0 && <ul>{todo[k].map((x) => <li key={x}>{x}</li>)}</ul>}
            {pages[k] && <SourceLine s={s.source} page={pages[k]![0] === pages[k]![1] ? pages[k]![0] : `${pages[k]![0]}–${pages[k]![1]}`} />}
          </details>
        );
      })}
      {plan.price && (
        <details className="cash-part">
          <summary>{cane ? t("cash.canePrice") : t("cash.case.price", { pct: plan.fall_pct })}</summary>
          {cane ? <p>{t("cash.caneText")}</p> : (
            <ul>
              <li>{t("cash.priceSteps.check")}</li>
              {r.official_price?.kind === "msp" && <li>{t("cash.priceSteps.gov")}</li>}
            </ul>
          )}
        </details>
      )}

      <div className="todo">
        <strong>{t("cash.coverTitle")}</strong>
        <ul>
          <li>{t("cash.insure", { pct: insured })} <Link to="/news">{t("cash.schemes")}</Link></li>
          {!SOWN_ONCE.includes(r.crop) && <li>{t("cash.spread")} <a href="#two-crops">{t("cash.goTwo")}</a></li>}
        </ul>
      </div>
      {any && <p className="notice-line">{t("cash.riskCaution")}</p>}
      <p className="muted small">{t("cash.planFrom", { district: t(`districts.${s.district}`) })}</p>
      {past && <SourceLine s={plan.weather_source} />}
    </section>
  );
}
