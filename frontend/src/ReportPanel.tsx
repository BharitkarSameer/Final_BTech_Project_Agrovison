import { useState } from "react";
import { useTranslation } from "react-i18next";
import { farmReport, type RoadBody } from "./api";
import { costSheet, moneyAsk, type CropNotes, type MachineNotes, type WhoNotes } from "./farmText";

type Props = {
  plan: RoadBody;
  notes: CropNotes;
  machine: MachineNotes;
  corners: [number, number][];
  who: WhoNotes;
  onWho: (next: Partial<WhoNotes>) => void;
};

/** The whole plan as a PDF to print or send. */
export default function ReportPanel({ plan, notes, machine, corners, who, onWho }: Props) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<"en" | "mr" | null>(null);
  const [done, setDone] = useState<{ key: string; file: string } | null>(null);
  const [failed, setFailed] = useState(false);

  const ask = { ...plan, ...moneyAsk(notes, machine), sheet: costSheet(notes.sheet), corners: corners.length < 3 ? [] : corners.map(([lat, lon]) => ({ lat, lon })), who };
  const key = JSON.stringify(ask);
  const make = async (language: "en" | "mr") => {
    setBusy(language);
    setFailed(false);
    setDone(null);
    try {
      const { blob, file } = await farmReport({ ...ask, language });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = file;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000); // some phones read the file a moment later
      setDone({ key, file });
    } catch {
      setFailed(true);
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="panel" id="farm-report">
      <h2>{t("farm.parts.report")}</h2>
      <p>{t("report.text")}</p>
      <details>
        <summary>{t("report.who")}</summary>
        <div className="harvest">
          {(["name", "village", "taluka"] as const).map((k) => (
            <div className="field" key={k}>
              <label htmlFor={`who-${k}`}>{t(`report.${k}`)}</label>
              <input id={`who-${k}`} value={who[k]} maxLength={60} autoComplete="off" onChange={(e) => onWho({ [k]: e.target.value })} />
            </div>
          ))}
        </div>
        <p className="muted small">{t("report.whoNote")}</p>
      </details>
      <div className="action-row" role="group" aria-label={t("report.lang")}>
        {(["en", "mr"] as const).map((l) => (
          <button key={l} type="button" className="btn" disabled={busy !== null} onClick={() => make(l)}>
            {t(`report.${l}`)}
          </button>
        ))}
      </div>
      <div role="status">
        {busy && <p className="muted">{t("report.wait")}</p>}
        {done?.key === key && <p>{t("report.done")} <span className="file-name">{done.file}</span></p>}
      </div>
      {failed && <p className="error" role="alert">{t("report.failed")}</p>}
      <p className="muted small">{t("report.note")}</p>
    </section>
  );
}
