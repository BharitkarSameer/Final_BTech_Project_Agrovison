import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import {
  farmChoices,
  farmWeather,
  fetchMeta,
  myFarm,
  saveFarm,
  SEASONS,
  WATERS,
  type CropChoice,
  type FarmBody,
  type FarmResult,
  type FarmWeather,
  type Meta,
} from "./api";
import CompareCrops from "./CompareCrops";
import FarmResults from "./FarmResults";
import { money, read, saleUnit, SOWN_ONCE, type CropNotes, type Harvest } from "./farmText";
import { Choice, seasonNow } from "./Recommend";
import { PageHeader } from "./SiteChrome";

const KEY = "cropsense.farm";
const SHOWN = 6;

type Saved = {
  district: string;
  season: string;
  water: string;
  acres: string;
  crop: string;
  ph: string;
  n: string;
  p: string;
  k: string;
  corners: [number, number][];
  /** Dates, prices and harvests belong to one crop, so changing crop does not mix them up. */
  crops: Record<string, CropNotes>;
};

const NO_HARVEST: Harvest = { year: "", qty: "", acres: "" };
const NO_NOTES: CropNotes = { sowing: "", price: "", cost: "", harvests: [NO_HARVEST] };
const fresh = (): Saved => ({
  district: "", season: seasonNow(), water: "limited", acres: "", crop: "", ph: "", n: "", p: "", k: "", corners: [], crops: {},
});

function load(): Saved {
  try {
    return { ...fresh(), ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
  } catch {
    return fresh();
  }
}

const usable = (v: number | null) => (v === null || Number.isNaN(v) ? null : v);

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const inDays = (n: number) => iso(new Date(Date.now() + n * 86400000));

/** Crop years run from July: 2025-26 covers kharif 2025 and rabi 2025-26. */
function cropYears() {
  const now = new Date();
  const start = now.getMonth() >= 6 ? now.getFullYear() : now.getFullYear() - 1;
  return Array.from({ length: 8 }, (_, i) => `${start - i}-${String((start - i + 1) % 100).padStart(2, "0")}`);
}

export default function Farm() {
  const { t, i18n } = useTranslation();
  const [params, setParams] = useSearchParams();
  const [f, setF] = useState<Saved>(load);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [choices, setChoices] = useState<CropChoice[] | null>(null);
  const [all, setAll] = useState(false);
  const [result, setResult] = useState<FarmResult | null>(null);
  const [weather, setWeather] = useState<FarmWeather | null | "failed">(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  // A link from a crop page fills in the same crop. The address is then cleaned, so a reload keeps later edits.
  useEffect(() => {
    const from = Object.fromEntries(["district", "season", "water", "crop", "ph"].flatMap((k) => (params.get(k) ? [[k, params.get(k)!]] : [])));
    if (!Object.keys(from).length) return;
    // A field drawn in one district does not belong to another.
    setF((x) => ({ ...x, ...from, corners: from.district && from.district !== x.district ? [] : x.corners }));
    setParams({}, { replace: true });
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(f));
    } catch {
      // Private windows may refuse; the page still works for this visit.
    }
  }, [f]);

  useEffect(() => {
    fetchMeta().then(setMeta).catch(() => setError("errors.offline"));
  }, [attempt]);

  const ph = usable(read(f.ph, 3, 11));
  useEffect(() => {
    if (!f.district) {
      setChoices(null);
      return;
    }
    let stale = false;
    farmChoices({ district: f.district, season: f.season, water: f.water, ph })
      .then((c) => {
        if (stale) return;
        setChoices(c);
        setError(null);
      })
      .catch(() => {
        if (stale) return;
        setChoices(null);
        setError("errors.failed");
      });
    return () => {
      stale = true;
    };
  }, [f.district, f.season, f.water, ph, attempt]);

  const chosen = choices?.find((c) => c.crop === f.crop) ?? null;
  const notesFor = (crop: string) => f.crops[`${crop}|${f.season}`] ?? NO_NOTES;
  const notes = notesFor(f.crop);
  const unit = saleUnit(f.crop);
  const set = (next: Partial<Saved>) => setF((x) => ({ ...x, ...next }));
  const noteFor = (crop: string, next: Partial<CropNotes>) =>
    setF((x) => {
      const key = `${crop}|${x.season}`;
      return { ...x, crops: { ...x.crops, [key]: { ...(x.crops[key] ?? NO_NOTES), ...next } } };
    });
  const note = (next: Partial<CropNotes>) => noteFor(f.crop, next);
  const harvest = (i: number, next: Partial<Harvest>) =>
    note({ harvests: notes.harvests.map((h, j) => (j === i ? { ...h, ...next } : h)) });

  const acres = usable(read(f.acres, 0.05, 1000));
  const badDate = (d: string) => d !== "" && !(d >= inDays(-545) && d <= inDays(365));
  const sowingBad = badDate(notes.sowing);
  const sown = !SOWN_ONCE.includes(f.crop);

  const bodyFor = (crop: string): FarmBody | null => {
    if (!acres) return null;
    const notes = notesFor(crop);
    const unit = saleUnit(crop);
    const c = f.corners;
    const mean = (i: 0 | 1) => Math.round((c.reduce((s, p) => s + p[i], 0) / c.length) * 10) / 10;
    const price = usable(read(notes.price, 1, 200000 * unit.quintals));
    return {
      district: f.district,
      crop,
      season: f.season,
      water: f.water,
      acres,
      sowing: !SOWN_ONCE.includes(crop) && notes.sowing && !badDate(notes.sowing) ? notes.sowing : null,
      price: price === null ? null : price / unit.quintals,
      cost_per_acre: usable(read(notes.cost, 0, 2000000)),
      soil: { ph, n: usable(read(f.n, 0, 2000)), p: usable(read(f.p, 0, 500)), k: usable(read(f.k, 0, 5000)) },
      harvests: notes.harvests.flatMap((h) => {
        const q = usable(read(h.qty, 0, 100000 / unit.quintals));
        const a = h.acres.trim() ? usable(read(h.acres, 0.05, 1000)) : acres;
        return h.year && q !== null && a ? [{ year: h.year, quintals: q * unit.quintals, acres: a }] : [];
      }),
      place: c.length >= 3 ? { lat: mean(0), lon: mean(1) } : null, // about 10 km: enough for weather
    };
  };
  const body = useMemo(() => (chosen ? bodyFor(f.crop) : null), [chosen, f, acres, ph]);

  const bodyKey = body ? JSON.stringify(body) : "";
  useEffect(() => {
    if (body) saveFarm(body);
    else if (meta && (!f.crop || !acres)) saveFarm(null); // cleared by the farmer, not just still loading
  }, [bodyKey, meta, f.crop, acres]);
  useEffect(() => {
    if (!body) {
      setResult(null);
      return;
    }
    let stale = false;
    const wait = setTimeout(() => {
      myFarm(body)
        .then((r) => {
          if (stale) return;
          setResult(r);
          setError(null);
        })
        .catch(() => !stale && setError("errors.failed"));
    }, 350);
    return () => {
      stale = true;
      clearTimeout(wait);
    };
  }, [bodyKey, attempt]);

  const weatherKey = body ? JSON.stringify([body.district, body.place, body.sowing]) : "";
  useEffect(() => {
    setWeather(null);
    if (!body) return;
    let stale = false;
    const wait = setTimeout(() => {
      farmWeather(body).then((w) => !stale && setWeather(w)).catch(() => !stale && setWeather("failed"));
    }, 350);
    return () => {
      stale = true;
      clearTimeout(wait);
    };
  }, [weatherKey, attempt]);

  const names = [...(meta?.districts ?? [])].sort((a, b) =>
    t(`districts.${a}`).localeCompare(t(`districts.${b}`), i18n.resolvedLanguage)
  );
  const years = cropYears();
  const list = choices && (all ? choices : choices.filter((c, i) => i < SHOWN || c.crop === f.crop));

  return (
    <>
      <PageHeader title={t("farm.title")} text={t("farm.text")} />
      <div className="pick farm-form">
        <section className="panel">
          <h2>{t("farm.fieldTitle")}</h2>
          <div className="field">
            <label htmlFor="farm-district">{t("pick.district")}</label>
            <select id="farm-district" value={f.district} onChange={(e) => set({ district: e.target.value, corners: [] })}>
              <option value="">{t("pick.choose")}</option>
              {names.map((d) => <option key={d} value={d}>{t(`districts.${d}`)}</option>)}
            </select>
          </div>
          <Num id="acres" label={t("farm.acres")} value={f.acres} lo={0.05} hi={1000} hint={t("farm.acresHint")} onChange={(v) => set({ acres: v })} />
          <Choice legend={t("pick.season")} options={SEASONS} value={f.season} k="seasons" onPick={(v) => set({ season: v })} />
          <Choice legend={t("pick.water")} options={WATERS} value={f.water} k="waters" onPick={(v) => set({ water: v })} />
        </section>

        <section className="panel">
          <h2>{t("farm.cropTitle")}</h2>
          {!f.district && <p className="muted">{t("farm.cropWait")}</p>}
          {choices?.length === 0 && <p className="muted">{t("farm.cropNone")}</p>}
          {list && list.length > 0 && (
            <>
              <p className="muted small">{t("farm.cropNote")}</p>
              <fieldset className="crop-pick">
                <legend className="sr">{t("farm.cropTitle")}</legend>
                {list.map((c) => (
                  <label key={c.crop} className={c.crop === f.crop ? "on" : ""}>
                    <input type="radio" name="farm-crop" checked={c.crop === f.crop} onChange={() => set({ crop: c.crop })} />
                    <strong>{t(`crops.${c.crop}`)}</strong>
                    <em>{t(`fit.${c.fit}`)}</em>
                    <span>
                      {c.value_per_acre
                        ? t("farm.perAcre", { v: money(c.value_per_acre) })
                        : t("farm.noPrice")}
                    </span>
                  </label>
                ))}
              </fieldset>
              {choices!.length > SHOWN && (
                <button type="button" className="text-btn" onClick={() => setAll((v) => !v)}>
                  {all ? t("results.less") : t("results.more", { n: choices!.length - list.length })}
                </button>
              )}
            </>
          )}
        </section>
      </div>

      {choices && (
        <CompareCrops
          choices={choices}
          chosen={f.crop}
          bodyFor={bodyFor}
          notesFor={notesFor}
          onNote={noteFor}
          onChoose={(crop) => set({ crop })}
        />
      )}

      {chosen && (
        <section className="panel farm-more">
          <h2>{t("farm.moreTitle", { crop: t(`crops.${f.crop}`) })}</h2>
          <p className="muted">{t("farm.moreText")}</p>
          {sown && (
            <div className="field narrow">
              <label htmlFor="sowing">{t("farm.sowing")}</label>
              <input
                id="sowing"
                type="date"
                value={notes.sowing}
                min={inDays(-545)}
                max={inDays(365)}
                aria-invalid={sowingBad}
                onChange={(e) => note({ sowing: e.target.value })}
              />
              <p className={sowingBad ? "error small" : "muted small"}>{t(sowingBad ? "farm.sowingBad" : "farm.sowingHint")}</p>
            </div>
          )}

          <details>
            <summary>{t("farm.harvestTitle")}</summary>
            <p className="muted small">
              {t("farm.harvestText")}
              {["cotton", "rice"].includes(f.crop) && ` ${t(`farm.sold.${f.crop}`)}`}
            </p>
            {notes.harvests.map((h, i) => (
              <div className="harvest" key={i}>
                <div className="field">
                  <label htmlFor={`hy${i}`}>{t("farm.year")}</label>
                  <select id={`hy${i}`} value={h.year} onChange={(e) => harvest(i, { year: e.target.value })}>
                    <option value="">{t("farm.yearPick")}</option>
                    {years.map((y) => <option key={y} value={y}>{y}</option>)}
                  </select>
                </div>
                <Num id={`hq${i}`} label={t(`farm.qty.${unit.key}`)} value={h.qty} lo={0} hi={100000 / unit.quintals} onChange={(v) => harvest(i, { qty: v })} />
                <Num id={`ha${i}`} label={t("farm.harvestAcres")} value={h.acres} lo={0.05} hi={1000} placeholder={f.acres} onChange={(v) => harvest(i, { acres: v })} />
              </div>
            ))}
            {notes.harvests.length < 3 && (
              <button type="button" className="text-btn" onClick={() => note({ harvests: [...notes.harvests, NO_HARVEST] })}>
                {t("farm.harvestAdd")}
              </button>
            )}
          </details>

          <details id="my-price">
            <summary>{t("farm.moneyTitle")}</summary>
            <div className="two">
              <Num
                id="price"
                label={t(`farm.price.${unit.key}`)}
                value={notes.price}
                lo={1}
                hi={200000 * unit.quintals}
                hint={t("farm.priceHint")}
                placeholder={result?.official_price ? money(result.official_price.rs * unit.quintals) : ""}
                onChange={(v) => note({ price: v })}
              />
              <Num id="cost" label={t("farm.cost")} value={notes.cost} lo={0} hi={2000000} hint={t("farm.costHint")} onChange={(v) => note({ cost: v })} />
            </div>
          </details>

          <details>
            <summary>{t("farm.soilTitle")}</summary>
            <p className="muted small">{t("farm.soilText")}</p>
            <div className="two four">
              <Num id="sph" label="pH" value={f.ph} lo={3} hi={11} onChange={(v) => set({ ph: v })} />
              <Num id="sn" label={t("farm.soilN")} value={f.n} lo={0} hi={2000} onChange={(v) => set({ n: v })} />
              <Num id="sp" label={t("farm.soilP")} value={f.p} lo={0} hi={500} onChange={(v) => set({ p: v })} />
              <Num id="sk" label={t("farm.soilK")} value={f.k} lo={0} hi={5000} onChange={(v) => set({ k: v })} />
            </div>
          </details>
        </section>
      )}

      <p className="muted small farm-privacy">
        {t("farm.privacy")}{" "}
        <button type="button" className="text-btn" onClick={() => window.confirm(t("farm.clearAsk")) && setF(fresh())}>{t("farm.clear")}</button>
      </p>

      {error && (
        <div className="panel" role="alert">
          <p className="error">{t(error)}</p>
          <button type="button" className="btn btn-ghost" onClick={() => setAttempt((n) => n + 1)}>{t("errors.retry")}</button>
        </div>
      )}
      {!body && !error && <p className="status">{t(chosen ? "farm.needAcres" : "farm.start")}</p>}
      {body && result && result.crop === f.crop && (
        <FarmResults
          r={result}
          weather={weather}
          body={body}
          advice={Boolean(meta?.advice)}
          corners={f.corners}
          onCorners={(corners) => set({ corners })}
          onAcres={(a) => set({ acres: String(a) })}
        />
      )}
    </>
  );
}

function Num(p: {
  id: string;
  label: string;
  value: string;
  lo: number;
  hi: number;
  hint?: string;
  placeholder?: string;
  onChange: (v: string) => void;
}) {
  const { t } = useTranslation();
  const bad = Number.isNaN(read(p.value, p.lo, p.hi) ?? 0);
  return (
    <div className="field">
      <label htmlFor={p.id}>{p.label}</label>
      <input
        id={p.id}
        inputMode="decimal"
        autoComplete="off"
        value={p.value}
        placeholder={p.placeholder}
        aria-invalid={bad}
        aria-describedby={`${p.id}-help`}
        onChange={(e) => p.onChange(e.target.value)}
      />
      <p id={`${p.id}-help`} className={bad ? "error small" : "muted small"}>
        {bad ? t("farm.numBad", { lo: p.lo.toLocaleString("en-IN"), hi: p.hi.toLocaleString("en-IN") }) : p.hint}
      </p>
    </div>
  );
}
