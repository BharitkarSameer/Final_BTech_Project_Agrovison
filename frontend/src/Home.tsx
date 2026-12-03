import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import { fetchMeta, type Meta } from "./api";
import InstallHint from "./InstallHint";
import { AppHeader, SiteFooter } from "./SiteChrome";

export default function Home() {
  const { t, i18n } = useTranslation();
  const go = useNavigate();
  const [meta, setMeta] = useState<Meta | null>(null);
  useEffect(() => {
    fetchMeta().then(setMeta).catch(() => undefined);
  }, []);
  const names = [...(meta?.districts ?? [])].sort((a, b) =>
    t(`districts.${a}`).localeCompare(t(`districts.${b}`), i18n.resolvedLanguage)
  );

  return (
    <div className="site">
      <AppHeader />
      <main>
        <section className="hero">
          <div className="hero-copy">
            <h1>{t("home.title")}</h1>
            <p className="lede">{t("home.lede")}</p>
            <div className="hero-pick">
              <label htmlFor="home-district">{t("pick.district")}</label>
              <select
                id="home-district"
                value=""
                onChange={(e) => e.target.value && go(`/recommend?district=${encodeURIComponent(e.target.value)}`)}
              >
                <option value="">{t("pick.choose")}</option>
                {names.map((d) => (
                  <option key={d} value={d}>{t(`districts.${d}`)}</option>
                ))}
              </select>
              <Link className="more-link" to="/recommend">{t("home.map")}</Link>
            </div>
            <div className="hero-actions"><Link className="btn" to="/farm">{t("home.farm")}</Link></div>
          </div>
          <figure className="hero-photo">
            <img src="/images/sprinkler.jpg" alt={t("home.photo")} />
          </figure>
        </section>

        <section className="section section-soft">
          <div className="wrap">
            <div className="section-head"><h2>{t("home.howTitle")}</h2></div>
            <ol className="steps">
              {[1, 2, 3].map((n) => (
                <li key={n}>
                  <span>{n}</span>
                  <h3>{t(`home.s${n}t`)}</h3>
                  <p>{t(`home.s${n}d`)}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="section">
          <div className="wrap about-grid">
            <div>
              <h2>{t("home.dataTitle")}</h2>
              <p className="lede">{t("home.dataText")}</p>
              <Link className="btn btn-ghost" to="/data">{t("home.dataLink")}</Link>
            </div>
            <div className="about-panel">
              <p><strong>{t("home.yes")}</strong> {t("home.yesText")}</p>
              <p><strong>{t("home.no")}</strong> {t("home.noText")}</p>
              <p>
                <strong>{t("home.leaf")}</strong> {t("home.leafText")}{" "}
                <Link to="/health">{t("home.leafLink")}</Link>
              </p>
            </div>
          </div>
          <div className="wrap"><InstallHint /></div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
