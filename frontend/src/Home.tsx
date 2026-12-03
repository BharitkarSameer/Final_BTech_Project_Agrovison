import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import { fetchMeta, fetchNews, type Meta, type NewsItem } from "./api";
import { openAssistant } from "./Assistant";
import Icon, { type IconName } from "./Icon";
import InstallHint from "./InstallHint";
import { NewsCard } from "./News";
import { AppHeader, SiteFooter } from "./SiteChrome";

const TOOLS: { to: string; icon: IconName; k: string }[] = [
  { to: "/farm", icon: "farm", k: "farm" },
  { to: "/recommend", icon: "district", k: "district" },
  { to: "/health", icon: "leaf", k: "leaf" },
  { to: "/news", icon: "schemes", k: "news" },
];

export default function Home() {
  const { t, i18n } = useTranslation();
  const go = useNavigate();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [news, setNews] = useState<NewsItem[]>([]);
  useEffect(() => {
    fetchMeta().then(setMeta).catch(() => undefined);
    fetchNews().then((p) => setNews(p.items.slice(0, 3))).catch(() => undefined);
  }, []);
  const names = [...(meta?.districts ?? [])].sort((a, b) =>
    t(`districts.${a}`).localeCompare(t(`districts.${b}`), i18n.resolvedLanguage)
  );

  return (
    <div className="site home">
      <AppHeader />
      <main>
        <section className="hero">
          <img src="/images/sprinkler.jpg" alt="" />
          <div className="hero-copy">
            <h1>{t("home.title")}</h1>
            <p>{t("home.lede")}</p>
          </div>
          <div className="hero-card">
            <div>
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
            </div>
            <Link className="btn" to="/farm">{t("home.farm")} <Icon name="arrow" size={18} /></Link>
            <button type="button" className="btn btn-sun" onClick={() => openAssistant(true)}><Icon name="mic" size={20} /> {t("home.speak")}</button>
          </div>
        </section>

        <section className="section">
          <div className="wrap">
            <h2 className="section-title">{t("home.toolsTitle")}</h2>
            <div className="tools">
              {TOOLS.map((x) => (
                <Link key={x.k} to={x.to} className="tool">
                  <Icon name={x.icon} size={30} />
                  <h3>{t(`navigation.${x.k === "district" ? "recommend" : x.k === "leaf" ? "health" : x.k}`)}</h3>
                  <p>{t(`home.tools.${x.k}`)}</p>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {news.length > 0 && (
          <section className="section home-news">
            <div className="wrap">
              <div className="news-top">
                <h2 className="section-title">{t("home.newsTitle")}</h2>
                <Link className="more-link" to="/news">{t("home.newsAll")}</Link>
              </div>
              <div className="news-row">{news.map((n) => <NewsCard key={n.id} n={n} />)}</div>
            </div>
          </section>
        )}

        <section className="voice-band">
          <div className="wrap">
            <div>
              <h2>{t("home.voiceTitle")}</h2>
              <p>{t("home.voiceText")}</p>
              <button type="button" className="btn btn-sun" onClick={() => openAssistant(true)}><Icon name="mic" size={20} /> {t("home.speak")}</button>
            </div>
            <ul>
              {[1, 2, 3].map((n) => <li key={n}>{t(`ask.try${n}`)}</li>)}
            </ul>
          </div>
        </section>

        <section className="section">
          <div className="wrap about-grid">
            <div>
              <h2 className="section-title">{t("home.dataTitle")}</h2>
              <p className="lede">{t("home.dataText")}</p>
              <Link className="btn btn-ghost" to="/data">{t("home.dataLink")}</Link>
            </div>
            <dl className="about-panel">
              <div><dt>{t("home.yes")}</dt><dd>{t("home.yesText")}</dd></div>
              <div><dt>{t("home.no")}</dt><dd>{t("home.noText")}</dd></div>
              <div><dt>{t("home.leaf")}</dt><dd>{t("home.leafText")}</dd></div>
            </dl>
          </div>
          <div className="wrap"><InstallHint /></div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
