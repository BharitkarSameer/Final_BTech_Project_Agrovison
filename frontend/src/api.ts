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
export type Source = { title: string; publisher: string; url: string };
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
  district: string;
  season: string;
  water: string;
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

export type RoadJob = {
  id: string;
  /** The farmer can mark it as done. */
  tick: boolean;
  kind: "soil_test" | "land" | "seed" | "treat" | "sow" | "plant" | "stand" | "scout" | "weed" | "water" | "thin" | "feed" | "feed_total" | "harvest";
  day: number;
  stage: string | null;
  dates: [string, string];
  /** late: its date has passed and it is still worth doing, so it stands in this week. */
  state: "past" | "now" | "later" | "done" | "late" | "missed";
  kg?: [number, number] | null;
  legume?: boolean;
  spacing?: string | null;
  plain?: Products;
  with_dap?: Products;
  round?: number;
};
export type Watering = { date: string; mm: number; litres: number; key: boolean; forecast: boolean };
export type RoadWeek = {
  n: number;
  from: string;
  to: string;
  stage: RoadStage;
  state: "past" | "now" | "later";
  jobs: RoadJob[];
  waterings: Watering[];
  /** Crop use and rain in mm. Missing when the weather service did not answer or the field is ponded. */
  need?: number;
  rain?: number;
  rain_real?: boolean;
  /** Past years in which a crop on rain ran short in this week. */
  dry_years?: number | null;
};
/** One weekly check, kept on this phone. null: not known or not asked. */
export type Check = {
  date: string;
  watered: boolean | null;
  /** mm at the farm in the seven days before. */
  rain: number | null;
  look: "good" | "yellow" | "wilted" | "patchy";
  pests: "none" | "few" | "many";
  flowering: false | null;
};
export type Seen = { date: string; class: "weaker" | "similar" | "greener"; bare: boolean; weak_pct: number };
type Plan = { used: number; next: string | null };
export type Change = { key: string; was: Plan | null; now: Plan | null; same: boolean };
export type RoadStage = "start" | "growth" | "peak" | "ripening";
export type Road = {
  available: true;
  crop: string;
  sowing: string;
  assumed_sowing: boolean;
  day: number;
  days: number;
  usual_days: number;
  harvest: string;
  state: "before" | "growing" | "over";
  like: string | null;
  ponded: boolean;
  published: boolean;
  stages: { key: RoadStage; from: string; to: string; days: number }[];
  before: RoadJob[];
  weeks: RoadWeek[];
  water: {
    now: {
      used: number;
      litres: number | null;
      easy: number;
      /** wait: drier than usual, but the official guide names a later time for the next watering. */
      state: "fine" | "soon" | "dry" | "wait" | "late";
      basis: "told" | "assumed" | "rain";
      next: Watering | null;
      assumed_last: string | null;
    } | null;
    left: { mm: number; litres: number; count: number; wet_litres: number; dry_litres: number } | null;
    years: number;
    typical_year: number;
    /** The most one watering should add at the roots, in mm. */
    once: number;
    /** First and last day of the time a crop on rain usually runs short. */
    dry: [string, string] | null;
  } | null;
  weather_failed: boolean;
  few: Record<string, [number, number][]> | null;
  sources: Source[];
  method: string;
  soil_type: string;
  irrigated: boolean;
  /** Only while the crop stands. */
  follow: {
    findings: { key: string; date?: string; mm?: number; n?: number; pct?: number }[];
    changes: Change[];
    done: number;
    due: number;
    asks_flowering: boolean;
    last_check: string | null;
  } | null;
};
export type RoadBody = FarmBody & {
  soil_type: string;
  method: string;
  season_days: number | null;
  fed: number | null;
  done: Record<string, string>;
  waterings: { date: string; light: boolean }[];
  checks: Check[];
  flowered: string | null;
  seen: Seen | null;
  scan: boolean;
};

export type Pair = {
  a: string;
  b: string;
  rows: [number, number];
  /** b goes between full rows of a. */
  added: boolean;
  shares: [number, number];
  for_area: boolean;
  source: Source;
  page: number;
  /** kg per hectare on the trial field. */
  trial: { rows: [number, number]; alone: Record<string, number>; together: Record<string, number>; source: Source } | null;
};
export type TwoMoney = { mid: number; bad: number | null } | null;
export type TwoJob = RoadJob & { who: "a" | "b" | "both" };
export type TwoPlan = {
  way: "rows" | "parts";
  acres: number;
  pair: Pair | null;
  /** The land of the first crop. */
  share: number;
  first_crop: string;
  irrigated: boolean;
  /** The crop that stands longer. In rows its waterings count for the whole field. */
  longer: "a" | "b";
  crops: {
    crop: string;
    acres: number;
    share: number;
    sowing: string;
    harvest: string;
    assumed_sowing: boolean;
    days: number;
    day: number;
    stages: Road["stages"];
    need: number | null;
    dry: [string, string] | null;
  }[];
  options: { share: [number, number]; money: TwoMoney; litres: number | null }[];
  chosen: { money: TwoMoney; litres: number | null };
  money: { kind: "net" | "gross"; own_price: [boolean, boolean]; years: number | null; bad_years: number } | null;
  thirsty: "a" | "b" | null;
  before: TwoJob[];
  weeks: { from: string; to: string; state: RoadWeek["state"]; jobs: TwoJob[]; waterings: (Watering & { who: "a" | "b" })[]; clash: ("work" | "water" | "between")[]; litres: number }[];
  easier: { date: string; days: number; was: number; now: number } | null;
  /** Their seasons do not meet, so there is no common timeline. */
  apart: boolean;
  weather_failed: boolean;
  sources: Source[];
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
export async function farmPairs(q: { district: string; season: string }) {
  return ((await parse(await fetch(`${API}/farm/pairs?${new URLSearchParams(q)}`))) as { pairs: Pair[] }).pairs;
}
export const farmTwo = (b: { first: RoadBody; second: RoadBody; way: string; share: number | null }) => post<TwoPlan>("/farm/two", b);
export type CostItem = "seed" | "fertiliser" | "manure" | "protection" | "labour" | "machine" | "bullock" | "water" | "other" | "family";
type SeasonKind = "dry" | "late" | "wet" | "heat";
export type Case = { kind: "usual" | SeasonKind | "bad" | "price" | "both"; quintals: number; gross: number | null; net: number | null };
export type MoneyPlan = {
  crop: string;
  district: string;
  season: string;
  acres: number;
  /** Rupees per acre that surveyed farms spent. */
  guide: { year: string; farms: number; items: Record<CostItem, number>; total: number; quintals: number; source: Source } | null;
  usual_acre: number;
  price: boolean;
  target: {
    want: number;
    with_cost: boolean;
    now: number;
    met: boolean;
    quintals_acre: number;
    usual_acre: number;
    more_pct: number;
    reached: number | null;
    years: number | null;
    /** null when more land would only lose more. */
    acres: number | null;
    price: number;
    price_now: number;
    price_pct: number;
    cost_acre: number | null;
  } | null;
  machine: {
    life: number;
    interest_pct: number;
    fixed: { wear: number; interest: number; keep: number; repair: number };
    year: number;
    run: number;
    own: number;
    rent: number;
    even_acres: number | null;
    better: "own" | "rent" | "same";
    farms: number | null;
  } | null;
  machine_sources: Source[];
  seasons: { of: number; from: number; to: number; kinds: Partial<Record<SeasonKind, { years: number[]; pct: number; poor: number; also_dry?: number }>> } | null;
  cases: Case[];
  years: number | null;
  bad_years: number;
  fall_pct: number;
  steps: {
    region: string;
    district: string;
    source: Source;
    late: { weeks: { weeks: number; do: "keep" | "mix" | "switch" | "others"; early?: boolean; with?: string[]; to?: string[]; or?: string[] }[]; rare: boolean; pages: [number, number] } | null;
    dry: { steps: string[]; resow: number | null; fodder: boolean; then: string[]; pages: [number, number] } | null;
    wet: { steps: string[]; feed: boolean; pages: [number, number] };
    heat: { steps: string[]; pages: [number, number] } | null;
  };
  mostly_rain: boolean;
  weather_source: Source;
};
export const farmMoney = (b: object) => post<MoneyPlan>("/farm/money", b);
export const farmWeather = (b: FarmBody) => post<FarmWeather>("/farm/weather", b);
export const farmRoad = (b: RoadBody) => post<Road | { available: false }>("/farm/roadmap", b);
export async function farmReport(b: object) {
  const r = await fetch(`${API}/farm/report`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });
  if (!r.ok) throw new Error(String(r.status));
  return { blob: await r.blob(), file: r.headers.get("Content-Disposition")?.match(/filename="(.+?)"/)?.[1] ?? "KrishiDrishti.pdf" };
}
export const farmNotes = (b: object) => post<Notes>("/farm/notes", b);
const points = (corners: [number, number][]) => ({ corners: corners.map(([lat, lon]) => ({ lat, lon })) });
export const farmField = (corners: [number, number][]) => post<FieldLook>("/farm/field", points(corners));
export const farmLand = (corners: [number, number][]) => post<Land>("/farm/land", points(corners));
export const farmLandYears = (corners: [number, number][]) => post<LandYears>("/farm/land/years", points(corners));
export const farmLandProgress = (corners: [number, number][]) => post<{ done: number; of: number }>("/farm/land/progress", points(corners));
export const farmFieldDeep = (corners: [number, number][]) => post<FieldDeep>("/farm/field/deep", points(corners));

type Near = { m: number; to: string } | null;
export type Monsoon = { year: number; mm: number; spell: number; spell_from: string | null };
export type Land = {
  slope: { pct: number; falls: string | null; height: number; class: "flat" | "gentle" | "sloping" | "steep" } | null;
  water: { some: Near; all_year: Near; within_m: number } | null;
  rain: {
    rows: Monsoon[];
    usual: number;
    years: number;
    driest: Monsoon;
    wettest: Monsoon;
    this: (Monsoon & { pct: number }) | null;
    spell_days: number;
    spells: number;
    longest: Monsoon;
    dry_half: { rain: number; takes: number } | null;
  } | null;
  sources: Record<"land_dem" | "land_water" | "land_rain" | "land_slope" | "land_hand", Source>;
};
export type LandSeason = "summer" | "monsoon" | "winter";
export type LandYears = {
  rows: { year: number; season: LandSeason; green: number; state: "green" | "thin" | "bare" }[];
  count: Record<LandSeason, { green: number; of: number }>;
  finding: string | null;
  latest: { year: number; season: LandSeason; green: number; usual: number; of: number; class: "weaker" | "similar" | "greener" } | null;
  pictures: number;
};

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
