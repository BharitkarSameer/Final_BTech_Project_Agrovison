import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { fetchAbout, type About } from "./api";
import { PageHeader } from "./SiteChrome";
import { useUnits } from "./units";

const METHODS = ["mean", "ml", "shrunk", "median", "last", "state"] as const;
const MINE = ["yield", "money", "feed", "weather", "moisture", "field", "deep", "ai", "news", "helper"];
const LIMITS = ["farm", "mine", "horticulture", "drought", "standing", "price", "dose", "water", "satellite", "field", "moisture", "weights"];

/** Only sources the website uses; the project report lists the rest. */
const SOURCE_USE: Record<string, string> = {
  apy_des: "yield",
  apy_upag: "yieldNew",
  horticulture_state: "hort",
  agcensus: "irrigation",
  irrigated_area: "irrigation2",
  ecocrop: "ph",
  modis_ndvi: "sat",
  soil_health: "soil",
  boundaries: "map",
};

const LIVE = [
  { title: "Open-Meteo weather forecast", by: "Open-Meteo.com, CC BY 4.0", url: "https://open-meteo.com/" },
  { title: "ERA5-Land soil moisture", by: "Copernicus Climate Change Service, read through Open-Meteo", url: "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land" },
  { title: "Sentinel-2 satellite images", by: "Copernicus, read through Microsoft Planetary Computer", url: "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a" },
  { title: "WorldCover 2021 farmland map", by: "European Space Agency, CC BY 4.0", url: "https://esa-worldcover.org/" },
  { title: "Mahasamvad press releases", by: "Directorate General of Information and Public Relations, Government of Maharashtra", url: "https://mahasamvad.in/" },
];

/** Photos the leaf scan learned from. CC BY 4.0 asks for this credit. */
const LEAF_PHOTOS = [
  { crop: "Sugarcane", title: "Sugarcane Leaf Disease Dataset", by: "S. Daphal, S. Koli, Savitribai Phule Pune University, 2022", url: "https://doi.org/10.17632/9424skmnrk.1" },
  { crop: "Cotton", title: "SAR-CLD-2024: A Comprehensive Dataset for Cotton Leaf Disease Detection", by: "P. Bishshash, M. A. S. Nirob, M. H. Shikder, A. Sarower, Daffodil International University, 2024", url: "https://doi.org/10.17632/b3jy2p6k8w.2" },
  { crop: "", title: "MH-SoyaHealthVision", by: "S. Shinde, V. Attar, COEP Technological University, 2024", url: "https://doi.org/10.17632/hkbgh5s3b7.1" },
  { crop: "older", title: "PlantDoc", by: "D. Singh, N. Jain, P. Jain, P. Kayal, S. Kumawat, N. Batra, 2020", url: "https://github.com/pratikkayal/PlantDoc-Dataset" },
  { crop: "older", title: "PlantVillage", by: "D. Hughes, M. Salathé, Penn State and EPFL, 2015", url: "https://github.com/spMohanty/PlantVillage-Dataset", sa: true },
];

export default function DataPage() {
  const { t } = useTranslation();
  const [a, setA] = useState<About | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    fetchAbout().then(setA).catch(() => setError(true));
  }, []);
  return (
    <>
      <PageHeader title={t("data.title")} text={t("data.text")} />
      {error && <p className="error">{t("errors.failed")}</p>}
      {a && <Body a={a} />}
    </>
  );
}

function Body({ a }: { a: About }) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const ev = a.evaluation;
  const worst = Math.max(...METHODS.map((m) => ev.methods[m].median_ape));
  const [badYear, badPct] = Object.entries(ev.range.by_year).reduce((x, y) => (y[1] < x[1] ? y : x));
  const check = a.ranking_check;
  return (
    <>
      <section className="panel">
        <h2>{t("data.limitsTitle")}</h2>
        <ul className="limits">
          {LIMITS.map((k) => (
            <li key={k}>
              <strong>{t(`data.limits.${k}.t`)}</strong> {t(`data.limits.${k}.d`)}
            </li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <h2>{t("data.yieldTitle")}</h2>
        <p>{t("data.yieldText", { from: a.window_years[0], to: a.window_years[1] })}</p>
        <p>{t("data.testText", { cases: num(ev.cases), from: ev.years[0], to: ev.years[1] })}</p>
        <div className="bars">
          {METHODS.map((m) => (
            <div key={m} className={m === "mean" ? "used" : ""}>
              <span>{t(`data.methods.${m}`)}</span>
              <i><b style={{ width: `${(ev.methods[m].median_ape / worst) * 100}%` }} /></i>
              <em>{ev.methods[m].median_ape.toFixed(1)}%</em>
            </div>
          ))}
        </div>
        <p className="muted small">{t("data.barsNote")}</p>
        <p>
          {t("data.rangeText", {
            target: ev.range.target_pct,
            measured: Math.round(ev.range.measured_pct),
            year: badYear,
            bad: Math.round(badPct),
          })}
        </p>
      </section>

      <section className="panel">
        <h2>{t("data.mineTitle")}</h2>
        <ul className="limits">
          {MINE.map((k) => (
            <li key={k}>
              <strong>{t(`data.mine.${k}.t`)}</strong> {t(`data.mine.${k}.d`)}
            </li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <h2>{t("data.rankTitle")}</h2>
        <p>{t("data.rankText")}</p>
        <ul className="limits">
          {(["local", "yield", "stable", "water"] as const).map((k) => (
            <li key={k}>
              <strong>{Math.round(a.weights[k] * 100)}%</strong> {t(`data.weights.${k}`)}
            </li>
          ))}
        </ul>
        {check && (
          <p>
            {t("data.rankCheck", {
              top1: Math.round(check.top1_unchanged_pct),
              a: Math.round(check.backcheck.top5.still_grown_pct),
              b: Math.round(check.backcheck.rest.still_grown_pct),
            })}
          </p>
        )}
      </section>

      <section className="panel">
        <h2>{t("data.satTitle")}</h2>
        <p>{t("data.satText")}</p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t("pick.season")}</th>
                <th className="n">{t("data.satCases")}</th>
                <th className="n">{t("data.satWithout")}</th>
                <th className="n">{t("data.satWith")}</th>
              </tr>
            </thead>
            <tbody>
              {(["Kharif", "Rabi"] as const).map((s) => (
                <tr key={s}>
                  <td>{t(`seasons.${s}`)}</td>
                  <td className="n">{num(ev.satellite_test[s].cases)}</td>
                  <td className="n">{ev.satellite_test[s].mean.median_ape.toFixed(1)}%</td>
                  <td className="n">{ev.satellite_test[s].ndvi.median_ape.toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2>{t("data.leafTitle")}</h2>
        <p>{t("data.leafText")}</p>
        <ul className="limits">
          {["Sugarcane", "Cotton"].map((c) => (
            <li key={c}>
              <strong>{t(`plants.${c}`)}.</strong> {t(`health.tested.${c}`)}
            </li>
          ))}
        </ul>
        <p>{t("data.leafOther")}</p>
        <ul className="sources">
          {LEAF_PHOTOS.map((s) => (
            <li key={s.url}>
              <strong>{s.crop === "older" ? t("data.leafOlderUse") : s.crop ? t(`plants.${s.crop}`) : t("data.leafOtherUse")}</strong>
              <a href={s.url} target="_blank" rel="noreferrer" lang="en">{s.title}</a>
              <span lang="en">
                {s.by} · <a href={`https://creativecommons.org/licenses/${s.sa ? "by-sa" : "by"}/4.0/`} target="_blank" rel="noreferrer">{s.sa ? "CC BY-SA 4.0" : "CC BY 4.0"}</a>
              </span>
            </li>
          ))}
        </ul>
        <p className="muted small">{t("data.leafResized")}</p>
      </section>

      <section className="panel">
        <h2>{t("data.coverTitle", { n: a.coverage.length })}</h2>
        <p>{t("data.coverText")}</p>
        <details>
          <summary>{t("data.coverOpen")}</summary>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>{t("pick.district")}</th>
                  <th className="n">{t("data.coverField")}</th>
                  <th className="n">{t("data.coverHort")}</th>
                </tr>
              </thead>
              <tbody>
                {a.coverage.map((c) => (
                  <tr key={c.district}>
                    <td>{t(`districts.${c.district}`)}</td>
                    <td className="n">{c.field}</td>
                    <td className="n">{c.horticulture}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        <p className="muted small">{t("data.clean", { rows: num(a.cleaning.rows), out: num(a.cleaning.outliers) })}</p>
      </section>

      <section className="panel">
        <h2>{t("data.sourcesTitle")}</h2>
        <p>{t("data.sourcesText")}</p>
        <ul className="sources">
          {Object.entries(SOURCE_USE).map(([k, use]) => {
            const s = a.sources[k];
            return (
              <li key={k}>
                <strong>{t(`data.use.${use}`)}</strong>
                <a href={s.page} target="_blank" rel="noreferrer" lang="en">{s.title}</a>
                <span>
                  <span lang="en">{s.publisher}</span>
                  {s.years ? ` · ${s.years.join(" – ")}` : ""} · {t("data.got", { date: s.retrieved_utc.slice(0, 10) })}
                </span>
              </li>
            );
          })}
        </ul>
        <h3>{t("data.liveSources")}</h3>
        <ul className="sources">
          {LIVE.map((s) => (
            <li key={s.url} lang="en">
              <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>
              <span>{s.by}</span>
            </li>
          ))}
        </ul>
        <h3>{t("data.farmSources")}</h3>
        <p>{t("data.farmSourcesText")}</p>
        <ul className="sources">
          {Object.entries(a.farm_sources).map(([k, s]) => (
            <li key={k} lang="en">
              <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>
              <span>{s.publisher}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
