import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";
import { PLAN_KEY, predictYieldsBatch } from "./api";
import AnalyzePanel from "./AnalyzePanel";
import Chart3D from "./Chart3D";
import { PageHeader } from "./SiteChrome";

type Rec = { crop: string; confidence_pct: number; emoji?: string; season?: string; info?: string };

export default function YieldsCompare() {
  const { t } = useTranslation();
  const loc = useLocation();
  const [plan, setPlan] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [batch, setBatch] = useState<any>(null);

  useEffect(() => {
    const fromNav = (loc.state as any) || null;
    if (fromNav?.recommendations) {
      setPlan(fromNav);
      sessionStorage.setItem(PLAN_KEY, JSON.stringify(fromNav));
      return;
    }
    const raw = sessionStorage.getItem(PLAN_KEY);
    if (raw) setPlan(JSON.parse(raw));
  }, [loc.state]);

  useEffect(() => {
    if (!plan?.recommendations?.length) return;
    let cancelled = false;
    (async () => {
      setBusy(true);
      setError(null);
      try {
        const yieldCrops = new Set([
          "sugarcane",
          "grapes",
          "onion",
          "jowar",
          "bajra",
          "wheat",
          "maize",
          "soybean",
          "chickpea",
          "rice",
          "tomato",
          "groundnut",
          "cotton",
        ]);
        const crops = plan.recommendations.map((r: Rec) => r.crop).filter((c: string) => yieldCrops.has(c));
        if (!crops.length) {
          setError(t("yield.noYieldCrops"));
          setBusy(false);
          return;
        }
        const data = await predictYieldsBatch(plan.lat, plan.lon, crops, plan.season || "Kharif");
        if (!cancelled) setBatch(data);
      } catch (e: any) {
        if (!cancelled) setError(e.message);
      } finally {
        if (!cancelled) setBusy(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [plan]);

  if (!plan) {
    return (
      <>
        <PageHeader
          kicker={t("compare.kicker")}
          title={t("compare.emptyTitle")}
          text={t("compare.emptyText")}
        />
        <Link className="btn" to="/recommend">{t("compare.go")}</Link>
      </>
    );
  }

  const recs: Rec[] = plan.recommendations || [];
  const fields = plan.fields || {};
  const yields = batch?.yields || [];

  return (
    <>
      <PageHeader
        kicker={t("compare.kicker")}
        title={t("compare.title")}
        text={t("compare.text", {
          where: plan.district ? `${t(`districts.${plan.district}`, { defaultValue: plan.district })} · ` : "",
          lat: Number(plan.lat).toFixed(4),
          lon: Number(plan.lon).toFixed(4),
          season: t(`seasons.${plan.season}`, { defaultValue: plan.season }),
        })}
      />
      <p className="muted">{t("compare.hint")}</p>

      {busy && <p className="status">{t("compare.busy", { count: recs.length })}</p>}
      {error && <p className="error">{error}</p>}

      {yields.length > 0 && (
        <>
          <section className="panel">
            <h2>{t("compare.chartTitle")}</h2>
            <Chart3D
              bars={yields.map((y: any) => ({
                label: t(`crops.${y.crop}`, { defaultValue: y.crop }),
                value: y.yield_kg_ha,
              }))}
              unit=" kg/ha"
            />
          </section>
          <div className="result-grid">
            {yields.map((y: any) => {
              const rec = recs.find((r) => r.crop === y.crop);
              return (
                <article className="panel" key={y.crop}>
                  <div className="panel-top">
                    <h2>{t(`crops.${y.crop}`, { defaultValue: y.crop })}</h2>
                    {rec ? <span className="src api">{t("compare.suit", { pct: rec.confidence_pct })}</span> : null}
                  </div>
                  <p className="result-stat">
                    {Math.round(y.yield_kg_ha).toLocaleString()} {y.unit}
                  </p>
                  <p className="muted">
                    {t("yield.interval")} {y.interval_80pct?.[0]} – {y.interval_80pct?.[1]} · {t(`seasons.${y.season}`, { defaultValue: y.season })}
                  </p>
                  <AnalyzePanel
                    context={{
                      lat: plan.lat,
                      lon: plan.lon,
                      district: plan.district,
                      crop: y.crop,
                      season: y.season,
                      yield_kg_ha: y.yield_kg_ha,
                      interval_80pct: y.interval_80pct,
                      confidence_pct: rec?.confidence_pct,
                      N: fields.N,
                      P: fields.P,
                      K: fields.K,
                      ph: fields.ph,
                      temperature: fields.temperature,
                      humidity: fields.humidity,
                      rainfall: fields.rainfall,
                      ndvi: y.satellite?.latest_ndvi ?? y.satellite?.ndvi_mean,
                      ndvi_interpretation: y.ndvi_interpretation,
                      climate: y.climate,
                      soil: y.soil,
                    }}
                  />
                </article>
              );
            })}
          </div>
        </>
      )}
    </>
  );
}
