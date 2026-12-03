import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { autofill, PLAN_KEY, recommend, type Autofill } from "./api";
import Chart3D from "./Chart3D";
import FarmMap from "./FarmMap";
import { PageHeader } from "./SiteChrome";

const PUNE = { lat: 18.5204, lon: 73.8567 };
const YIELD_CROP_IDS = new Set([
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

function badge(src: string | undefined, label: string) {
  if (!src) return null;
  return <span className={`src ${src}`}>{label}</span>;
}

export default function Recommend() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [lat, setLat] = useState(PUNE.lat);
  const [lon, setLon] = useState(PUNE.lon);
  const [season, setSeason] = useState("Kharif");
  const [fields, setFields] = useState({
    N: 55,
    P: 27,
    K: 185,
    temperature: 25,
    humidity: 60,
    ph: 6.8,
    rainfall: 750,
  });
  const [sources, setSources] = useState<Record<string, string>>({});
  const [fillMeta, setFillMeta] = useState<{ district?: string; km?: number | string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  function applyFill(data: Autofill) {
    setFields({
      N: data.N,
      P: data.P,
      K: data.K,
      temperature: data.temperature,
      humidity: data.humidity,
      ph: data.ph,
      rainfall: data.rainfall,
    });
    setSources(data.sources || {});
    setFillMeta(
      data.district
        ? { district: data.district, km: data.district_distance_km ?? "?" }
        : null
    );
  }

  async function fill() {
    setBusy(true);
    setError(null);
    try {
      applyFill(await autofill(lat, lon, season));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function gps() {
    if (!navigator.geolocation) {
      setError(t("errors.geoUnsupported"));
      return;
    }
    setBusy(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const la = pos.coords.latitude;
        const lo = pos.coords.longitude;
        setLat(la);
        setLon(lo);
        try {
          applyFill(await autofill(la, lo, season));
          setError(null);
        } catch (e: any) {
          setError(e.message);
        } finally {
          setBusy(false);
        }
      },
      (err) => {
        setBusy(false);
        setError(t("errors.locationDenied"));
      },
      { enableHighAccuracy: true, timeout: 12000 }
    );
  }

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const data = await recommend({ lat, lon, season, ...fields });
      setResult(data);
      const plan = {
        lat,
        lon,
        season,
        fields,
        district: data.autofill?.district,
        recommendations: data.recommendations,
      };
      sessionStorage.setItem(PLAN_KEY, JSON.stringify(plan));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    fill();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const note = fillMeta?.district
    ? t("recommend.note", {
        district: t(`districts.${fillMeta.district}`, { defaultValue: fillMeta.district }),
        km: fillMeta.km ?? "?",
      })
    : null;
  const top = result?.recommendations?.[0];
  const sourceLabel = (src?: string) =>
    src === "api" ? t("common.live") : src === "district" ? t("common.districtAvg") : t("common.fallback");

  return (
    <>
      <PageHeader
        kicker={t("recommend.kicker")}
        title={t("recommend.title")}
        text={t("recommend.text")}
      />

      <section className="panel">
        <h2>{t("recommend.location")}</h2>
        <p className="muted">{t("common.coverage")}</p>
        <FarmMap
          lat={lat}
          lon={lon}
          onPick={(a, b) => {
            setLat(a);
            setLon(b);
          }}
        />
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
        <div className="field">
          <label>{t("seasons.label")}</label>
          <select value={season} onChange={(e) => setSeason(e.target.value)}>
            <option value="Kharif">{t("seasons.Kharif")}</option>
            <option value="Rabi">{t("seasons.Rabi")}</option>
            <option value="Zaid">{t("seasons.Zaid")}</option>
            <option value="Perennial">{t("seasons.Perennial")}</option>
          </select>
        </div>
        <div className="action-row">
          <button className="btn btn-ghost" type="button" onClick={gps} disabled={busy}>
            {t("common.gps")}
          </button>
          <button className="btn" type="button" onClick={fill} disabled={busy}>
            {busy ? t("common.loading") : t("recommend.autofill")}
          </button>
        </div>
        {note && <p className="muted">{note}</p>}
      </section>

      <div className="split">
        <section className="panel">
          <h2>{t("recommend.soil")} {badge(sources.N, sourceLabel(sources.N))}</h2>
          <div className="grid3">
            {(["N", "P", "K"] as const).map((k) => (
              <div key={k}>
                <label>{t(`recommend.${k.toLowerCase()}`)}</label>
                <input
                  type="number"
                  value={fields[k]}
                  onChange={(e) => setFields({ ...fields, [k]: +e.target.value })}
                />
              </div>
            ))}
          </div>
        </section>
        <section className="panel">
          <h2>{t("recommend.climate")} {badge(sources.temperature, sourceLabel(sources.temperature))}</h2>
          <div className="grid2">
            <div>
              <label>{t("recommend.temp")}</label>
              <input
                type="number"
                value={fields.temperature}
                onChange={(e) => setFields({ ...fields, temperature: +e.target.value })}
              />
            </div>
            <div>
              <label>{t("recommend.humidity")}</label>
              <input
                type="number"
                value={fields.humidity}
                onChange={(e) => setFields({ ...fields, humidity: +e.target.value })}
              />
            </div>
            <div>
              <label>{t("recommend.ph")} {badge(sources.ph, sourceLabel(sources.ph))}</label>
              <input
                type="number"
                step="0.1"
                value={fields.ph}
                onChange={(e) => setFields({ ...fields, ph: +e.target.value })}
              />
            </div>
            <div>
              <label>{t("recommend.rain")}</label>
              <input
                type="number"
                value={fields.rainfall}
                onChange={(e) => setFields({ ...fields, rainfall: +e.target.value })}
              />
            </div>
          </div>
        </section>
      </div>

      {error && <p className="error">{error}</p>}
      <button className="btn btn-block" type="button" onClick={run} disabled={busy}>
        {busy ? t("recommend.scoring") : t("recommend.run")}
      </button>

      {top && (
        <section className="result">
          <p className="kicker">{t("recommend.recommended")}</p>
          <h2>{t(`crops.${top.crop}`, { defaultValue: top.crop })}</h2>
          <p className="result-stat">
            {t("recommend.score", {
              pct: top.confidence_pct,
              season: t(`seasons.${top.season}`, { defaultValue: top.season }),
            })}
          </p>
          <p className="muted">{t(`cropInfo.${top.crop}`, { defaultValue: top.info })}</p>
          <Chart3D
            bars={result.recommendations.map((c: any) => ({
              label: t(`crops.${c.crop}`, { defaultValue: c.crop }),
              value: c.confidence_pct,
            }))}
            unit="%"
          />
          {result.recommendations.some((c: { crop: string }) => YIELD_CROP_IDS.has(c.crop)) && (
          <button
            className="btn"
            type="button"
            onClick={() =>
              navigate("/yields", {
                state: {
                  lat,
                  lon,
                  season: season === "Perennial" || season === "Zaid" ? "Kharif" : season,
                  fields,
                  district: result.autofill?.district,
                  recommendations: result.recommendations.filter((c: { crop: string }) => YIELD_CROP_IDS.has(c.crop)),
                },
              })
            }
          >
            {t("recommend.compare", {
              count: result.recommendations.filter((c: { crop: string }) => YIELD_CROP_IDS.has(c.crop)).length,
            })}
          </button>
          )}
        </section>
      )}
    </>
  );
}
