import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import {
  fetchMeta,
  fetchShapes,
  recommend,
  SEASONS,
  WATERS,
  type DistrictShapes,
  type Meta,
  type Recommendation,
  type Season,
} from "./api";
import DistrictMap from "./DistrictMap";
import { districtAt } from "./geo";
import Results from "./Results";
import { PageHeader } from "./SiteChrome";

/** The season a farmer is most likely planning for now. */
export function seasonNow(): Season {
  const m = new Date().getMonth();
  return m >= 3 && m <= 7 ? "Kharif" : m >= 8 && m <= 11 ? "Rabi" : "Summer";
}

/** Choices live in the address bar, so Back, reload and a shared link all keep them. */
export default function Recommend() {
  const { t, i18n } = useTranslation();
  const [params, setParams] = useSearchParams();
  const district = params.get("district") ?? "";
  const season = params.get("season") ?? seasonNow();
  const water = params.get("water") ?? "limited";
  const ph = params.get("ph") ?? "";

  const [meta, setMeta] = useState<Meta | null>(null);
  const [shapes, setShapes] = useState<DistrictShapes | null>(null);
  const [result, setResult] = useState<Recommendation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [geo, setGeo] = useState<string | null>(null);
  const [phText, setPhText] = useState(ph);
  const [attempt, setAttempt] = useState(0);
  const results = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchMeta().then(setMeta).catch(() => setError("errors.offline"));
    fetchShapes().then(setShapes).catch(() => undefined); // the list still works without the map
  }, [attempt]);

  useEffect(() => {
    if (!district) {
      setResult(null);
      return;
    }
    let stale = false;
    recommend({ district, season, water, ph })
      .then((r) => {
        if (stale) return;
        setError(null);
        setResult(r);
      })
      .catch(() => {
        if (stale) return;
        setResult(null);
        setError("errors.failed");
      });
    return () => {
      stale = true;
    };
  }, [district, season, water, ph, attempt]);

  function choose(next: Record<string, string>) {
    const all = { district, season, water, ph, ...next };
    setParams(Object.fromEntries(Object.entries(all).filter(([, v]) => v)), { replace: true });
  }

  function locate() {
    if (!shapes) return;
    if (!navigator.geolocation || !window.isSecureContext) {
      setGeo("errors.geoUnsupported");
      return;
    }
    setGeo("pick.locating");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const found = districtAt(pos.coords.latitude, pos.coords.longitude, shapes);
        if (found) choose({ district: found });
        setGeo(found ? "pick.located" : "errors.outside");
      },
      () => setGeo("errors.locationDenied"),
      { timeout: 15000 }
    );
  }

  const phNum = Number(phText);
  const phBad = phText !== "" && !(phNum >= 3 && phNum <= 11);
  const names = [...(meta?.districts ?? [])].sort((a, b) =>
    t(`districts.${a}`).localeCompare(t(`districts.${b}`), i18n.resolvedLanguage)
  );

  return (
    <>
      <PageHeader title={t("pick.title")} text={t("pick.text")} />
      <div className="pick">
        <section className="panel">
          <div className="field">
            <label htmlFor="district">{t("pick.district")}</label>
            <select id="district" value={district} onChange={(e) => choose({ district: e.target.value })}>
              <option value="">{t("pick.choose")}</option>
              {names.map((d) => (
                <option key={d} value={d}>{t(`districts.${d}`)}</option>
              ))}
            </select>
            <button type="button" className="more-link" onClick={locate} disabled={!shapes}>{t("pick.locate")}</button>
            <p className="muted small" role="status">{t(geo ?? "pick.privacy")}</p>
          </div>

          <Choice legend={t("pick.season")} options={SEASONS} value={season} k="seasons" onPick={(v) => choose({ season: v })} />
          <Choice legend={t("pick.water")} options={WATERS} value={water} k="waters" onPick={(v) => choose({ water: v })} />

          <div className="field">
            <label htmlFor="ph">{t("pick.ph")}</label>
            <input
              id="ph"
              inputMode="decimal"
              value={phText}
              placeholder={t("pick.phHint")}
              aria-invalid={phBad}
              aria-describedby="ph-help"
              onChange={(e) => {
                const v = e.target.value.replace(",", ".").trim();
                setPhText(v);
                const n = Number(v);
                if (v === "" || (n >= 3 && n <= 11)) choose({ ph: v });
              }}
            />
            <p id="ph-help" className={phBad ? "error small" : "muted small"}>{t(phBad ? "pick.phBad" : "pick.phHelp")}</p>
          </div>
        </section>

        <section className="panel map-panel">
          <h2>{district ? t(`districts.${district}`) : t("pick.map")}</h2>
          {shapes && <DistrictMap shapes={shapes} value={district} onPick={(d) => choose({ district: d })} />}
          {district && (
            <button type="button" className="btn btn-block only-phone" onClick={() => results.current?.scrollIntoView()}>
              {t("pick.see")}
            </button>
          )}
        </section>
      </div>

      <div ref={results} className="results">
        {error && (
          <div className="panel" role="alert">
            <p className="error">{t(error)}</p>
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => {
                setError(null);
                setAttempt((n) => n + 1);
              }}
            >
              {t("errors.retry")}
            </button>
          </div>
        )}
        {!district && !error && <p className="status">{t("pick.start")}</p>}
        {result && <Results key={`${result.district}|${result.season}|${result.water}`} r={result} />}
      </div>
    </>
  );
}

export function Choice({
  legend,
  options,
  value,
  k,
  onPick,
}: {
  legend: string;
  options: readonly string[];
  value: string;
  k: string;
  onPick: (v: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <fieldset className="choice">
      <legend>{legend}</legend>
      <div>
        {options.map((o) => (
          <label key={o} className={o === value ? "on" : ""}>
            <input type="radio" name={k} value={o} checked={o === value} onChange={() => onPick(o)} />
            <strong>{t(`${k}.${o}`)}</strong>
            <span>{t(`${k}.${o}Note`)}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
