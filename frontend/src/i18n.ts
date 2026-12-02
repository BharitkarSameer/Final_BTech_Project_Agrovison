import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en/translation.json";
import hi from "./locales/hi/translation.json";
import mr from "./locales/mr/translation.json";

export const LANGS = ["en", "hi", "mr"] as const;
export type Lang = (typeof LANGS)[number];

const STORAGE_KEY = "cropsense_lang";

export function normalizeLang(value: string | null | undefined): Lang {
  const code = (value || "en").toLowerCase().slice(0, 2);
  if (code === "hi" || code === "mr") return code;
  return "en";
}

function storedLang(): Lang {
  try {
    return normalizeLang(localStorage.getItem(STORAGE_KEY));
  } catch {
    return "en";
  }
}

const initial = storedLang();

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    hi: { translation: hi },
    mr: { translation: mr },
  },
  lng: initial,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
  returnNull: false,
});

function applyLang(lng: string) {
  const code = normalizeLang(lng);
  document.documentElement.lang = code;
  try {
    localStorage.setItem(STORAGE_KEY, code);
  } catch {
    /* private browsing */
  }
}

applyLang(initial);
i18n.on("languageChanged", applyLang);

export default i18n;
