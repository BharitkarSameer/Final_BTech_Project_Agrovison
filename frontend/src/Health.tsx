import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import {
  analyzePlant,
  deletePlantScan,
  plantHealthStatus,
  plantHistory,
  type PlantHistoryItem,
  type PlantScan,
} from "./api";
import { useLeafText } from "./leafCopy";
import { PageHeader } from "./SiteChrome";

/** Cotton and sugarcane have their own model, which only works when the farmer picks the crop. */
const FIELD_CROPS = ["Cotton", "Sugarcane"];
const CROP_HINTS = ["", ...FIELD_CROPS, "Tomato", "Potato", "Corn (Maize)", "Apple", "Bell Pepper"];

function statusClass(status: string) {
  const key = status.toLowerCase();
  if (key === "healthy") return "ok";
  if (key === "diseased") return "bad";
  return "warn";
}

export default function Health() {
  const { t } = useTranslation();
  const tx = useLeafText();
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const [params] = useSearchParams();
  const [crop, setCrop] = useState(() => CROP_HINTS.find((c) => c === params.get("crop")) ?? "");
  const [preview, setPreview] = useState<string | null>(null);
  const [file, setFile] = useState<Blob | null>(null);
  const [cameraOn, setCameraOn] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [modelInfo, setModelInfo] = useState<{ model_loaded: boolean; model_version: string; classes_count: number; storage_backend: string } | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);
  const [result, setResult] = useState<PlantScan | null>(null);
  const [history, setHistory] = useState<PlantHistoryItem[]>([]);

  useEffect(() => {
    plantHealthStatus()
      .then((s) => setModelInfo(s))
      .catch((e: Error) => setModelError(e.message));
    refreshHistory();
    return () => stopCamera();
  }, []);

  function refreshHistory() {
    plantHistory()
      .then((d) => setHistory(d.scans || []))
      .catch(() => setHistory([]));
  }

  function stopCamera() {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
  }

  function useBlob(blob: Blob) {
    stopCamera();
    if (preview) URL.revokeObjectURL(preview);
    setPreview(URL.createObjectURL(blob));
    setFile(blob);
    setResult(null);
    setError(null);
  }

  async function startCamera() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraOn(true);
      setFile(null);
      if (preview) URL.revokeObjectURL(preview);
      setPreview(null);
      setResult(null);
    } catch (e: any) {
      setError(t("health.cameraBlocked"));
    }
  }

  function capture() {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0);
    canvas.toBlob(
      (blob) => {
        if (blob) useBlob(blob);
      },
      "image/jpeg",
      0.92
    );
  }

  function onFile(list: FileList | null) {
    const next = list?.[0];
    if (!next) return;
    if (!next.type.startsWith("image/")) {
      setError(t("health.badFile"));
      return;
    }
    useBlob(next);
  }

  async function analyze() {
    if (!file) {
      setError(t("health.needPhoto"));
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const scan = await analyzePlant(file, crop || undefined);
      setResult(scan);
      refreshHistory();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function removeScan(id: string) {
    try {
      await deletePlantScan(id);
      setHistory((rows) => rows.filter((row) => row.scan_id !== id));
    } catch (e: any) {
      setError(e.message);
    }
  }

  const sick = result?.health_status === "Diseased";
  const causes = (result?.top_candidates ?? []).filter((c) => c.condition !== "Healthy").slice(0, 3);

  return (
    <>
      <PageHeader
        title={t("health.title")}
        text={t("health.text")}
      />

      <p className="notice-line">{t("health.experimental")}</p>

      <section className="panel">
        <h2>{t("health.scan")}</h2>
        <p className="muted">
          {t("health.help")}{" "}
          {(modelError || (modelInfo && !modelInfo.model_loaded)) && t("health.modelMissing")}
        </p>

        <div className="scan-stage">
          <video
            ref={videoRef}
            className={cameraOn ? "scan-media" : "scan-hidden"}
            playsInline
            muted
            autoPlay
          />
          {!cameraOn && preview && (
            <img className="scan-media" src={preview} alt={t("health.previewAlt")} />
          )}
          {!cameraOn && !preview && <div className="scan-empty">{t("health.empty")}</div>}
        </div>

        <div className="scan-actions">
          {cameraOn ? (
            <button className="btn" type="button" onClick={capture}>
              {t("health.capture")}
            </button>
          ) : (
            <button className="btn btn-ghost" type="button" onClick={startCamera}>
              {t("health.camera")}
            </button>
          )}
          <button className="btn btn-ghost" type="button" onClick={() => fileRef.current?.click()}>
            {t("health.upload")}
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            hidden
            onChange={(e) => onFile(e.target.files)}
          />
        </div>

        <label style={{ marginTop: 12 }}>{t("health.hint")}</label>
        <div className="chips">
          {CROP_HINTS.map((name) => (
            <button
              type="button"
              key={name || "auto"}
              className={crop === name ? "chip on" : "chip"}
              onClick={() => {
                setCrop(name);
                setResult(null);
              }}
            >
              {name ? t(`plants.${name}`, { defaultValue: name }) : t("health.auto")}
            </button>
          ))}
        </div>

        <p className="muted small">{t(FIELD_CROPS.includes(crop) ? `health.tested.${crop}` : crop ? "health.tested.older" : "health.pickCrop")}</p>

        <button className="btn btn-block" type="button" disabled={busy || !file} onClick={analyze}>
          {busy ? t("health.reading") : t("health.analyze")}
        </button>
        {error && <p className="error">{error}</p>}
      </section>

      {result && (
        <section className="result" aria-live="polite">
          <h2 className={`verdict ${statusClass(result.health_status)}`}>{t(`health.verdict.${result.health_status}`)}</h2>
          <p>{t(`health.say.${result.health_status}`)}</p>
          {/* The right disease is usually among the first three, but the first one alone is right only half the time. */}
          {sick && (
            <ul className="scan-list">
              {causes.map((c) => (
                <li key={`${c.crop}-${c.condition}`}>
                  <strong>{tx(c.condition)}</strong> ({t(`plants.${c.crop}`, { defaultValue: c.crop })})
                </li>
              ))}
            </ul>
          )}
          {result.crop_match_warning && crop && (
            <p className="error">
              {result.looks_like
                ? t("health.cropMismatch", {
                    selected: t(`plants.${crop}`, { defaultValue: crop }),
                    detected: t(`plants.${result.looks_like}`, { defaultValue: result.looks_like }),
                  })
                : t("health.notThisCrop", { selected: t(`plants.${crop}`, { defaultValue: crop }) })}
            </p>
          )}
          {result.health_status !== "Healthy" && <p className="notice-line">{t("health.officer")}</p>}
          {sick && (
            <details>
              <summary>{t("health.about", { disease: tx(result.disease) })}</summary>
              <Advice title={t("health.symptoms")} items={result.symptoms} tx={tx} />
              {result.causes && (
                <>
                  <h3>{t("health.cause")}</h3>
                  <p className="muted">{tx(result.causes)}</p>
                </>
              )}
              <Advice title={t("health.prevention")} items={result.preventive_measures} tx={tx} />
              <Advice title={t("health.management")} items={result.management_practices} tx={tx} />
              <Advice title={t("health.next")} items={result.next_steps} tx={tx} />
              {result.source && (
                <p className="muted small">
                  {t("health.source")} <a href={result.source.url} target="_blank" rel="noreferrer">{result.source.name}</a>
                </p>
              )}
            </details>
          )}
          <p className="muted small">{t("health.model", { version: result.model_version })}</p>
        </section>
      )}

      <section className="panel">
        <h2>{t("health.recent")}</h2>
        <p className="muted small">{history.length ? t("health.kept") : t("health.noHistory")}</p>
        <div className="history-grid">
          {history.map((scan) => (
            <article key={scan.scan_id} className="history-card">
              {scan.image_url && <img src={scan.image_url} alt="" />}
              <div>
                <span className={`health-pill ${statusClass(scan.health_status)}`}>{t(`health.status.${scan.health_status}`, { defaultValue: scan.health_status })}</span>
                <strong>
                  {t(`plants.${scan.crop}`, { defaultValue: scan.crop })}
                  {scan.health_status === "Diseased" && ` · ${tx(scan.disease)}?`}
                </strong>
                <span className="muted">
                  {scan.timestamp?.slice(0, 16).replace("T", " ")}
                </span>
                <button className="text-btn" type="button" onClick={() => removeScan(scan.scan_id)}>
                  {t("health.remove")}
                </button>
              </div>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}

function Advice({ title, items, tx }: { title: string; items?: string[]; tx: (text?: string | null) => string }) {
  if (!items?.length) return null;
  return (
    <>
      <h3>{title}</h3>
      <ul className="scan-list">
        {items.map((item) => (
          <li key={item}>{tx(item)}</li>
        ))}
      </ul>
    </>
  );
}
