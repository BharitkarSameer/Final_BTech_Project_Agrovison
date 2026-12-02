import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { BRAND } from "./brand";
import FieldCarousel from "./FieldCarousel";
import InstallHint from "./InstallHint";
import { MarketingHeader, SiteFooter } from "./SiteChrome";

const FEATURES = [
  { title: "features.recommendTitle", text: "features.recommendText", href: "/recommend" },
  { title: "features.yieldTitle", text: "features.yieldText", href: "/yield" },
  { title: "features.satelliteTitle", text: "features.satelliteText", href: "/yield" },
  { title: "features.weatherTitle", text: "features.weatherText", href: "/recommend" },
  { title: "features.soilTitle", text: "features.soilText", href: "/recommend" },
  { title: "features.healthTitle", text: "features.healthText", href: "/health" },
];

const STEPS = [
  { n: "01", title: "steps.s1t", text: "steps.s1d" },
  { n: "02", title: "steps.s2t", text: "steps.s2d" },
  { n: "03", title: "steps.s3t", text: "steps.s3d" },
  { n: "04", title: "steps.s4t", text: "steps.s4d" },
];

export default function Home() {
  const { t } = useTranslation();
  return (
    <div className="site" id="top">
      <MarketingHeader />
      <main>
        <section className="hero">
          <div className="hero-copy">
            <p className="kicker">{t("hero.kicker")}</p>
            <h1>{t("hero.title")}</h1>
            <p className="lede">{t("hero.lede")}</p>
            <div className="hero-actions">
              <Link className="btn" to="/recommend">{t("hero.explore")}</Link>
              <a className="btn btn-ghost" href="#how">{t("hero.discover")}</a>
            </div>
          </div>
          <figure className="hero-photo">
            <img src="/images/sprinkler.jpg" alt={t("slides.rowsCaption")} />
          </figure>
        </section>

        <div className="wrap">
          <InstallHint />
        </div>

        <section className="section" aria-label="Field photography">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker">{t("slides.kicker")}</p>
              <h2>{t("slides.title")}</h2>
            </div>
            <FieldCarousel />
          </div>
        </section>

        <section className="section" id="features">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker">{t("features.kicker")}</p>
              <h2>{t("features.title", { name: BRAND.name })}</h2>
              <p>{t("features.intro")}</p>
            </div>
            <div className="feature-grid">
              {FEATURES.map((item) => (
                <Link className="feature-card" key={item.title} to={item.href}>
                  <h3>{t(item.title)}</h3>
                  <p>{t(item.text)}</p>
                  <span>{t("features.open")}</span>
                </Link>
              ))}
            </div>
          </div>
        </section>

        <section className="section section-soft" id="how">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker">{t("steps.kicker")}</p>
              <h2>{t("steps.title")}</h2>
            </div>
            <ol className="steps">
              {STEPS.map((step) => (
                <li key={step.n}>
                  <span>{step.n}</span>
                  <h3>{t(step.title)}</h3>
                  <p>{t(step.text)}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="section" id="about">
          <div className="wrap about-grid">
            <div>
              <p className="kicker">{t("about.kicker")}</p>
              <h2>{t("about.title")}</h2>
              <p className="lede">{t("about.body", { name: BRAND.name })}</p>
            </div>
            <div className="about-panel">
              <p><strong>{t("recommend.climate")}</strong> {t("about.climate")}</p>
              <p><strong>{t("recommend.soil")}</strong> {t("about.soil")}</p>
              <p><strong>NPK</strong> {t("about.npk")}</p>
              <p><strong>NDVI</strong> {t("about.canopy")}</p>
              <p><strong>{t("yield.kicker")}</strong> {t("about.yield")}</p>
            </div>
          </div>
        </section>

        <section className="closing">
          <div className="wrap closing-inner">
            <h2>{t("closing.title")}</h2>
            <p>{t("closing.body")}</p>
            <Link className="btn" to="/yield">{t("closing.cta")}</Link>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
