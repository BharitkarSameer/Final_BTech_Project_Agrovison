import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { fetchCrops, predictYield, type CropInfo } from "./api";
import AnalyzePanel from "./AnalyzePanel";
import Chart3D from "./Chart3D";
import FarmMap from "./FarmMap";
import { PageHeader } from "./SiteChrome";

const PUNE = { lat: 18.5204, lon: 73.8567 };

export default function YieldPage() {
  const { t } = useTranslation();
  const [lat, setLat] = useState(PUNE.lat);
  const [lon, setLon] = useState(PUNE.lon);
  const [crops, setCrops] = useState<CropInfo[]>([]);
  const [crop, setCrop] = useState("sugarcane");
  const [season, setSeason] = useState("Kharif");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    fetchCrops()
      .then((d) => {
        setCrops(d.crops);
        if (d.crops[0]) setCrop(d.crops[0].id);
      })
      .catch((e) => setError(e.message));
  }, []);

  function gps() {
    if (!navigator.geolocation) {
      setError(t("errors.geoUnsupported"));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(pos.coords.latitude);
        setLon(pos.coords.longitude);
        setError(null);
      },
      () => setError(t("errors.locationDenied")),
      { enableHighAccuracy: true, timeout: 12000 }
    );
  }

  async function run() {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await predictYield(lat, lon, crop, season));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const sat = result?.satellite;
  const selected = crops.find((c) => c.id === crop);

  return (
    <>
      <PageHeader
        kicker={t("yield.kicker")}
        title={t("yield.title")}
        text={t("yield.text")}
      />

      <section className="panel">
        <h2>{t("yield.location")}</h2>
        <FarmMap lat={lat} lon={lon} onPick={(a, b) => { setLat(a); setLon(b); }} />
        <div className="grid2">
          <div>
            <label>{t("common.latitude")}</label>
            <input type="number" step="0.0001" value={lat} onChange={(e) => setLat(+e.target.value)} />
          </div>
          <div>
            <label>{t("common.longitude")}</label>
            <input type="number" step="0.0001" value={lon} onChange={(e) => setLon(+e.target.value)} />
          </div>
        </div>
        <button className="btn btn-ghost" type="button" onClick={gps}>
          {t("common.gps")}
        </button>
      </section>

      <section className="panel">
        <h2>{t("yield.cropSeason")}</h2>
        <div className="grid2">
          <div>
            <label>{t("yield.crop")}</label>
            <select
              value={crop}
              onChange={(e) => {
                const id = e.target.value;
                setCrop(id);
                const next = crops.find((c) => c.id === id);
                if (next && (next.season === "Rabi" || next.season === "Kharif")) setSeason(next.season);
              }}
            >
              {crops.map((c) => (
                <option key={c.id} value={c.id}>{t(`crops.${c.id}`, { defaultValue: c.id })}</option>
              ))}
            </select>
          </div>
          <div>
            <label>{t("seasons.satellite")}</label>
            <select value={season} onChange={(e) => setSeason(e.target.value)}>
              <option value="Kharif">{t("seasons.Kharif")}</option>
              <option value="Rabi">{t("seasons.Rabi")}</option>
              <option value="Zaid">{t("seasons.Zaid")}</option>
            </select>
          </div>
        </div>
        {selected && <p className="muted">{t(`cropInfo.${selected.id}`, { defaultValue: selected.info })}</p>}
      </section>

      {error && <p className="error">{error}</p>}
      <button className="btn btn-block" type="button" onClick={run} disabled={busy || crops.length === 0}>
        {busy ? t("yield.fetching") : t("yield.run")}
      </button>

      {result && (
        <section className="result">
          <p className="kicker">{t("yield.estimated")} · {t(`crops.${result.crop || crop}`, { defaultValue: result.crop || crop })}</p>
          <h2>
            {Math.round(result.yield_kg_ha).toLocaleString()} <span>{result.unit}</span>
          </h2>
          <div className="kpi-row">
            <article>
              <span>{t("yield.interval")}</span>
              <strong>{result.interval_80pct?.[0]} – {result.interval_80pct?.[1]}</strong>
            </article>
            <article>
              <span>{t("yield.season")}</span>
              <strong>{t(`seasons.${result.season || season}`, { defaultValue: result.season || season })}</strong>
            </article>
            <article>
              <span>{t("yield.ndvi")}</span>
              <strong>{sat?.latest_ndvi ?? sat?.ndvi_mean ?? "—"}</strong>
            </article>
          </div>
          <p className="muted">{result.disclaimer}</p>
          {sat && (
            <>
              <p className="muted">
                {t("yield.source", {
                  source: sat.source,
                  date: sat.latest_date ? ` · ${sat.latest_date}` : "",
                  note: `${result.ndvi_interpretation || ""}${sat.note ? ` ${sat.note}` : ""}`,
                })}
              </p>
              {Array.isArray(sat.series) && sat.series.length > 0 && (
                <Chart3D
                  bars={sat.series.slice(-7).map((s: any) => ({
                    label: (s.date || "").slice(5),
                    value: Math.max(0, Number(s.ndvi) || 0),
                  }))}
                  max={1}
                />
              )}
              {(!sat.series || sat.series.length === 0) && (
                <Chart3D
                  bars={[
                    { label: "NDVI", value: sat.ndvi_mean || 0 },
                    { label: "NDVI max", value: sat.ndvi_max || 0 },
                    { label: "EVI", value: sat.evi_mean || 0 },
                  ]}
                  max={1}
                />
              )}
              <AnalyzePanel
                context={{
                  lat,
                  lon,
                  crop,
                  season: result.season,
                  yield_kg_ha: result.yield_kg_ha,
                  interval_80pct: result.interval_80pct,
                  ndvi: sat.latest_ndvi ?? sat.ndvi_mean,
                  ndvi_interpretation: result.ndvi_interpretation,
                  climate: result.climate,
                  soil: result.soil,
                }}
              />
            </>
          )}
        </section>
      )}
    </>
  );
}
