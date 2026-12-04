import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import {
  farmChoices,
  farmRoad,
  farmWeather,
  fetchMeta,
  myFarm,
  saveFarm,
  SEASONS,
  WATERS,
  type CropChoice,
  type FarmBody,
  type FieldDeep,
  type FarmResult,
  type FarmWeather,
  type Meta,
  type Road,
  type RoadBody,
  type Seen,
} from "./api";
import AboutLand from "./AboutLand";
import CompareCrops from "./CompareCrops";
import FarmResults from "./FarmResults";
import FieldMap from "./FieldMap";
import { LEAF_CROPS, money, read, saleUnit, SOWN_ONCE, type CropNotes, type Harvest, type MachineNotes, type WhoNotes } from "./farmText";
import Num from "./Num";
import { Choice, seasonNow } from "./Recommend";
import { PageHeader } from "./SiteChrome";
import TwoCrops from "./TwoCrops";

const KEY = "cropsense.farm";
const SHOWN = 6;
const SOILS = ["light", "medium", "heavy"];
const METHODS = ["flood", "sprinkler", "drip"];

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
  /** The last satellite reading of these corners. */
  seen: Seen | null;
  soilType: string;
  method: string;
  machine: MachineNotes;
  who: WhoNotes;
  /** Dates, prices and harvests belong to one crop, so changing crop does not mix them up. */
  crops: Record<string, CropNotes>;
};

const NO_HARVEST: Harvest = { year: "", qty: "", acres: "" };
const NO_NOTES: CropNotes = { sowing: "", price: "", cost: "", harvests: [NO_HARVEST], growing: false, fed: "", days: "", waterings: [], checks: [], done: {}, flowered: "", sheet: {}, target: "" };
const NO_MACHINE: MachineNotes = { kind: "tractor", price: "", rent: "", run: "", acres: "", interest: "" };
const fresh = (): Saved => ({
  district: "", season: seasonNow(), water: "limited", acres: "", crop: "", ph: "", n: "", p: "", k: "", corners: [], seen: null, soilType: "medium", method: "flood", machine: NO_MACHINE, who: { name: "", village: "", taluka: "" }, crops: {},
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
  const [road, setRoad] = useState<Road | { available: false } | null | "failed">(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [deep, setDeep] = useState<{ at: string; data: FieldDeep } | null>(null);

  // A link from a crop page fills in the same crop. The address is then cleaned, so a reload keeps later edits.
  useEffect(() => {
    const from = Object.fromEntries(["district", "season", "water", "crop", "ph"].flatMap((k) => (params.get(k) ? [[k, params.get(k)!]] : [])));
    if (!Object.keys(from).length) return;
    // A field drawn in one district does not belong to another.
    setF((x) => ({ ...x, ...from, ...(from.district && from.district !== x.district && { corners: [], seen: null }) }));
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
  const notesFor = (crop: string) => ({ ...NO_NOTES, ...f.crops[`${crop}|${f.season}`] });
  const notes = notesFor(f.crop);
  const unit = saleUnit(f.crop);
  const set = (next: Partial<Saved>) => setF((x) => ({ ...x, ...next }));
  const noteFor = (crop: string, next: Partial<CropNotes>) =>
    setF((x) => {
      const key = `${crop}|${x.season}`;
      return { ...x, crops: { ...x.crops, [key]: { ...NO_NOTES, ...x.crops[key], ...next } } };
    });
  const note = (next: Partial<CropNotes>) => noteFor(f.crop, next);
  const harvest = (i: number, next: Partial<Harvest>) =>
    note({ harvests: notes.harvests.map((h, j) => (j === i ? { ...h, ...next } : h)) });

  const acres = usable(read(f.acres, 0.05, 1000));
  const badDate = (d: string) => d !== "" && !(d >= inDays(-545) && d <= inDays(365));
  const sowingBad = badDate(notes.sowing);
  const sown = !SOWN_ONCE.includes(f.crop);
  const today = inDays(0);
  const growing = notes.sowing && notes.sowing !== today ? notes.sowing < today : notes.growing;
  /** A date that does not go with the new answer is dropped. */
  const setGrowing = (g: boolean) => note({ growing: g, sowing: notes.sowing && (g ? notes.sowing <= today : notes.sowing >= today) ? notes.sowing : "" });
  const roadNow = road && road !== "failed" && road.available && road.crop === f.crop ? road : null;
  const usual = roadNow?.usual_days;
  const daysLo = usual ? Math.round(usual * 0.6) : 45;
  const daysHi = usual ? Math.round(usual * 1.6) : 600;
  const mine = (d: string) => d >= notes.sowing && d <= today;
  const lastWater = notes.waterings.map((w) => w.date).filter(mine).sort().reverse()[0] ?? "";
  const [waterDraft, setWaterDraft] = useState<string | null>(null);
  /** A later date is one more watering. An earlier one corrects the last. Half-typed dates wait. */
  const setLastWater = (d: string) => {
    if (d && !mine(d)) return setWaterDraft(d);
    setWaterDraft(null);
    const others = d > lastWater ? notes.waterings : notes.waterings.filter((w) => w.date !== lastWater);
    note({ waterings: d ? [...others.filter((w) => w.date !== d), { date: d, light: false }] : others });
  };
  const fedTicked = Object.keys(notes.done).filter((k) => /^feed\d/.test(k));
  const fed = fedTicked.length ? String(fedTicked.length) : notes.fed;
  const setFed = (v: string) => note({ fed: v, done: Object.fromEntries(Object.entries(notes.done).filter(([k]) => !fedTicked.includes(k))) });
  const tick = (id: string, on: boolean) => {
    const done = { ...notes.done };
    if (/^feed\d/.test(id) && !fedTicked.length) for (let i = 1; i <= Number(notes.fed); i++) done[`feed${i}`] = today;
    if (on) done[id] = today;
    else delete done[id];
    note({ done, fed: /^feed\d/.test(id) ? "" : notes.fed });
  };
  const rounds = result?.crop === f.crop ? result.calendar.steps.filter((s) => s.kind === "feed").length : 0;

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

  const roadBody: RoadBody | null = body && {
    ...body,
    soil_type: f.soilType,
    method: f.method,
    season_days: usable(read(notes.days, daysLo, daysHi)),
    fed: growing && fed !== "" ? Number(fed) : null,
    done: notes.done,
    waterings: growing && notes.sowing ? notes.waterings.filter((w) => mine(w.date)) : [],
    checks: growing && notes.sowing ? notes.checks.filter((c) => mine(c.date)) : [],
    flowered: growing && notes.flowered && mine(notes.flowered) ? notes.flowered : null,
    seen: growing ? f.seen : null,
    scan: f.crop in LEAF_CROPS,
  };
  /** For planning two crops together: each crop with its own date, price and cost, without its diary. */
  const planFor = (crop: string): RoadBody | null => {
    const b = bodyFor(crop);
    return b && { ...b, soil_type: f.soilType, method: f.method, season_days: usable(read(notesFor(crop).days, 45, 600)), fed: null, done: {}, waterings: [], checks: [], flowered: null, seen: null, scan: false };
  };
  const roadKey = roadBody ? JSON.stringify(roadBody) : "";
  // While a small answer changes, the old roadmap stays on the page. Another crop, season or district starts clean.
  useEffect(() => setRoad(null), [f.crop, f.season, f.district]);
  useEffect(() => {
    if (!roadBody) {
      setRoad(null);
      return;
    }
    let stale = false;
    const wait = setTimeout(() => {
      farmRoad(roadBody).then((r) => !stale && setRoad(r)).catch(() => !stale && setRoad("failed"));
    }, 500);
    return () => {
      stale = true;
      clearTimeout(wait);
    };
  }, [roadKey, attempt]);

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
          <h2><Step n={1} />{t("farm.fieldTitle")}</h2>
          <div className="field">
            <label htmlFor="farm-district">{t("pick.district")}</label>
            <select id="farm-district" value={f.district} onChange={(e) => set({ district: e.target.value, corners: [], seen: null })}>
              <option value="">{t("pick.choose")}</option>
              {names.map((d) => <option key={d} value={d}>{t(`districts.${d}`)}</option>)}
            </select>
          </div>
          <Num id="acres" label={t("farm.acres")} value={f.acres} lo={0.05} hi={1000} hint={t("farm.acresHint")} onChange={(v) => set({ acres: v })} />
          <Choice legend={t("pick.season")} options={SEASONS} value={f.season} k="seasons" onPick={(v) => set({ season: v })} />
          <Choice legend={t("pick.water")} options={WATERS} value={f.water} k="waters" onPick={(v) => set({ water: v })} />
        </section>

        <section className="panel">
          <h2><Step n={2} />{t("farm.cropTitle")}</h2>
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

      {f.district && chosen && (
        <section className="panel farm-step" id="farm-field">
          <h2><Step n={3} />{t("road.fieldTitle")}</h2>
          <p className="muted small">{t("road.fieldSkip")}</p>
          <FieldMap key={f.district} district={f.district} corners={f.corners} acres={acres ?? 0} onCorners={(corners) => set({ corners, seen: null })} onAcres={(a) => set({ acres: String(a) })} onSeen={(seen) => set({ seen })} onDeep={(data) => setDeep({ at: JSON.stringify(f.corners), data })} />
          <AboutLand corners={f.corners} soil={f.soilType} onSoil={(soilType) => set({ soilType })} />
        </section>
      )}

      {chosen && sown && (
        <section className="panel farm-step">
          <h2><Step n={4} />{t("road.nowTitle")}</h2>
          <div className="pick-two">
            <Choice legend={t("road.nowAsk")} options={["plan", "grow"]} value={growing ? "grow" : "plan"} k="road.where" onPick={(v) => setGrowing(v === "grow")} />
            <div>
              <div className="field">
                <label htmlFor="sowing">{t(growing ? "road.sowed" : "road.willSow")}</label>
                <input
                  id="sowing"
                  type="date"
                  value={notes.sowing}
                  min={growing ? inDays(-545) : today}
                  max={growing ? today : inDays(365)}
                  aria-invalid={sowingBad}
                  onChange={(e) => note({ sowing: e.target.value })}
                />
                <p className={sowingBad ? "error small" : "muted small"}>{t(sowingBad ? "farm.sowingBad" : growing ? "road.sowedHint" : "road.willSowHint")}</p>
              </div>
              {growing && f.water !== "rainfed" && (
                <div className="field">
                  <label htmlFor="last-water">{t("road.lastWater")}</label>
                  <input id="last-water" type="date" value={waterDraft ?? lastWater} min={notes.sowing || undefined} max={today} disabled={!notes.sowing} aria-invalid={waterDraft !== null} onChange={(e) => setLastWater(e.target.value)} />
                  <p className={waterDraft ? "error small" : "muted small"}>{t(waterDraft ? "road.lastWaterBad" : "road.lastWaterHint")}</p>
                </div>
              )}
              {growing && rounds > 0 && (
                <div className="field">
                  <label htmlFor="fed">{t("road.fed")}</label>
                  <select id="fed" value={Number(fed) > rounds ? "" : fed} onChange={(e) => setFed(e.target.value)}>
                    <option value="">{t("road.fedUnsure")}</option>
                    {Array.from({ length: rounds + 1 }, (_, i) => <option key={i} value={i}>{t("road.fedOf", { n: i, of: rounds })}</option>)}
                  </select>
                </div>
              )}
            </div>
          </div>
          <div className="pick-two">
            <Choice legend={t("road.soilAsk")} options={SOILS} value={f.soilType} k="road.soils" onPick={(v) => set({ soilType: v })} />
            {f.water !== "rainfed" && <Choice legend={t("road.methodAsk")} options={METHODS} value={f.method} k="road.methods" onPick={(v) => set({ method: v })} />}
          </div>
          <div className="narrow">
            <Num id="days" label={t("road.days")} value={notes.days} lo={daysLo} hi={daysHi} placeholder={usual ? String(usual) : ""} hint={t("road.daysHint")} onChange={(v) => note({ days: v })} />
          </div>
        </section>
      )}

      {chosen && (
        <section className="panel farm-more">
          <h2>{t("farm.moreTitle", { crop: t(`crops.${f.crop}`) })}</h2>
          <p className="muted">{t("farm.moreText")}</p>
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

      {choices && chosen && sown && (
        <TwoCrops
          key={`${f.district}|${f.season}|${f.crop}`}
          choices={choices}
          chosen={f.crop}
          district={f.district}
          season={f.season}
          corners={f.corners}
          planFor={planFor}
          deep={deep?.at === JSON.stringify(f.corners) ? deep.data : null}
          onDeep={(data) => setDeep({ at: JSON.stringify(f.corners), data })}
        />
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
      {roadBody && body && result && result.crop === f.crop && (
        <FarmResults
          r={result}
          weather={weather}
          body={body}
          advice={Boolean(meta?.advice)}
          road={road}
          notes={notes}
          today={today}
          corners={f.corners}
          seen={f.seen}
          onNote={note}
          onSeen={(seen) => set({ seen })}
          onTick={tick}
          machine={f.machine}
          onMachine={(next) => set({ machine: { ...f.machine, ...next } })}
          plan={roadBody}
          who={f.who}
          onWho={(next) => set({ who: { ...f.who, ...next } })}
        />
      )}
    </>
  );
}

const Step = ({ n }: { n: number }) => <span className="step-no">{n}</span>;
