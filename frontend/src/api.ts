const API = import.meta.env.VITE_API_URL ?? "/api";

async function parse(res: Response) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = (data as { detail?: string }).detail || res.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

export const SEASONS = ["Kharif", "Rabi", "Summer", "Annual"] as const;
export type Season = (typeof SEASONS)[number];
export const WATERS = ["rainfed", "limited", "assured"] as const;
export type Water = (typeof WATERS)[number];

export type Meta = {
  districts: string[];
  crops: { id: string; name: string; tier: "field" | "horticulture"; seasons: Season[]; ph: number[] | null }[];
  latest_year: string;
  window_years: [string, string];
  advice: boolean;
};

/** Yields are kg per hectare. */
export type CropRecord = {
  district: string;
  crop: string;
  season: Season;
  tier: "field" | "horticulture";
  yield: number;
  low: number;
  high: number;
  state_yield: number;
  years_used: number;
  area_ha: number;
  share: number;
  good_years: number | null;
  years_10: number | null;
  /** The official table repeats one assumed yield instead of measured harvests. */
  standing: boolean;
  area_trend_pct: number | null;
  irr_share: number;
  typical_error_pct: number | null;
  water_need: "low" | "medium" | "high";
  evidence: "strong" | "moderate" | "limited";
};

export type RankedCrop = CropRecord & {
  score: number;
  fit: "strong" | "good" | "possible";
  parts: { local: number; yield: number; stable: number; water: number };
  ph_check: "ideal" | "tolerable" | "outside" | null;
};

export type Satellite = {
  year: number;
  now: number;
  normal: number;
  pct: number;
  usual_swing_pct: number;
  class: "above" | "normal" | "below";
  history: Record<string, number>;
};

export type Soil = { cycle: string; samples: number; N: number[]; P: number[]; K: number[]; OC: number[] };

export type Recommendation = {
  district: string;
  season: Season;
  water: Water;
  ph: number | null;
  crops: RankedCrop[];
  needs_irrigation: string[];
  satellite: Satellite | null;
  soil: Soil | null;
  period: [string, string];
};

export type CropDetail = CropRecord & {
  /** year, kg per ha, area in ha, left out of the average */
  history: [string, number, number | null, boolean][];
  ph_range: number[] | null;
  period: [string, string];
};

type Score = { median_ape: number; within_25pct: number };
export type SatelliteTest = {
  cases: number;
  mean: { median_ape: number };
  ndvi: { median_ape: number };
  ndvi_gain_log_err: [number, number, number];
};

export type About = {
  built: string;
  latest_year: string;
  window_years: [string, string];
  cleaning: { rows: number; outliers: number; min_area_ha: number };
  coverage: { district: string; field: number; horticulture: number }[];
  weights: Record<"local" | "yield" | "stable" | "water", number>;
  evaluation: {
    cases: number;
    years: [string, string];
    lag_years: number;
    methods: Record<"state" | "last" | "mean" | "median" | "shrunk" | "ml", Score>;
    per_crop: { crop: string; season: Season; cases: number; median_ape: number }[];
    range: { target_pct: number; measured_pct: number; cases: number; by_year: Record<string, number> };
    satellite_test: Record<"Kharif" | "Rabi", SatelliteTest>;
  };
  sources: Record<string, { title: string; publisher: string; page: string; rows: number; years?: string[]; retrieved_utc: string }>;
  farm_sources: Record<string, Source>;
  ranking_check: {
    top1_unchanged_pct: number;
    top3_overlap_pct: number;
    backcheck: Record<"top5" | "rest", { cases: number; still_grown_pct: number; yield_at_or_above_state_pct: number }>;
  } | null;
};

export type DistrictShapes = GeoJSON.FeatureCollection<
  GeoJSON.Polygon | GeoJSON.MultiPolygon,
  { district: string; lat: number; lon: number }
>;

const kept = new Map<string, Promise<unknown>>();

/** Files that do not change during a visit are fetched once. A failed fetch can be tried again. */
function once<T>(path: string): Promise<T> {
  if (!kept.has(path)) {
    const p = fetch(`${API}${path}`).then(parse);
    p.catch(() => kept.delete(path));
    kept.set(path, p);
  }
  return kept.get(path) as Promise<T>;
}

export const fetchMeta = () => once<Meta>("/meta");
export const fetchAbout = () => once<About>("/about");
export const fetchShapes = () => once<DistrictShapes>("/districts.geojson");

export async function recommend(q: { district: string; season: string; water: string; ph?: string }) {
  const params = new URLSearchParams({ district: q.district, season: q.season, water: q.water });
  if (q.ph) params.set("ph", q.ph);
  return parse(await fetch(`${API}/recommend?${params}`)) as Promise<Recommendation>;
}

export async function cropDetail(district: string, crop: string, season: string) {
  const params = new URLSearchParams({ district, crop, season });
  return parse(await fetch(`${API}/crop?${params}`)) as Promise<CropDetail>;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  return parse(
    await fetch(`${API}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  );
}

export type Notes = { analysis: string };
export const analyzeFarm = (body: object) => post<Notes>("/analyze", body);

type Three = { low: number; mid: number; high: number };
type Source = { title: string; publisher: string; url: string };
type NPK<T> = Record<"n" | "p" | "k", T>;
export type Products = Partial<Record<"urea" | "dap" | "ssp" | "mop", { kg: number; bags: number }>>;

export type CropChoice = Pick<RankedCrop, "crop" | "fit" | "tier" | "standing" | "yield" | "low" | "high" | "water_need" | "good_years" | "years_10"> & {
  /** Rupees at the usual yield and the official price, before costs. */
  value_per_acre: number | null;
};

export type FarmBody = {
  district: string;
  crop: string;
  season: string;
  water: string;
  acres: number;
  sowing: string | null;
  price: number | null;
  cost_per_acre: number | null;
  soil: Partial<Record<"ph" | "n" | "p" | "k", number | null>>;
  harvests: { year: string; quintals: number; acres: number }[];
  place: { lat: number; lon: number } | null;
};

export type FarmStep = {
  kind: "weed" | "water" | "thin" | "feed";
  from: number | null;
  to: number | null;
  stage: string | null;
  dates?: [string, string];
  state?: "past" | "now" | "later";
  n_pct?: number;
  pk_pct?: number;
};

/** Yields are kg per hectare as officially weighed. Multiply by sold_factor for the weight a farmer sells. */
export type FarmResult = {
  crop: string;
  acres: number;
  tier: "field" | "horticulture";
  standing: boolean;
  district_yield: { yield: number; low: number; high: number };
  sold_factor: number;
  quintals: Three;
  yield: Three & {
    n: number;
    pct: number;
    used: { year: string; farm: number; district: number; same_year: boolean; pct: number; odd: boolean }[];
  };
  official_price: { rs: number; year: string; kind: "msp" | "frp"; source: Source } | null;
  income: {
    price: number;
    own_price: boolean;
    gross: Three;
    cost: number | null;
    net: Three | null;
    break_even_quintals: number | null;
    at_official: { gross: Three; net: Three | null; pct: number } | null;
  } | null;
  fertiliser: {
    dose: {
      general: NPK<[number, number]>;
      adjusted: NPK<[number, number]>;
      region: string;
      own_region: boolean;
      source: Source;
      page: number | null;
    } | null;
    ratings: NPK<"low" | "medium" | "high" | null>;
    tested?: boolean;
    kg?: NPK<number>;
    plain?: Products;
    with_dap?: Products;
  };
  calendar: {
    steps: FarmStep[];
    sowing: string | null;
    day: number | null;
    window: [string, string] | null;
    late: string | null;
    timing: "early" | "in" | "late" | null;
    source: Source | null;
    page: number | null;
  };
  ph_check: "ideal" | "tolerable" | "outside" | null;
};

export type FarmWeather = {
  days: { date: string; rain: number; chance: number | null; max: number; min: number; wind: number; spray: boolean }[];
  alerts: { key: "heavy" | "hold" | "dry" | "heat" | "cold"; date: string | null; value: number }[];
  rain: { since_sowing: boolean; mm: number; normal_mm: number; years: number; pct: number | null } | null;
  from_field: boolean;
  /** Soil around the farm from a weather model, against the same date in earlier years. */
  soil: { date: string; top: Wetness; root: Wetness } | null;
};
export type Wetness = { class: "drier" | "usual" | "wetter"; wetter_years: number; years: number };

/** Greenness is NDVI. rank is the share of nearby farmland that is less green than the field. */
export type FieldReading = { date: string; field: number; around: number; rank: number };
export type FieldLook = {
  latest: FieldReading & { class: "weaker" | "similar" | "greener" };
  age_days: number;
  bare: boolean;
  /** Set when the marked area is clearly not a crop field. */
  land: "built" | "water" | "trees" | null;
  weak_pct: number;
  series: FieldReading[];
  cells: [number, number, number, number, number][];
};

type Box = [number, number, number, number];
export type FieldDeep = {
  years:
    | { enough: false; seasons: number; from: number | null }
    | { enough: true; seasons: number; from: number; weak_pct: number; weak: Box[]; rest: Box[]; sample: [number, number][] | null };
  pale: { state: "cloud"; dates: [] } | { state: "bare" | "pale" | "fine"; dates: [string, string]; pct: number; cells: Box[]; rest: Box[] };
};

export async function farmChoices(q: { district: string; season: string; water: string; ph: number | null }) {
  const params = new URLSearchParams({ district: q.district, season: q.season, water: q.water });
  if (q.ph) params.set("ph", String(q.ph));
  return ((await parse(await fetch(`${API}/farm/choices?${params}`))) as { crops: CropChoice[] }).crops;
}
export const myFarm = (b: FarmBody) => post<FarmResult>("/farm", b);
export const farmWeather = (b: FarmBody) => post<FarmWeather>("/farm/weather", b);
export const farmNotes = (b: object) => post<Notes>("/farm/notes", b);
const points = (corners: [number, number][]) => ({ corners: corners.map(([lat, lon]) => ({ lat, lon })) });
export const farmField = (corners: [number, number][]) => post<FieldLook>("/farm/field", points(corners));
export const farmFieldDeep = (corners: [number, number][]) => post<FieldDeep>("/farm/field/deep", points(corners));

type ThreeLangs = Partial<Record<"en" | "hi" | "mr", string>>;
export type NewsItem = { id: number; date: string; link: string; original: string; districts: string[]; topic: string; title: ThreeLangs; text: ThreeLangs };
type SchemeText = { name: string; gives: string; who: string; do: string };
export type Scheme = { id: string; apply: string | null; source: { name: string; url: string } } & Record<"en" | "hi" | "mr", SchemeText>;
export type NewsPage = { items: NewsItem[]; updated: number | null; working: boolean; checked: string; schemes: Scheme[] };
export async function fetchNews(district = "") {
  return parse(await fetch(`${API}/news${district ? `?${new URLSearchParams({ district })}` : ""}`)) as Promise<NewsPage>;
}

const FARM_BODY = "cropsense.plan";
/** What My farm last worked out with, kept on this phone so the helper can answer about the same field. */
export function saveFarm(body: FarmBody | null) {
  try {
    if (body) localStorage.setItem(FARM_BODY, JSON.stringify(body));
    else localStorage.removeItem(FARM_BODY);
  } catch {
    // Private windows may refuse; the helper then simply does not know the farm.
  }
}
export function savedFarm(): FarmBody | null {
  try {
    return JSON.parse(localStorage.getItem(FARM_BODY) ?? "null");
  } catch {
    return null;
  }
}

export type HelperTurn = { who: "farmer" | "helper"; text: string };
export const askHelper = async (turns: HelperTurn[], language: string, farm: FarmBody | null) =>
  (await post<{ answer: string }>("/assistant/ask", { turns: turns.map(({ who, text }) => ({ who, text })), language, farm })).answer;
export const helperHear = async (wav: Blob, language: string) =>
  ((await parse(await fetch(`${API}/assistant/hear?language=${language}`, { method: "POST", headers: { "Content-Type": "audio/wav" }, body: wav }))) as { heard: string }).heard;
export async function helperSpeak(text: string, language: string) {
  const r = await fetch(`${API}/assistant/speak`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, language }) });
  if (!r.ok) throw new Error("assistant.failed");
  return r.blob();
}

export type PlantCandidate = {
  crop: string;
  condition: string;
  confidence: number;
};

export type PlantScan = {
  success: boolean;
  scan_id?: string;
  image_url?: string;
  crop: string;
  disease: string;
  health_status: string;
  confidence: number;
  severity?: string | null;
  confidence_threshold?: number;
  explanation: string;
  crop_match_warning?: string | null;
  looks_like?: string | null;
  source?: { name: string; url: string } | null;
  top_candidates: PlantCandidate[];
  symptoms: string[];
  causes?: string | null;
  preventive_measures: string[];
  management_practices: string[];
  next_steps: string[];
  model_version: string;
};

export type PlantHistoryItem = {
  scan_id: string;
  image_url: string;
  crop: string;
  disease: string;
  health_status: string;
  confidence: number;
  timestamp: string;
  symptoms?: string[];
  recommendations?: string[];
  next_steps?: string[];
};

export async function plantHealthStatus() {
  return parse(await fetch(`${API}/plant-health/health`)) as Promise<{
    status: string;
    model_loaded: boolean;
    model_version: string;
    classes_count: number;
    storage_backend: string;
  }>;
}

/** A random label kept on this phone, so its list shows its own scans. It is not a login and protects nothing. */
function phoneId() {
  const key = "cropsense.phone";
  try {
    let id = localStorage.getItem(key);
    if (!id) {
      id = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
      localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return "no-storage";
  }
}

export async function analyzePlant(file: Blob, crop?: string) {
  const body = new FormData();
  const name = file instanceof File && file.name ? file.name : "scan.jpg";
  body.append("file", file, name);
  body.append("user_id", phoneId());
  if (crop) body.append("crop", crop);
  return parse(
    await fetch(`${API}/plant-health/analyze`, { method: "POST", body })
  ) as Promise<PlantScan>;
}

export async function plantHistory() {
  return parse(await fetch(`${API}/plant-health/history?limit=12&user_id=${phoneId()}`)) as Promise<{
    success: boolean;
    total: number;
    scans: PlantHistoryItem[];
  }>;
}

export async function deletePlantScan(scanId: string) {
  return parse(await fetch(`${API}/plant-health/history/${scanId}`, { method: "DELETE" }));
}
