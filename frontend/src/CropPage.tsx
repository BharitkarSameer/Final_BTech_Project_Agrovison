import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router-dom";
import AnalyzePanel from "./AnalyzePanel";
import { cropDetail, fetchMeta, type CropDetail } from "./api";
import { useUnits } from "./units";
import YieldChart from "./YieldChart";

/** Crops whose official weight is not the weight a farmer sells. */
const WEIGHT_NOTE = ["cotton", "rice"];

export default function CropPage() {
  const { t } = useTranslation();
  const { district = "", season = "", crop = "" } = useParams();
  const [params] = useSearchParams();
  const water = params.get("water") ?? "limited";
  const ph = params.get("ph") ?? "";
  const [d, setD] = useState<CropDetail | null>(null);
  const [advice, setAdvice] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    let stale = false;
    setD(null);
    setError(false);
    cropDetail(district, crop, season)
      .then((r) => !stale && setD(r))
      .catch(() => !stale && setError(true));
    fetchMeta().then((m) => setAdvice(m.advice)).catch(() => undefined);
    return () => {
      stale = true;
    };
  }, [district, season, crop]);

  const back = `/recommend?${new URLSearchParams({ district, season, water, ...(ph ? { ph } : {}) })}`;
  const tooDry = water === "rainfed" && d?.water_need === "high";
  return (
    <>
      <p className="back"><Link to={back}>← {t("crop.back")}</Link></p>
      {error && <p className="error">{t("crop.missing")}</p>}
      {d && <Detail d={d} tooDry={tooDry} />}
      {d && !tooDry && (
        <section className="panel">
          <h2>{t("crop.mineTitle")}</h2>
          <p className="muted">{t("crop.mineText")}</p>
          <Link className="btn" to={`/farm?${new URLSearchParams({ district, season, water, crop, ...(ph ? { ph } : {}) })}`}>{t("crop.mineLink")}</Link>
        </section>
      )}
      {d && advice && !tooDry && (
        <section className="panel">
          <h2>{t("analyze.title")}</h2>
          <p className="muted">{t("analyze.intro")}</p>
          <AnalyzePanel context={{ district, crop, season, water, ph: ph ? Number(ph) : null }} />
        </section>
      )}
    </>
  );
}

function Detail({ d, tooDry }: { d: CropDetail; tooDry: boolean }) {
  const { t } = useTranslation();
  const u = useUnits();
  const unit = u.forCrop(d.yield);
  const field = d.tier === "field";
  const range = field && !d.standing;
  return (
    <>
      <header className="page-head">
        <h1>{t(`crops.${d.crop}`)}</h1>
        <p>{t(`districts.${d.district}`)} · {t(`seasons.${d.season}`)}</p>
      </header>
      {tooDry && <p className="notice-line">{t("crop.tooDry", { pct: Math.round(d.irr_share * 100) })}</p>}

      <section className="panel estimate">
        <div>
          <p className="muted">{t(field ? "crop.expect" : "crop.expectState")}</p>
          <p className="big">
            {range
              ? t("results.range", { low: unit.text(d.low), high: unit.text(d.high) })
              : t("results.about", { value: unit.text(d.yield) })}{" "}
            <span>{unit.unit}</span>
          </p>
          <p className="muted small">
            {range ? t("crop.metric", { low: u.num(d.low), high: u.num(d.high) }) : `${u.num(d.yield)} ${t("units.kgHa")}`}
          </p>
        </div>
        <div className="estimate-notes">
          <p>
            {d.standing
              ? t("crop.howStanding")
              : field
              ? t("crop.how", { n: d.years_used, from: d.period[0], to: d.period[1], mean: unit.text(d.yield), unit: unit.unit })
              : t("crop.howState", { n: d.years_used, low: unit.text(d.low), high: unit.text(d.high) })}
          </p>
          {range && d.typical_error_pct !== null && <p>{t("crop.error", { pct: Math.round(d.typical_error_pct) })}</p>}
          {WEIGHT_NOTE.includes(d.crop) && <p>{t(`crop.weight.${d.crop}`)}</p>}
          {field && <p>{t("crop.farm")}</p>}
        </div>
      </section>

      <section className="panel"><YieldChart d={d} /></section>

      <section className="facts">
        <Fact
          label={t("crop.area")}
          value={`${u.num(Math.round(d.area_ha))} ${t("units.ha")}`}
          note={t(field ? "crop.areaNote" : "crop.areaNoteCensus")}
        />
        {d.area_trend_pct !== null && (
          <Fact
            label={t("crop.trend")}
            value={`${d.area_trend_pct > 0 ? "+" : ""}${d.area_trend_pct}%`}
            note={t("crop.trendNote")}
          />
        )}
        {field && <Fact label={t("crop.state")} value={`${unit.text(d.state_yield)} ${unit.unit}`} note={t("crop.stateNote")} />}
        {d.years_10 ? <Fact label={t("crop.good")} value={`${d.good_years} / ${d.years_10}`} note={t("crop.goodNote")} /> : null}
        <Fact label={t("crop.irr")} value={`${Math.round(d.irr_share * 100)}%`} note={t("crop.irrNote")} />
        {d.ph_range && (
          <Fact
            label={t("crop.ph")}
            value={`${d.ph_range[1]} – ${d.ph_range[2]}`}
            note={t("crop.phNote", { lo: d.ph_range[0], hi: d.ph_range[3] })}
          />
        )}
      </section>
      <p className="notice-line">
        {t("crop.source")} <Link to="/data">{t("results.cautionLink")}</Link>
      </p>
    </>
  );
}

function Fact({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <article>
      <span>{label}</span>
      <strong>{value}</strong>
      <p>{note}</p>
    </article>
  );
}
