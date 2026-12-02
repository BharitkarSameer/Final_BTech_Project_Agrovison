const API = import.meta.env.VITE_API_URL ?? "/api";

async function parse(res: Response) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = (data as { detail?: string }).detail || res.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

export type CropInfo = {
  id: string;
  emoji: string;
  info: string;
  season: string;
};

export type Autofill = {
  lat: number;
  lon: number;
  N: number;
  P: number;
  K: number;
  ph: number;
  temperature: number;
  humidity: number;
  rainfall: number;
  district?: string;
  district_distance_km?: number;
  sources: Record<string, string>;
  npk_meta: {
    note: string;
    source: string;
    year: number | null;
    season: string;
    district?: string;
  };
  soil: Record<string, number | null> | null;
};

export async function fetchCrops() {
  return parse(await fetch(`${API}/crops`)) as Promise<{
    crops: CropInfo[];
    bbox: { lat_min: number; lat_max: number; lon_min: number; lon_max: number };
    center: { lat: number; lon: number };
  }>;
}

export async function autofill(lat: number, lon: number, season?: string) {
  return parse(
    await fetch(`${API}/autofill`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lat, lon, season }),
    })
  ) as Promise<Autofill>;
}

export async function recommend(body: Record<string, number | string | null>) {
  return parse(
    await fetch(`${API}/recommend`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  );
}

export async function predictYield(lat: number, lon: number, crop: string, season: string) {
  return parse(
    await fetch(`${API}/yield`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lat, lon, crop, season }),
    })
  );
}

export async function predictYieldsBatch(
  lat: number,
  lon: number,
  crops: string[],
  season: string
) {
  return parse(
    await fetch(`${API}/yield/batch`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lat, lon, crops, season }),
    })
  );
}

export async function analyzeFarm(body: Record<string, unknown>) {
  return parse(
    await fetch(`${API}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  ) as Promise<{ analysis: string; model?: string }>;
}

export const PLAN_KEY = "cropai_plan";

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

export async function analyzePlant(file: Blob, crop?: string) {
  const body = new FormData();
  const name = file instanceof File && file.name ? file.name : "scan.jpg";
  body.append("file", file, name);
  if (crop) body.append("crop", crop);
  return parse(
    await fetch(`${API}/plant-health/analyze`, { method: "POST", body })
  ) as Promise<PlantScan>;
}

export async function plantHistory() {
  return parse(await fetch(`${API}/plant-health/history?limit=12`)) as Promise<{
    success: boolean;
    total: number;
    scans: PlantHistoryItem[];
  }>;
}

export async function deletePlantScan(scanId: string) {
  return parse(await fetch(`${API}/plant-health/history/${scanId}`, { method: "DELETE" }));
}
