import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { myFarm, type CropChoice, type FarmBody, type FarmResult } from "./api";
import { money, read, saleUnit, SOWN_ONCE, type CropNotes } from "./farmText";
import { useUnits } from "./units";

const MOST = 3;
const THREE = ["low", "mid", "high"] as const;
const WATER = { low: "why.water.low", medium: "compare.water.medium", high: "why.water.high" };

/** An optional side-by-side view. It asks the server for the same plan as the main page, one per crop, so the figures always agree. */
export default function CompareCrops(p: {
  choices: CropChoice[];
  chosen: string;
  bodyFor: (crop: string) => FarmBody | null;
  notesFor: (crop: string) => CropNotes;
  onNote: (crop: string, next: Partial<CropNotes>) => void;
  onChoose: (crop: string) => void;
}) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState<string[]>([]);
  const [plans, setPlans] = useState<Record<string, FarmResult>>({});
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  // A new district, season or water source can drop a crop from the list.
  const crops = picked.flatMap((c) => p.choices.find((x) => x.crop === c) ?? []);
  const bodies = crops.flatMap((c) => p.bodyFor(c.crop) ?? []);
  const key = open && crops.length > 1 && bodies.length === crops.length ? JSON.stringify(bodies) : "";

  useEffect(() => {
    if (!key) {
      setPlans({});
      setFailed(false);
      return;
    }
    let stale = false;
    const wait = setTimeout(() => {
      Promise.all((JSON.parse(key) as FarmBody[]).map(myFarm))
        .then((rs) => {
          if (stale) return;
          setPlans(Object.fromEntries(rs.map((r) => [r.crop, r])));
          setFailed(false);
        })
        .catch(() => {
          if (stale) return;
          setPlans({});
          setFailed(true);
        });
    }, 350);
    return () => {
      stale = true;
      clearTimeout(wait);
    };
  }, [key, attempt]);

  if (p.choices.length < 2) return null;

  const toggle = (c: string) =>
    setPicked(crops.some((x) => x.crop === c) ? crops.map((x) => x.crop).filter((x) => x !== c) : [...crops.map((x) => x.crop), c]);
  const ready = key !== "" && crops.every((c) => plans[c.crop]);
  const rows = ready ? crops.map((c) => ({ c, r: plans[c.crop], unit: saleUnit(c.crop), notes: p.notesFor(c.crop) })) : [];
  type Row = (typeof rows)[number];

  const amount = (r: Row, quintals: number) => {
    const v = quintals / r.unit.quintals;
    return num(v >= 20 ? Math.round(v) : v);
  };
  /** Crops can only be called better or worse when each has the same kind of figure. */
  const kind = rows.every((x) => x.r.income?.net) ? "net" : "gross";
  const best = (k: "low" | "mid") => {
    if (!rows.length || !rows.every((x) => x.r.income)) return null;
    const by = [...rows].sort((a, b) => b.r.income![kind]![k] - a.r.income![kind]![k]);
    return by[0].r.income![kind]![k] > by[1].r.income![kind]![k] ? by[0].c.crop : null;
  };
  const [mid, low] = [best("mid"), best("low")];
  const mixed = rows.some((x) => x.r.income?.own_price) && rows.some((x) => x.r.income && !x.r.income.own_price);

  const line = (title: string, cell: (x: Row) => React.ReactNode, hint?: string) => (
    <tbody key={title}>
      <tr className="what"><th colSpan={rows.length} scope="rowgroup">{title}{hint && <small>{hint}</small>}</th></tr>
      <tr>{rows.map((x) => <td key={x.c.crop}>{cell(x)}</td>)}</tr>
    </tbody>
  );
  const three = (v: Record<(typeof THREE)[number], number>) => (
    <dl>
      {THREE.map((k) => <div key={k}><dt>{t(`compare.${k}`)}</dt><dd className={v[k] < 0 ? "loss" : ""}>{money(v[k])}</dd></div>)}
    </dl>
  );
  const input = (x: Row, field: "price" | "cost", hi: number, placeholder: string, label: string) => (
    <input
      inputMode="decimal"
      autoComplete="off"
      aria-label={`${t(`crops.${x.c.crop}`)}: ${label}`}
      aria-invalid={Number.isNaN(read(x.notes[field], field === "price" ? 1 : 0, hi) ?? 0)}
      value={x.notes[field]}
      placeholder={placeholder}
      onChange={(e) => p.onNote(x.c.crop, { [field]: e.target.value })}
    />
  );

  return (
    <section className="panel compare" id="compare">
      <h2>{t("compare.title")}</h2>
      <p className="muted">{t("compare.text")}</p>
      {!open && <button type="button" className="btn btn-ghost" onClick={() => setOpen(true)}>{t("compare.open")}</button>}
      {open && (
        <>
          <fieldset className="chips compare-pick">
            <legend className="sr">{t("compare.title")}</legend>
            {p.choices.map((c) => {
              const on = crops.some((x) => x.crop === c.crop);
              return (
                <label key={c.crop} className={on ? "chip on" : "chip"}>
                  <input type="checkbox" checked={on} disabled={!on && crops.length >= MOST} onChange={() => toggle(c.crop)} />
                  {t(`crops.${c.crop}`)}
                </label>
              );
            })}
          </fieldset>
          {crops.length < 2 && <p className="muted" role="status">{t("compare.pick")}</p>}
          {crops.length >= MOST && <p className="muted small" role="status">{t("compare.full")}</p>}
          {crops.length > 1 && bodies.length < crops.length && <p className="status" role="status">{t("farm.needAcres")}</p>}
          {failed && (
            <p className="error" role="alert">
              {t("errors.failed")} <button type="button" className="text-btn" onClick={() => setAttempt((n) => n + 1)}>{t("errors.retry")}</button>
            </p>
          )}
          {ready && (
            <>
              <table>
                <thead>
                  <tr>{rows.map((x) => <th key={x.c.crop} scope="col">{t(`crops.${x.c.crop}`)}</th>)}</tr>
                </thead>
                {line(t("compare.fit"), (x) => t(`fit.${x.c.fit}`))}
                {line(t("compare.waterHead"), (x) => t(WATER[x.c.water_need]))}
                {line(
                  t("compare.steady"),
                  (x) => (x.c.good_years === null || x.c.standing || !x.c.years_10 ? t("compare.noRecord") : t("compare.years", { good: x.c.good_years, total: x.c.years_10 })),
                  t("compare.steadyHint")
                )}
                {line(t("compare.harvest", { acres: rows[0].r.acres }), (x) => (
                  <>
                    {t("results.range", { low: amount(x, x.r.quintals.low), high: amount(x, x.r.quintals.high) })}{" "}
                    {t(`farm.unit.${["cotton", "rice"].includes(x.c.crop) ? x.c.crop : x.unit.key}`)}
                  </>
                ))}
                {line(
                  t("compare.price"),
                  (x) => (
                    <>
                      {input(x, "price", 200000 * x.unit.quintals, x.r.official_price ? money(x.r.official_price.rs * x.unit.quintals) : "₹", t("compare.price"))}
                      <small>
                        {t("compare.per", { unit: t(`farm.unitShort.${x.unit.key}`) })}{" "}
                        {t(x.r.income?.own_price ? "compare.yours" : x.r.official_price ? "compare.gov" : "compare.typePrice")}
                      </small>
                    </>
                  ),
                  t("compare.priceHint")
                )}
                {line(t("farm.cost"), (x) => input(x, "cost", 2000000, "₹", t("farm.cost")))}
                {line(t("farm.sales"), (x) => (x.r.income ? three(x.r.income.gross) : t("compare.needPrice")))}
                {line(t("farm.left"), (x) => (x.r.income?.net ? three(x.r.income.net) : t(x.r.income ? "compare.needCost" : "compare.needPrice")))}
                <tbody>
                  <tr>
                    {rows.map((x) => (
                      <td key={x.c.crop}>
                        {x.c.crop === p.chosen ? (
                          <strong>{t("compare.inPlan")}</strong>
                        ) : (
                          <button type="button" className="text-btn" onClick={() => p.onChoose(x.c.crop)}>{t("compare.choose")}</button>
                        )}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
              {(mid || low) && (
                <p role="status">
                  <strong>
                    {mid && t(`compare.best.${kind}.mid`, { crop: t(`crops.${mid}`) })}{" "}
                    {low && t(`compare.best.${kind}.low`, { crop: t(`crops.${low}`) })}
                  </strong>
                </p>
              )}
              {kind === "gross" && <p className="notice-line">{t(rows.every((x) => x.r.income) ? "compare.addCosts" : "compare.addPrice")}</p>}
              {mixed && <p className="notice-line">{t("compare.mixed")}</p>}
              {crops.some((c) => SOWN_ONCE.includes(c.crop)) && <p className="notice-line">{t("compare.trees")}</p>}
              <p className="muted small">{t("compare.caution")}</p>
            </>
          )}
        </>
      )}
    </section>
  );
}
