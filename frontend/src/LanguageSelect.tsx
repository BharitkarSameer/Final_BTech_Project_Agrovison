import { useTranslation } from "react-i18next";
import { normalizeLang, type Lang } from "./i18n";

const OPTIONS: { code: Lang; label: string }[] = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिंदी" },
  { code: "mr", label: "मराठी" },
];

export default function LanguageSelect({
  id,
  value,
  onChange,
  labelKey = "language.label",
}: {
  id: string;
  value?: string;
  onChange?: (code: Lang) => void;
  labelKey?: string;
}) {
  const { t, i18n } = useTranslation();
  const current = normalizeLang(value ?? i18n.resolvedLanguage ?? i18n.language);

  return (
    <label className="lang-select" htmlFor={id}>
      <span>{t(labelKey)}</span>
      <select
        id={id}
        value={current}
        onChange={(e) => {
          const code = normalizeLang(e.target.value);
          if (onChange) onChange(code);
          else void i18n.changeLanguage(code);
        }}
      >
        {OPTIONS.map((opt) => (
          <option key={opt.code} value={opt.code}>
            {opt.label}
          </option>
        ))}
      </select>
    </label>
  );
}
