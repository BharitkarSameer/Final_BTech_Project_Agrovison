import { useTranslation } from "react-i18next";
import { Link, NavLink } from "react-router-dom";
import { BRAND } from "./brand";
import { normalizeLang, type Lang } from "./i18n";
import Icon, { type IconName } from "./Icon";

function Mark() {
  const { i18n } = useTranslation();
  return (
    <Link className="brand" to="/">
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <path d="M12 20V10" />
          <path d="M12 14c-3-1-5-3.5-5-6 2.5.2 4.2 1.6 5 3.2C13 9.6 14.6 8.2 17 8c0 2.5-2 5-5 6z" />
        </svg>
      </span>
      <span>{BRAND[normalizeLang(i18n.resolvedLanguage || i18n.language)]}</span>
    </Link>
  );
}

const APP_LINKS: { to: string; key: string; icon: IconName }[] = [
  { to: "/farm", key: "navigation.farm", icon: "farm" },
  { to: "/recommend", key: "navigation.recommend", icon: "district" },
  { to: "/health", key: "navigation.health", icon: "leaf" },
  { to: "/news", key: "navigation.news", icon: "schemes" },
  { to: "/data", key: "navigation.data", icon: "data" },
];

const LANGUAGES: [Lang, string, string][] = [["mr", "मराठी", "म"], ["hi", "हिंदी", "हि"], ["en", "English", "EN"]];

/** `full` keeps whole names on a phone, where the header only has room for short ones. */
export function LanguageButtons({ full, disabled }: { full?: boolean; disabled?: boolean }) {
  const { t, i18n } = useTranslation();
  const now = normalizeLang(i18n.resolvedLanguage || i18n.language);
  return (
    <div className={full ? "langs full" : "langs"} role="group" aria-label={t("language.label")}>
      {LANGUAGES.map(([code, name, short]) => (
        <button key={code} type="button" lang={code} aria-pressed={now === code} aria-label={name} disabled={disabled} onClick={() => void i18n.changeLanguage(code)}>
          <span className="long">{name}</span>
          <span className="short">{short}</span>
        </button>
      ))}
    </div>
  );
}

export function AppHeader() {
  const { t } = useTranslation();
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <Mark />
          <nav className="top-nav" aria-label={t("navigation.main")}>
            {APP_LINKS.map((x) => <NavLink key={x.to} to={x.to}>{t(x.key)}</NavLink>)}
          </nav>
          <LanguageButtons />
        </div>
      </header>
      <nav className="tab-bar" aria-label={t("navigation.main")}>
        {APP_LINKS.slice(0, 4).map((x) => (
          <NavLink key={x.to} to={x.to}>
            <Icon name={x.icon} size={23} />
            <span>{t(x.key)}</span>
          </NavLink>
        ))}
      </nav>
    </>
  );
}

export function PageHeader({ title, text }: { title: string; text: string }) {
  return (
    <header className="page-head">
      <h1>{title}</h1>
      <p>{text}</p>
    </header>
  );
}

export function SiteFooter() {
  const { t } = useTranslation();
  return (
    <footer className="site-footer">
      <div className="footer-grid">
        <div>
          <Mark />
          <p>{t("brand.description")}</p>
        </div>
        <nav aria-label={t("footer.pages")}>
          <h2>{t("footer.pages")}</h2>
          {APP_LINKS.map((x) => <Link key={x.to} to={x.to}>{t(x.key)}</Link>)}
        </nav>
        <div>
          <h2>{t("footer.help")}</h2>
          <p>{t("footer.kcc")} <a className="tel" href="tel:18001801551">1800-180-1551</a></p>
          <p>{t("footer.insurance")} <a className="tel" href="tel:14447">14447</a></p>
        </div>
      </div>
      <p className="footer-note">{t("footer.caution")}</p>
    </footer>
  );
}
