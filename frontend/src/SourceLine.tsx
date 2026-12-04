import { useTranslation } from "react-i18next";
import type { Source } from "./api";

export default function SourceLine({ s, page }: { s: Source | null; page?: number | string | null }) {
  const { t } = useTranslation();
  if (!s) return null;
  return (
    <p className="muted small src">
      {t("farm.source")} <a href={s.url} target="_blank" rel="noreferrer" lang="en">{s.title}</a>
      <span lang="en">, {s.publisher}</span>
      {page ? `, ${t(typeof page === "string" && page.includes("–") ? "farm.pages" : "farm.page", { n: page })}` : ""}
    </p>
  );
}
