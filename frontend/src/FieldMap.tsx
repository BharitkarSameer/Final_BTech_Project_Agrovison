import L from "leaflet";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { CircleMarker, MapContainer, Polygon, Polyline, Rectangle, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import { farmField, farmFieldDeep, fetchShapes, type DistrictShapes, type FieldDeep, type FieldLook, type Seen } from "./api";
import { useDates } from "./farmText";
import { districtAt } from "./geo";
import GreenChart from "./GreenChart";
import { useUnits } from "./units";

type Corner = [number, number];
const TILES = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
const DRAW_ZOOM = 15;
const CELL = { weak: "#e8921c", usual: "#b5d8a6", strong: "#1f6b3a" };
const LAYERS = ["green", "years", "pale"] as const;
type Layer = (typeof LAYERS)[number];
const PATCH = { years: "#c2410c", pale: "#e8c21c", rest: "#b5d8a6" };
const WHITE = { color: "#ffffff", weight: 3 };

export function acresOf(c: Corner[]) {
  const k = Math.cos((c.reduce((s, p) => s + p[0], 0) / c.length) * (Math.PI / 180));
  const xy = c.map(([lat, lon]) => [lon * 111320 * k, lat * 110574]);
  const twice = xy.reduce((s, [x1, y1], i) => {
    const [x2, y2] = xy[(i + 1) % xy.length];
    return s + x1 * y2 - x2 * y1;
  }, 0);
  return Math.abs(twice) / 2 / 4046.86;
}

/** A square of the given size with the point in the middle. */
function squareAt([lat, lon]: Corner, acres: number): Corner[] {
  const half = Math.sqrt(acres * 4046.86) / 2;
  const y = half / 110574;
  const x = half / (111320 * Math.cos(lat * (Math.PI / 180)));
  return ([[y, -x], [y, x], [-y, x], [-y, -x]] as Corner[]).map(([a, b]) => [Number((lat + a).toFixed(6)), Number((lon + b).toFixed(6))]);
}

/** Plain decimal degrees. Hindi and Marathi digits and a degree sign are fine. */
const degrees = (v: string) => {
  const x = v.replace(/[०-९]/g, (c) => String(c.charCodeAt(0) - 0x0966)).replace(/[°\sNE]/gi, "");
  return /^-?\d+(\.\d+)?$/.test(x) ? Number(x) : NaN;
};

export default function FieldMap(p: {
  district: string;
  corners: Corner[];
  acres: number;
  onCorners: (c: Corner[]) => void;
  onAcres: (a: number) => void;
  onSeen: (s: Seen) => void;
  onDeep: (d: FieldDeep) => void;
}) {
  const { t } = useTranslation();
  const { num } = useUnits();
  const d = useDates();
  const { corners } = p;
  const [open, setOpen] = useState(corners.length > 0);
  const [centre, setCentre] = useState<Corner | null>(null);
  const [me, setMe] = useState<Corner | null>(null);
  const [geo, setGeo] = useState<string | null>(null);
  const [shapes, setShapes] = useState<DistrictShapes | null>(null);
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [look, setLook] = useState<FieldLook | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deep, setDeep] = useState<FieldDeep | null>(null);
  const [layer, setLayer] = useState<Layer>("green");
  const [busyDeep, setBusyDeep] = useState(false);
  const [deepError, setDeepError] = useState<string | null>(null);
  const cornersKey = JSON.stringify(corners);
  const latest = useRef(cornersKey);
  latest.current = cornersKey;

  useEffect(() => {
    fetchShapes()
      .then((s) => {
        setShapes(s);
        const f = s.features.find((x) => x.properties.district === p.district);
        setCentre(f ? [f.properties.lat, f.properties.lon] : [19.5, 76]);
      })
      .catch(() => setCentre([19.5, 76]));
  }, [p.district]);

  useEffect(() => {
    setLook(null);
    setError(null);
    setDeep(null);
    setDeepError(null);
    setLayer("green");
  }, [cornersKey]);

  const size = corners.length >= 3 ? acresOf(corners) : 0;
  const ready = size >= 0.25 && size <= 50;
  const mid = useMemo(() => {
    const v = (look?.cells ?? []).map((c) => c[4]).sort((a, b) => a - b);
    return v[Math.floor(v.length / 2)] ?? 0;
  }, [look]);

  function locate() {
    if (!navigator.geolocation || !window.isSecureContext) {
      setGeo("fieldMap.noGeo");
      return;
    }
    setGeo("fieldMap.finding");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setMe([pos.coords.latitude, pos.coords.longitude]);
        setLat(pos.coords.latitude.toFixed(6));
        setLon(pos.coords.longitude.toFixed(6));
        setGeo(null);
      },
      () => setGeo("fieldMap.noGeo"),
      { timeout: 15000, enableHighAccuracy: true }
    );
  }

  function goTo(e: FormEvent) {
    e.preventDefault();
    const a = degrees(lat);
    const b = degrees(lon);
    if (!(a >= 15 && a <= 22.5 && b >= 72 && b <= 81.5)) {
      setGeo("fieldMap.badPoint");
      return;
    }
    setGeo(null);
    setMe([a, b]);
  }

  /** Map apps copy both numbers together, so a pasted pair fills both boxes. */
  function typeLat(v: string) {
    const pair = v.split(/[,;]/);
    if (pair.length === 2 && pair[1].trim()) {
      setLat(pair[0].trim());
      setLon(pair[1].trim());
    } else setLat(v);
  }

  const here = me && shapes ? districtAt(me[0], me[1], shapes) : p.district;
  const canSquare = me && p.acres >= 0.25 && p.acres <= 50 && (corners.length < 3 || !L.latLngBounds(corners).contains(me));

  async function check() {
    setBusy(true);
    setError(null);
    try {
      const r = await farmField(corners);
      if (latest.current !== cornersKey) return; // the farmer redrew the field while waiting
      setLook(r);
      p.onSeen({ date: r.latest.date, class: r.latest.class, bare: r.bare, weak_pct: r.weak_pct });
    } catch (e) {
      const key = (e as Error).message;
      setError(["field.crossed", "field.size", "field.cloud"].includes(key) ? `fieldMap.errors.${key.slice(6)}` : "fieldMap.errors.failed");
    } finally {
      setBusy(false);
    }
  }

  async function lookDeeper() {
    setBusyDeep(true);
    setDeepError(null);
    try {
      const r = await farmFieldDeep(corners);
      if (latest.current !== cornersKey) return;
      setDeep(r);
      p.onDeep(r);
      setLayer("years");
    } catch (e) {
      const key = (e as Error).message;
      if (latest.current === cornersKey) setDeepError(key === "field.small" || key === "field.cloud" ? `fieldMap.deep.errors.${key.slice(6)}` : "fieldMap.errors.failed");
    } finally {
      setBusyDeep(false);
    }
  }

  const years = deep?.years.enough ? deep.years : null;
  const pale = deep && deep.pale.state !== "cloud" ? deep.pale : null;
  const patches = layer === "years" ? years && { marked: years.weak, rest: years.rest } : layer === "pale" ? pale && { marked: pale.cells, rest: pale.rest } : null;
  const sample = layer === "years" && years && years.weak_pct >= 5 ? years.sample : null;

  if (!open) {
    return (
      <>
        <p className="muted">{t("fieldMap.intro")}</p>
        <p className="muted small">{t("fieldMap.privacy")}</p>
        <button type="button" className="btn btn-ghost" onClick={() => setOpen(true)}>{t("fieldMap.open")}</button>
      </>
    );
  }
  return (
    <>
      <p className="muted">{t("fieldMap.how")}</p>
      <div className="action-row">
        <button type="button" className="btn btn-ghost" onClick={locate}>{t("pick.locate")}</button>
        <button type="button" className="btn btn-ghost" disabled={!corners.length} onClick={() => p.onCorners(corners.slice(0, -1))}>{t("fieldMap.undo")}</button>
        <button type="button" className="btn btn-ghost" disabled={!corners.length} onClick={() => p.onCorners([])}>{t("fieldMap.clear")}</button>
      </div>
      <form className="point" onSubmit={goTo}>
        <div className="field">
          <label htmlFor="point-lat">{t("fieldMap.lat")}</label>
          <input id="point-lat" autoComplete="off" value={lat} placeholder="18.350500" onChange={(e) => typeLat(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="point-lon">{t("fieldMap.lon")}</label>
          <input id="point-lon" autoComplete="off" value={lon} placeholder="76.600500" onChange={(e) => setLon(e.target.value)} />
        </div>
        <button type="submit" className="btn btn-ghost" disabled={!lat.trim() || !lon.trim()}>{t("fieldMap.go")}</button>
      </form>
      <p className="muted small">{t("fieldMap.pointHelp")}</p>
      {geo && <p className={geo === "fieldMap.badPoint" ? "error small" : "muted small"} role="status">{t(geo)}</p>}
      {me && here !== p.district && (
        <p className="notice-line" role="status">
          {here ? t("fieldMap.otherDistrict", { here: t(`districts.${here}`), chosen: t(`districts.${p.district}`) }) : t("fieldMap.outside")}
        </p>
      )}
      {canSquare && (
        <div className="point-square">
          <button type="button" className="btn btn-ghost" onClick={() => p.onCorners(squareAt(me, p.acres))}>{t("fieldMap.square", { acres: num(p.acres) })}</button>
          <p className="muted small">{t("fieldMap.squareHelp")}</p>
        </div>
      )}
      {centre && (
        <div className="field-map">
          <MapContainer center={centre} zoom={10} maxZoom={19} scrollWheelZoom={false} preferCanvas>
            <TileLayer url={TILES} maxNativeZoom={18} maxZoom={19} attribution="Imagery © Esri, Maxar, Earthstar Geographics" />
            <Move centre={centre} me={me} corners={corners} />
            <Taps onTap={(c) => corners.length < 20 && p.onCorners([...corners, c])} />
            {layer === "green" && look?.cells.map((c, i) => (
              <Rectangle
                key={i}
                bounds={[[c[0], c[1]], [c[2], c[3]]]}
                interactive={false}
                pathOptions={{ stroke: false, fillOpacity: 0.8, fillColor: c[4] < mid - 0.1 ? CELL.weak : c[4] > mid + 0.1 ? CELL.strong : CELL.usual }}
              />
            ))}
            {patches && (["rest", "marked"] as const).flatMap((k) => patches[k].map((c, i) => (
              <Rectangle
                key={`${layer}${k}${i}`}
                bounds={[[c[0], c[1]], [c[2], c[3]]]}
                interactive={false}
                pathOptions={{ stroke: false, fillOpacity: k === "rest" ? 0.45 : 0.85, fillColor: k === "rest" ? PATCH.rest : PATCH[layer as "years" | "pale"] }}
              />
            )))}
            {sample?.map((c, i) => (
              <CircleMarker key={`s${i}`} center={c} radius={11} interactive={false} pathOptions={{ color: "#ffffff", weight: 2, fillColor: "#1d2a44", fillOpacity: 1 }}>
                <Tooltip permanent direction="center" className="sample-tag">{i ? "B" : "A"}</Tooltip>
              </CircleMarker>
            ))}
            {corners.length >= 3 && <Polygon positions={corners} interactive={false} pathOptions={{ ...WHITE, fillOpacity: look ? 0 : 0.15 }} />}
            {corners.length === 2 && <Polyline positions={corners} interactive={false} pathOptions={WHITE} />}
            {corners.map((c, i) => (
              <CircleMarker key={i} center={c} radius={6} interactive={false} pathOptions={{ color: "#ffffff", weight: 2, fillColor: "#17663c", fillOpacity: 1 }} />
            ))}
            {me && <CircleMarker center={me} radius={8} interactive={false} pathOptions={{ color: "#ffffff", weight: 2, fillColor: "#2a78d6", fillOpacity: 1 }} />}
          </MapContainer>
        </div>
      )}
      <p role="status">
        {corners.length < 3 ? t("fieldMap.corners", { n: corners.length }) : t("fieldMap.size", { acres: num(size) })}{" "}
        {ready && Math.abs(size - p.acres) / p.acres > 0.1 && (
          <button type="button" className="text-btn" onClick={() => p.onAcres(Math.round(size * 10) / 10)}>{t("fieldMap.useSize")}</button>
        )}
      </p>
      {corners.length >= 3 && !ready && <p className="error">{t("fieldMap.errors.size")}</p>}
      <button type="button" className="btn" disabled={!ready || busy} onClick={check}>{t(busy ? "fieldMap.busy" : "fieldMap.check")}</button>
      {busy && <p className="muted small" role="status">{t("fieldMap.wait")}</p>}
      {error && <p className="error" role="alert">{t(error)}</p>}

      {look && (
        <div className="field-look">
          {look.land && <p className="notice-line" role="status"><strong>{t("fieldMap.land.title")}</strong> {t(`fieldMap.land.${look.land}`)}</p>}
          {deep && (
            <div className="layer-tabs" role="group" aria-label={t("fieldMap.deep.layers")}>
              {LAYERS.map((k) => (
                <button key={k} type="button" aria-pressed={layer === k} className={layer === k ? "on" : ""} onClick={() => setLayer(k)}>{t(`fieldMap.deep.tab.${k}`)}</button>
              ))}
            </div>
          )}
          {layer === "green" && (
            <>
              <h3>{t(look.bare ? "fieldMap.bare" : `fieldMap.class.${look.latest.class}`)}</h3>
              <p>
                {t("fieldMap.rank", { date: d.full(look.latest.date), n: look.latest.rank })}{" "}
                {look.age_days > 12 && t("fieldMap.old", { n: look.age_days })}
              </p>
              {!look.bare && look.weak_pct >= 5 && <p><strong>{t("fieldMap.weak", { pct: look.weak_pct })}</strong></p>}
              <p className="legend">
                {(["weak", "usual", "strong"] as const).map((k) => <span key={k}><i style={{ background: CELL[k] }} />{t(`fieldMap.key.${k}`)}</span>)}
              </p>
              {look.series.length > 1 && <GreenChart rows={look.series} />}
              <p className="notice-line">{t("fieldMap.caution")}</p>
            </>
          )}
          {deep && layer === "years" && (
            <>
              <h3>{t(!years ? "fieldMap.deep.years.few" : years.weak_pct >= 5 ? "fieldMap.deep.years.weak" : "fieldMap.deep.years.none", { pct: years?.weak_pct })}</h3>
              <p>{t(years ? "fieldMap.deep.years.based" : "fieldMap.deep.years.fewWhy", { n: deep.years.seasons, from: deep.years.from })}</p>
              {years && (
                <p className="legend">
                  <span><i style={{ background: PATCH.years }} />{t("fieldMap.deep.years.key")}</span>
                  <span><i style={{ background: PATCH.rest }} />{t("fieldMap.deep.years.rest")}</span>
                </p>
              )}
              {sample && (
                <div className="todo">
                  <strong>{t("fieldMap.deep.sample.title")}</strong>
                  <ol>
                    {sample.map((c, i) => (
                      <li key={i}>
                        {t(i ? "fieldMap.deep.sample.b" : "fieldMap.deep.sample.a")}{" "}
                        <a href={`https://www.google.com/maps/search/?api=1&query=${c[0]},${c[1]}`} target="_blank" rel="noreferrer">{c[0]}, {c[1]}</a>
                      </li>
                    ))}
                  </ol>
                  <p>{t("fieldMap.deep.sample.why")}</p>
                </div>
              )}
              {years && <p className="notice-line">{t("fieldMap.deep.years.caution")}</p>}
            </>
          )}
          {deep && layer === "pale" && (
            <>
              <h3>{t(`fieldMap.deep.pale.${deep.pale.state}`, { pct: pale?.pct })}</h3>
              {pale && pale.state !== "bare" && <p>{t("fieldMap.deep.pale.based", { a: d.day(pale.dates[1]), b: d.day(pale.dates[0]) })}</p>}
              {pale && pale.state !== "bare" && (
                <p className="legend">
                  <span><i style={{ background: PATCH.pale }} />{t("fieldMap.deep.pale.key")}</span>
                  <span><i style={{ background: PATCH.rest }} />{t("fieldMap.deep.pale.rest")}</span>
                </p>
              )}
              {pale?.state === "pale" && (
                <div className="todo">
                  <strong>{t("fieldMap.deep.pale.todo")}</strong>
                  <ol>{[1, 2, 3].map((n) => <li key={n}>{t(`fieldMap.deep.pale.do${n}`)}</li>)}</ol>
                </div>
              )}
              <p className="notice-line">{t("fieldMap.deep.pale.caution")}</p>
            </>
          )}
          {!deep && !look.land && (
            <div className="deeper">
              <div>
                <strong>{t("fieldMap.deep.title")}</strong>
                <p className="muted small">{t("fieldMap.deep.text")}</p>
              </div>
              <button type="button" className="btn btn-ghost" disabled={busyDeep} onClick={lookDeeper}>{t(busyDeep ? "fieldMap.busy" : "fieldMap.deep.button")}</button>
            </div>
          )}
          {busyDeep && <p className="muted small" role="status">{t("fieldMap.deep.wait")}</p>}
          {deepError && <p className="error" role="alert">{t(deepError)}</p>}
        </div>
      )}
      <p className="muted small">{t("fieldMap.privacy")}</p>
      <p className="muted small src" lang="en">
        Contains modified Copernicus Sentinel-2 data, read through{" "}
        <a href="https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a" target="_blank" rel="noreferrer">Microsoft Planetary Computer</a>.
        Farmland mask: ESA WorldCover 2021.
      </p>
    </>
  );
}

/** Below the drawing zoom a field is a few pixels wide, so a tap brings the map closer instead of placing a corner. */
function Taps({ onTap }: { onTap: (c: Corner) => void }) {
  const map = useMapEvents({
    click(e) {
      if (map.getZoom() < DRAW_ZOOM) map.setView(e.latlng, Math.min(DRAW_ZOOM + 1, map.getZoom() + 3));
      else onTap([Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6))]);
    },
  });
  return null;
}

function Move({ centre, me, corners }: { centre: Corner; me: Corner | null; corners: Corner[] }) {
  const map = useMap();
  useEffect(() => {
    if (corners.length) map.fitBounds(L.latLngBounds(corners), { maxZoom: 17, padding: [40, 40] });
    else map.setView(centre, 10);
  }, [centre]); // not on every corner: the map must hold still while the farmer is drawing
  useEffect(() => {
    if (me) map.setView(me, 17);
  }, [me]);
  return null;
}
