import type { DistrictShapes } from "./api";

function inRing(lon: number, lat: number, ring: GeoJSON.Position[]) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Runs in the browser, so the farmer's position is never sent to a server. */
export function districtAt(lat: number, lon: number, shapes: DistrictShapes): string | null {
  for (const f of shapes.features) {
    const polys = f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates;
    if (polys.some((p) => inRing(lon, lat, p[0]) && !p.slice(1).some((hole) => inRing(lon, lat, hole)))) {
      return f.properties.district;
    }
  }
  return null;
}
