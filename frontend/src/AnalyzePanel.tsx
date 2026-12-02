import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { analyzeFarm } from "./api";
import { normalizeLang, type Lang } from "./i18n";
import LanguageSelect from "./LanguageSelect";

export default function AnalyzePanel({
  context,
}: {
  context: Record<string, unknown>;
}) {
  const { t, i18n } = useTranslation();
  const selectId = useId();
  const siteLang = normalizeLang(i18n.resolvedLanguage || i18n.language);
  const [explainLang, setExplainLang] = useState<Lang>(siteLang);
  const pinned = useRef(false);
  const cache = useRef<Record<string, string>>({});
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const contextKey = JSON.stringify(context);

  useEffect(() => {
    cache.current = {};
    setText(null);
    setError(null);
    setOpen(false);
  }, [contextKey]);

  useEffect(() => {
    if (!pinned.current) setExplainLang(siteLang);
  }, [siteLang]);

  async function load(lang: Lang) {
    setOpen(true);
    setError(null);
    const hit = cache.current[lang];
    if (hit) {
      setText(hit);
      return;
    }
    setBusy(true);
    setText(null);
    try {
      const data = await analyzeFarm({ ...context, language: lang });
      cache.current[lang] = data.analysis;
      setText(data.analysis);
    } catch (e: any) {
      setError(e.message || t("analyze.failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="analyze-wrap">
      <button className="btn btn-ghost" type="button" onClick={() => load(explainLang)} disabled={busy}>
        {busy ? t("analyze.busy") : t("analyze.button")}
      </button>
      {open && (
        <div className="analyze-box">
          <div className="explain-bar">
            <p className="kicker">{t("analyze.resultTitle")}</p>
            <LanguageSelect
              id={selectId}
              labelKey="language.explanation"
              value={explainLang}
              onChange={(code) => {
                pinned.current = true;
                setExplainLang(code);
                void load(code);
              }}
            />
          </div>
          {busy && <p className="muted">{t("analyze.sending")}</p>}
          {error && <p className="error">{error}</p>}
          {text && <pre className="analyze-text">{text}</pre>}
        </div>
      )}
    </div>
  );
}
