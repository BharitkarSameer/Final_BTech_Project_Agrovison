import type { TFunction } from "i18next";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { RankedCrop, Recommendation, Satellite, Soil } from "./api";
import { useUnits } from "./units";

const SHOWN = 5;

export default function Results({ r }: { r: Recommendation }) {
  const { t } = useTranslation();
  const [all, setAll] = useState(false);
  const query = new URLSearchParams({ water: r.water, ...(r.ph ? { ph: String(r.ph) } : {}) }).toString();
  const shown = all ? r.crops : r.crops.slice(0, SHOWN);

  return (
    <>
      <div className="results-head">
        <h2>{t("results.title", { district: t(`districts.${r.district}`), season: t(`seasons.${r.season}`) })}</h2>
        <p className="muted">{t("results.intro", { from: r.period[0], to: r.period[1] })}</p>
      </div>

      {r.crops.length === 0 && (
        <div className="panel">
          <h3>{t("results.emptyTitle")}</h3>
          <p className="muted">{t(r.needs_irrigation.length ? "results.emptyWater" : "results.emptyData")}</p>
        </div>
      )}

      <ol className="crop-list">
        {shown.map((c, i) => (
          <CropCard key={c.crop} c={c} rank={i + 1} query={query} />
        ))}
      </ol>
      {r.crops.length > SHOWN && (
        <button type="button" className="btn btn-ghost btn-block" onClick={() => setAll((v) => !v)}>
          {all ? t("results.less") : t("results.more", { n: r.crops.length - SHOWN })}
        </button>
      )}

      {r.needs_irrigation.length > 0 && (
        <div className="panel">
          <h3>{t("results.needTitle")}</h3>
          <p className="muted">{t("results.needText")}</p>
          <p className="chips">
            {r.needs_irrigation.map((id) => (
              <Link
                key={id}
                className="chip"
                to={`/crop/${encodeURIComponent(r.district)}/${r.season}/${id}?water=rainfed`}
              >
                {t(`crops.${id}`)}
              </Link>
            ))}
          </p>
        </div>
      )}

      {(r.satellite || r.soil) && (
        <div className={r.satellite && r.soil ? "split" : ""}>
          {r.satellite && <SeasonSignal s={r.satellite} />}
          {r.soil && <SoilPanel s={r.soil} />}
        </div>
      )}

      <p className="notice-line">
        {t("results.caution")} <Link to="/data">{t("results.cautionLink")}</Link>
      </p>
    </>
  );
}

function CropCard({ c, rank, query }: { c: RankedCrop; rank: number; query: string }) {
  const { t } = useTranslation();
  const u = useUnits();
  const unit = u.forCrop(c.yield);
  return (
    <li className="crop-card">
      <div className="crop-main">
        <p className="crop-top">
          <span className="rank">{rank}</span>
          <span className={`fit fit-${c.fit}`}>{t(`fit.${c.fit}`)}</span>
        </p>
        <h3>{t(`crops.${c.crop}`)}</h3>
        <p className="crop-yield">
          <strong>
            {c.tier === "field" && !c.standing
              ? t("results.range", { low: unit.text(c.low), high: unit.text(c.high) })
              : t("results.about", { value: unit.text(c.yield) })}
          </strong>{" "}
          {unit.unit}
        </p>
        <p className="muted small">
          {c.tier === "field" ? !c.standing && t("results.typical", { value: unit.text(c.yield) }) : t("results.typicalState")}
        </p>
        <Link className="more-link" to={`/crop/${encodeURIComponent(c.district)}/${c.season}/${c.crop}?${query}`}>
          {t("results.open")}
        </Link>
      </div>
      <ul className="why">
        {reasons(c, t, u.num).map((x) => (
          <li key={x.text} className={x.warn ? "warn" : ""}>{x.text}</li>
        ))}
      </ul>
    </li>
  );
}



/** Plain sentences built from the same figures that set the score. */
function reasons(c: RankedCrop, t: TFunction, num: (v: number) => string) {
  const out: { text: string; warn?: boolean }[] = [];
  const pct = c.share * 100;
  const area = { area: num(Math.round(c.area_ha)), pct: pct < 1 ? "<1" : Math.round(pct) };
  if (c.tier === "field") {
    out.push({ text: t(c.season === "Annual" ? "why.areaAnnual" : "why.area", area) });
    const diff = Math.round((c.yield / c.state_yield - 1) * 100);
    out.push(
      Math.abs(diff) < 5
        ? { text: t("why.yieldSame") }
        : { text: t(diff > 0 ? "why.yieldAbove" : "why.yieldBelow", { pct: Math.abs(diff) }), warn: diff <= -15 }
    );
    if (c.years_10 && c.good_years !== null) {
      out.push({
        text: t("why.stable", { good: c.good_years, total: c.years_10 }),
        warn: c.good_years / c.years_10 < 0.7,
      });
    }
    if (c.standing) out.push({ text: t("why.standing"), warn: true });
  } else {
    out.push({ text: t("why.areaCensus", area) }, { text: t("why.noDistrict"), warn: true });
  }
  out.push({
    text: t(`why.water.${c.water_need}`, { pct: Math.round(c.irr_share * 100) }),
    warn: c.parts.water < 100,
  });
  if (c.area_trend_pct !== null && c.area_trend_pct <= -30) {
    out.push({ text: t("why.shrinking", { pct: -c.area_trend_pct }), warn: true });
  }
  if (c.ph_check) out.push({ text: t(`why.ph.${c.ph_check}`), warn: c.ph_check === "outside" });
  if (c.tier === "field" && c.evidence === "moderate") {
    out.push({ text: t("why.thin", { n: c.years_used }), warn: true });
  }
  return out;
}

function SeasonSignal({ s }: { s: Satellite }) {
  const { t } = useTranslation();
  const rows = Object.entries(s.history);
  const max = Math.max(...rows.map(([, v]) => v));
  return (
    <section className="panel">
      <h3>{t(`sat.${s.class}`, { year: s.year })}</h3>
      <p className="muted">
        {t("sat.text", { pct: `${s.pct > 0 ? "+" : ""}${Math.round(s.pct)}`, swing: Math.round(s.usual_swing_pct) })}
      </p>
      <div className="columns" role="img" aria-label={t("sat.chart", { list: rows.map(([y, v]) => `${y}: ${v}`).join(", ") })}>
        {rows.map(([y, v]) => (
          <div key={y} title={`${y}: ${v.toFixed(2)}`}>
            <i style={{ height: `${(v / max) * 88}px` }} className={Number(y) === s.year ? "now" : ""} />
            <span>’{y.slice(2)}</span>
          </div>
        ))}
      </div>
      <p className="muted small">{t("sat.note")}</p>
    </section>
  );
}

function SoilPanel({ s }: { s: Soil }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const levels = ["low", "medium", "high"] as const;
  return (
    <section className="panel">
      <h3>{t("soil.title")}</h3>
      <p className="muted">{t("soil.text", { samples: num(s.samples), cycle: s.cycle })}</p>
      <p className="legend">
        {levels.map((l) => (
          <span key={l}><i className={`seg-${l}`} />{t(`soil.${l}`)}</span>
        ))}
      </p>
      {(["N", "P", "K", "OC"] as const).map((k) => (
        <div className="soil-row" key={k}>
          <span>{t(`soil.${k}`)}</span>
          <div className="segments" role="img" aria-label={levels.map((l, i) => `${t(`soil.${l}`)} ${s[k][i]}%`).join(", ")}>
            {levels.map((l, i) =>
              s[k][i] > 0 ? (
                <b key={l} className={`seg-${l}`} style={{ flexGrow: s[k][i] }} title={`${t(`soil.${l}`)}: ${s[k][i]}%`}>
                  {s[k][i] >= 14 ? `${s[k][i]}%` : ""}
                </b>
              ) : null
            )}
          </div>
        </div>
      ))}
      <p className="muted small">{t("soil.note")}</p>
    </section>
  );
}
