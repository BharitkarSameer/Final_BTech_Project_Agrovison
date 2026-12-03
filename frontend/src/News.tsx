import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { fetchMeta, fetchNews, type Meta, type NewsItem, type NewsPage } from "./api";
import { openAssistant } from "./Assistant";
import { useDates } from "./farmText";
import { normalizeLang } from "./i18n";
import Icon from "./Icon";
import { PageHeader } from "./SiteChrome";

const TOPICS = ["money", "loan", "insurance", "water", "market", "advice"] as const;

export function NewsCard({ n }: { n: NewsItem }) {
  const { t, i18n } = useTranslation();
  const d = useDates();
  const lang = normalizeLang(i18n.resolvedLanguage || i18n.language);
  const title = n.title[lang];
  return (
    <article className="news-item">
      <p className="news-meta">
        <time dateTime={n.date}>{d.day(n.date)}</time>
        {n.topic !== "other" && <span className={`topic ${n.topic}`}>{t(`news.topics.${n.topic}`)}</span>}
        {n.districts.length > 0 && <span>{n.districts.map((x) => t(`districts.${x}`)).join(", ")}</span>}
      </p>
      <h3 lang={title ? undefined : "mr"}>{title ?? n.original}</h3>
      {n.text[lang] && <p>{n.text[lang]}</p>}
      <a href={n.link} target="_blank" rel="noreferrer">{t("news.read")}</a>
    </article>
  );
}

export default function News() {
  const { t, i18n } = useTranslation();
  const d = useDates();
  const lang = normalizeLang(i18n.resolvedLanguage || i18n.language);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [district, setDistrict] = useState(() => {
    try {
      return (JSON.parse(localStorage.getItem("cropsense.farm") ?? "{}").district as string) || "";
    } catch {
      return "";
    }
  });
  const [topic, setTopic] = useState("");
  const [page, setPage] = useState<NewsPage | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    fetchMeta().then(setMeta).catch(() => undefined);
  }, []);
  useEffect(() => {
    let stale = false;
    let again = 0;
    let tries = 0;
    const load = () =>
      fetchNews(district)
        .then((p) => {
          if (stale) return;
          setPage(p);
          setFailed(false);
          // The first visit of the day may arrive while new releases are still being read.
          if (p.working && tries++ < 8) again = window.setTimeout(load, 12000);
        })
        .catch(() => !stale && setFailed(true));
    void load();
    return () => {
      stale = true;
      clearTimeout(again);
    };
  }, [district, attempt]);

  const names = [...(meta?.districts ?? [])].sort((a, b) => t(`districts.${a}`).localeCompare(t(`districts.${b}`), i18n.resolvedLanguage));
  const items = page?.items.filter((n) => !topic || n.topic === topic) ?? [];
  const used = TOPICS.filter((k) => page?.items.some((n) => n.topic === k));

  return (
    <>
      <PageHeader title={t("news.title")} text={t("news.text")} />
      <div className="news-page">
        <section aria-labelledby="news-h">
          <div className="news-top">
            <h2 id="news-h">{t("news.latest")}</h2>
            <select aria-label={t("pick.district")} value={district} onChange={(e) => setDistrict(e.target.value)}>
              <option value="">{t("news.all")}</option>
              {names.map((x) => <option key={x} value={x}>{t(`districts.${x}`)}</option>)}
            </select>
          </div>
          {used.length > 1 && (
            <div className="chips" role="group" aria-label={t("news.topic")}>
              {["", ...used].map((k) => (
                <button key={k} type="button" className={topic === k ? "chip on" : "chip"} aria-pressed={topic === k} onClick={() => setTopic(k)}>
                  {t(k ? `news.topics.${k}` : "news.everything")}
                </button>
              ))}
            </div>
          )}
          {failed && (
            <div role="alert">
              <p className="error">{t("news.failed")}</p>
              <button type="button" className="btn btn-ghost" onClick={() => setAttempt((x) => x + 1)}>{t("errors.retry")}</button>
            </div>
          )}
          {!page && !failed && <p className="status" role="status">{t("news.loading")}</p>}
          {page?.working && <p className="status" role="status">{t("news.working")}</p>}
          {page && !items.length && !page.working && <p className="status">{t("news.none")}</p>}
          <div className="news-list">{items.map((n) => <NewsCard key={n.id} n={n} />)}</div>
          <p className="muted small src">
            {t("news.source")} <a href="https://mahasamvad.in/" target="_blank" rel="noreferrer" lang="mr">महासंवाद</a>. {t("news.ai")}
            {page?.updated && ` ${t("news.updated", { time: new Date(page.updated * 1000).toLocaleString(`${lang}-IN-u-nu-latn`, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) })}`}
          </p>
        </section>

        <section aria-labelledby="schemes-h" className="schemes">
          <h2 id="schemes-h">{t("news.schemes")}</h2>
          <p className="muted">{t("news.schemesText")}</p>
          {page?.schemes.map((s) => (
            <details key={s.id} open={s.id === "farmer_id"}>
              <summary>{s[lang].name}</summary>
              <p className="gives">{s[lang].gives}</p>
              <dl>
                <dt>{t("news.who")}</dt>
                <dd>{s[lang].who}</dd>
                <dt>{t("news.do")}</dt>
                <dd>{s[lang].do}</dd>
              </dl>
              <p className="scheme-links">
                {s.apply && <a className="btn btn-sm" href={s.apply} target="_blank" rel="noreferrer">{t("news.apply")}</a>}
                <a href={s.source.url} target="_blank" rel="noreferrer">{t("farm.source")} <span lang="en">{s.source.name}</span></a>
              </p>
            </details>
          ))}
          {page && <p className="muted small">{t("news.checked", { date: d.full(page.checked) })}</p>}
          <button type="button" className="btn btn-ghost" onClick={() => openAssistant()}><Icon name="chat" size={19} /> {t("news.ask")}</button>
        </section>
      </div>
    </>
  );
}
