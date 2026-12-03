import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink } from "react-router-dom";
import { BRAND } from "./brand";
import LanguageSelect from "./LanguageSelect";

function Mark() {
  return (
    <Link className="brand" to="/">
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <path d="M12 20V10" />
          <path d="M12 14c-3-1-5-3.5-5-6 2.5.2 4.2 1.6 5 3.2C13 9.6 14.6 8.2 17 8c0 2.5-2 5-5 6z" />
        </svg>
      </span>
      <span>{BRAND.name}</span>
    </Link>
  );
}

const APP_LINKS = [
  { to: "/farm", key: "navigation.farm" },
  { to: "/recommend", key: "navigation.recommend" },
  { to: "/data", key: "navigation.data" },
  { to: "/health", key: "navigation.health" },
];

export function AppHeader() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Mark />
        <div className="topbar-end">
          <LanguageSelect id="lang-app" />
          <button
            type="button"
            className="menu-btn"
            aria-expanded={open}
            aria-label={open ? t("navigation.closeMenu") : t("navigation.openMenu")}
            onClick={() => setOpen((v) => !v)}
          >
            <span />
            <span />
          </button>
          <nav className={open ? "top-nav open" : "top-nav"}>
            {APP_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setOpen(false)}
                className={({ isActive }) => (isActive ? "active" : "")}
              >
                {t(item.key)}
              </NavLink>
            ))}
          </nav>
        </div>
      </div>
    </header>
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
          <strong>{BRAND.name}</strong>
          <p>{t("brand.description")}</p>
        </div>
        <div>
          {APP_LINKS.map((item) => (
            <Link key={item.to} to={item.to}>{t(item.key)}</Link>
          ))}
        </div>
        <p>{t("footer.caution")}</p>
      </div>
    </footer>
  );
}
