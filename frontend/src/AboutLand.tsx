import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { farmLand, farmLandProgress, farmLandYears, type Land, type LandSeason, type LandYears } from "./api";
import { useDates } from "./farmText";
import { acresOf } from "./FieldMap";
import SourceLine from "./SourceLine";
import { useUnits } from "./units";

const SEASONS: LandSeason[] = ["summer", "monsoon", "winter"];
const STARTS = { summer: "04-01", monsoon: "09-25", winter: "12-10" };
const WAIT = 2000; // ms after the last corner, so a half drawn field is not read
const HAND = ["light", "medium", "heavy"];

/** What is known about the marked land before anything is sown: rain, slope, water nearby and the seasons since 2018. */
export default function AboutLand({ corners, soil, onSoil }: { corners: [number, number][]; soil: string; onSoil: (s: string) => void }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const d = useDates();
  const [land, setLand] = useState<Land | null>(null);
  const [years, setYears] = useState<LandYears | null>(null);
  const [failed, setFailed] = useState({ land: false, years: "" });
  const [at, setAt] = useState<{ pct: number; left: number | null } | null>(null);
  const [again, setAgain] = useState(0);
  const key = JSON.stringify(corners);
  const size = corners.length >= 3 ? acresOf(corners) : 0;
  const ready = size >= 0.25 && size <= 50;

  useEffect(() => {
    setLand(null);
    setYears(null);
    setFailed({ land: false, years: "" });
    setAt(null);
    if (!ready) return;
    let live = true;
    let poll = 0;
    const start = window.setTimeout(() => {
      const began = Date.now();
      setAt({ pct: 0, left: null });
      farmLand(corners)
        .then((r) => live && setLand(r))
        .catch(() => live && setFailed((x) => ({ ...x, land: true })));
      farmLandYears(corners)
        .then((r) => live && setYears(r))
        .catch((e) => live && setFailed((x) => ({ ...x, years: (e as Error).message === "field.cloud" ? "cloud" : "failed" })))
        .finally(() => {
          window.clearInterval(poll);
          if (live) setAt(null);
        });
      poll = window.setInterval(() => {
        farmLandProgress(corners)
          .then(({ done, of }) => {
            if (!live || !of) return;
            const part = done / of;
            const left = done >= 5 ? Math.ceil((((Date.now() - began) / 1000) * (1 - part)) / part) : null;
            setAt((x) => x && { pct: Math.min(99, Math.round(part * 100)), left });
          })
          .catch(() => undefined); // only the bar
      }, 1500);
    }, WAIT);
    return () => {
      live = false;
      window.clearTimeout(start);
      window.clearInterval(poll);
    };
  }, [key, again]);

  if (!ready) return null;
  const far = (m: number) => (m >= 1000 ? t("land.km", { n: num(Math.round(m / 100) / 10) }) : t("land.m", { n: m }));
  const { slope, water, rain } = land ?? {};
  const count = years?.count;
  const all = years ? [...new Set(years.rows.map((r) => r.year))].sort() : [];
  const span = all.length ? Array.from({ length: all[all.length - 1] - all[0] + 1 }, (_, i) => all[0] + i) : [];
  const mm = (y: number) => rain?.rows.find((r) => r.year === y)?.mm;
  const most = Math.max(1, ...span.map((y) => mm(y) ?? 0));

  return (
    <div className="about-land">
      <h3>{t("land.title")}</h3>

      {!years && !failed.years && (
        <div className="land-wait" role="status">
          <div className="land-bar" role="progressbar" aria-label={t("land.reading")} aria-valuemin={0} aria-valuemax={100} aria-valuenow={at?.pct ?? 0}><i style={{ width: `${Math.max(3, at?.pct ?? 0)}%` }} /></div>
          <p className="muted small">
            {at?.pct ? t("land.progress", { pct: at.pct }) : t("land.reading")}{" "}
            {at?.left ? t("land.left", { n: at.left }) : ""}
          </p>
        </div>
      )}
      {failed.years && (
        <p className="error" role="alert">
          {t(`land.${failed.years}`)} <button type="button" className="text-btn" onClick={() => setAgain(again + 1)}>{t("land.again")}</button>
        </p>
      )}

      {years && count && (
        <section>
          <h4>{t("land.pastTitle")}</h4>
          {years.finding && <p><strong>{t(`land.find.${years.finding}.say`)}</strong> {t(`land.find.${years.finding}.do`)}</p>}
          <div className="land-years">
            <table>
              <caption className="muted small">{t("land.gridTitle")}</caption>
              <thead>
                <tr><td />{span.map((y) => <th key={y} scope="col"><span className="wide">{y}</span><span className="narrow" aria-hidden="true">{`’${String(y).slice(2)}`}</span></th>)}</tr>
              </thead>
              <tbody>
                {SEASONS.map((s) => (
                  <tr key={s}>
                    <th scope="row">{t(`land.season.${s}`)}<small>{t(`land.months.${s}`)}</small></th>
                    {span.map((y) => {
                      const r = years.rows.find((x) => x.year === y && x.season === s);
                      const state = r?.state ?? (Date.parse(`${y}-${STARTS[s]}`) > Date.now() ? "later" : "none");
                      const say = t(`land.state.${state}`);
                      return <td key={y}><i className={`cell ${state}`} role="img" aria-label={say} title={say} /></td>;
                    })}
                  </tr>
                ))}
                {rain && (
                  <tr className="land-rain">
                    <th scope="row">{t("land.rainRow")}<small>{t("land.rainUnit")}</small></th>
                    {span.map((y) => {
                      const v = mm(y);
                      return <td key={y}>{v !== undefined && <><i style={{ height: `${Math.round((v / most) * 40) + 2}px` }} /><span>{v}</span></>}</td>;
                    })}
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="legend">
            {(["green", "thin", "bare", "none"] as const).map((k) => <span key={k}><i className={`cell ${k}`} />{t(`land.state.${k}`)}</span>)}
          </p>
          <p>{SEASONS.filter((s) => count[s].of).map((s) => t(`land.counted.${s}`, { n: count[s].green, of: count[s].of })).join(" ")}</p>
          {years.latest && <p>{t(`land.latest.${years.latest.class}`, { season: t(`land.when.${years.latest.season}`, { y: years.latest.year, next: years.latest.year + 1 }), of: years.latest.of })}</p>}
          <p className="notice-line">{t("land.pastLimit")}</p>
        </section>
      )}

      {!land && !failed.land && <p className="muted small" role="status">{t("land.quick")}</p>}
      {failed.land && <p className="error">{t("land.failed")}</p>}
      {land && (
        <div className="land-facts">
          {rain && (
            <section>
              <h4>{t("land.rainTitle")}</h4>
              <p>{t("land.rainUsual", { mm: rain.usual, years: rain.years, dry: rain.driest.mm, dryYear: rain.driest.year, wet: rain.wettest.mm, wetYear: rain.wettest.year })}</p>
              {rain.this && <p>{t(Math.abs(rain.this.pct) < 10 ? "land.rainThisUsual" : rain.this.pct < 0 ? "land.rainThisLess" : "land.rainThisMore", { year: rain.this.year, mm: rain.this.mm, pct: Math.abs(rain.this.pct) })}</p>}
              <p className="muted small">{t("land.rainLimit")}</p>
            </section>
          )}
          {rain && (
            <section>
              <h4>{t("land.spellTitle")}</h4>
              <p>
                <strong>{t(rain.spells ? "land.spells" : "land.noSpells", { n: rain.spells, of: rain.years, days: rain.spell_days })}</strong>{" "}
                {rain.longest.spell_from && t("land.longest", { days: rain.longest.spell, from: d.full(rain.longest.spell_from) })}
              </p>
              {rain.spells >= 3 && <p>{t("land.spellDo")}</p>}
              {rain.dry_half && <p>{t("land.dryHalf", rain.dry_half)}</p>}
            </section>
          )}
          {slope && (
            <section>
              <h4>{t("land.slopeTitle")}</h4>
              <p>
                <strong>{t(`land.slope.${slope.class}`, { pct: num(slope.pct) })}</strong>{" "}
                {slope.falls && t("land.falls", { to: t(`land.dir.${slope.falls}`) })}
              </p>
              <p>{t(`land.slopeDo.${slope.class}`)}</p>
              <p className="muted small">{t("land.slopeLimit", { n: slope.height })}</p>
            </section>
          )}
          {water && (
            <section>
              <h4>{t("land.waterTitle")}</h4>
              <p>
                {water.all_year
                  ? t("land.waterAll", { far: far(water.all_year.m), to: t(`land.dir.${water.all_year.to}`) })
                  : t(water.some ? "land.waterNoAll" : "land.waterNone", { far: far(water.within_m) })}{" "}
                {water.some && (!water.all_year || water.some.m < water.all_year.m) && t("land.waterSome", { far: far(water.some.m), to: t(`land.dir.${water.some.to}`) })}
              </p>
              <p className="muted small">{t("land.waterLimit")}</p>
            </section>
          )}
          <section className="land-hand">
            <h4>{t("land.handTitle")}</h4>
            <p>{t("land.handWhy")}</p>
            <ol>{[1, 2, 3].map((n) => <li key={n}>{t(`land.hand${n}`)}</li>)}</ol>
            <div className="action-row" role="group" aria-label={t("land.handAsk")}>
              {HAND.map((s) => <button key={s} type="button" className={soil === s ? "btn" : "btn btn-ghost"} aria-pressed={soil === s} onClick={() => onSoil(s)}>{t(`land.ribbon.${s}`)}</button>)}
            </div>
            {soil && <p className="muted small" role="status">{t("land.handSaved", { soil: t(`road.soils.${soil}`) })}</p>}
          </section>
        </div>
      )}
      {land && (
        <details className="land-sources">
          <summary>{t("land.sources")}</summary>
          {Object.entries(land.sources).map(([k, s]) => <SourceLine key={k} s={s} />)}
          <p className="muted small">{t("land.checked")}</p>
        </details>
      )}
    </div>
  );
}
