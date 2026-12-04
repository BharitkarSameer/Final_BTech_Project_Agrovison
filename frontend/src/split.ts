import type { FieldDeep } from "./api";

type Corner = [number, number];
type XY = [number, number];

const area = (p: XY[]) => Math.abs(p.reduce((s, [x, y], i) => s + x * p[(i + 1) % p.length][1] - p[(i + 1) % p.length][0] * y, 0)) / 2;
const along = ([x, y]: XY, [a, b]: XY) => x * a + y * b;

/** The part of the field on the near side of a straight line: points whose distance along n is at most c. */
function cut(p: XY[], n: XY, c: number): XY[] {
  return p.flatMap((a, i) => {
    const b = p[(i + 1) % p.length];
    const [da, db] = [along(a, n) - c, along(b, n) - c];
    const out: XY[] = da <= 0 ? [a] : [];
    if (da * db < 0) out.push([a[0] + ((b[0] - a[0]) * da) / (da - db), a[1] + ((b[1] - a[1]) * da) / (da - db)]);
    return out;
  });
}

/** Where the line must lie so that the near side holds this share of the field. */
function lineAt(p: XY[], n: XY, share: number) {
  const d = p.map((q) => along(q, n));
  let [lo, hi] = [Math.min(...d), Math.max(...d)];
  const want = area(p) * share;
  for (let i = 0; i < 40; i++) {
    const mid = (lo + hi) / 2;
    if (area(cut(p, n, mid)) < want) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

/**
 * Two parts with one straight line between them, parallel to a side of the field so that rows still fit.
 * With weak patches known, the line that puts most of them into the part of `weakTo` is used. Otherwise it runs across the long way.
 */
export function splitField(corners: Corner[], share: number, flip: boolean, weak: FieldDeep["years"] | null, weakTo: "a" | "b" | null) {
  const k = Math.cos((corners[0][0] * Math.PI) / 180) * 111320;
  const xy = ([lat, lon]: Corner): XY => [(lon - corners[0][1]) * k, (lat - corners[0][0]) * 110574];
  const back = ([x, y]: XY): Corner => [corners[0][0] + y / 110574, corners[0][1] + x / k];
  const field = corners.map(xy);
  const cells = weak?.enough ? weak.weak.map((c) => xy([(c[0] + c[2]) / 2, (c[1] + c[3]) / 2])) : [];
  const use = cells.length > 0 && weakTo !== null;
  const tries = field.flatMap((a, i) => {
    const b = field[(i + 1) % field.length];
    const size = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (size < 1) return [];
    const e: XY = [(b[0] - a[0]) / size, (b[1] - a[1]) / size];
    return ([e, [-e[0], -e[1]], [-e[1], e[0]], [e[1], -e[0]]] as XY[]).map((n) => {
      const c = lineAt(field, n, share);
      const near = cells.filter((q) => along(q, n) <= c).length;
      const d = field.map((q) => along(q, n));
      return { n, length: Math.max(...d) - Math.min(...d), hit: weakTo === "a" ? near : cells.length - near };
    });
  });
  if (!tries.length) return null;
  // Rounding keeps equal choices equal, so the first side of the field decides and the line does not jump about.
  const best = tries.reduce((m, x) => ((use && x.hit !== m.hit ? x.hit > m.hit : Math.round(x.length) > Math.round(m.length)) ? x : m));
  const n: XY = flip ? [-best.n[0], -best.n[1]] : best.n;
  const c = lineAt(field, n, share);
  const inA = cells.filter((q) => along(q, n) <= c).length;
  return {
    a: cut(field, n, c).map(back),
    b: cut(field, [-n[0], -n[1]], -c).map(back),
    weakIn: cells.length ? { a: Math.round((100 * inA) / cells.length), b: Math.round((100 * (cells.length - inA)) / cells.length) } : null,
  };
}
