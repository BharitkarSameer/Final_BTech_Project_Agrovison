import { useState } from "react";
import { useTranslation } from "react-i18next";

export default function InstallHint() {
  const { t } = useTranslation();
  const [hidden, setHidden] = useState(() => localStorage.getItem("hideInstall") === "1");
  if (hidden) return null;
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
  return (
    <div className="notice">
      <p>
        <strong>{t("install.title")}</strong>{" "}
        {ios ? t("install.ios") : t("install.chrome")}
      </p>
      <button
        type="button"
        className="btn btn-ghost btn-sm"
        onClick={() => {
          localStorage.setItem("hideInstall", "1");
          setHidden(true);
        }}
      >
        {t("install.dismiss")}
      </button>
    </div>
  );
}
