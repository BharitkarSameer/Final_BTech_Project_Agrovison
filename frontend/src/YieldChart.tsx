import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { CropDetail } from "./api";
import { useUnits } from "./units";

const W = 720;
const H = 300;
const M = { l: 48, r: 16, t: 16, b: 30 };

function ticks(max: number) {
  const raw = max / 4;
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw * 0.999)!;
  return Array.from({ length: Math.ceil(max / step) + 1 }, (_, i) => i * step);
}

/** Every official harvest on record, with the expected range drawn across the years it comes from. */
export default function YieldChart({ d }: { d: CropDetail }) {
  const { t } = useTranslation();
  const { num, forCrop } = useUnits();
  const unit = forCrop(d.yield);
  const [at, setAt] = useState<number | null>(null);

  const start = (label: string) => Number(label.slice(0, 4));
  const pts = d.history.map(([label, kg, area, out]) => ({ label, x: start(label), v: unit.acre(kg), kg, area, out }));
  const last = pts[pts.length - 1];
  const x0 = pts[0].x;
  const x1 = last.x;
  // Entries left out of the average can be ten times too high; they must not flatten the real years.
  const ys = ticks(Math.max(...pts.filter((p) => !p.out).map((p) => p.v), unit.acre(d.high)) * 1.05);
  const top = ys[ys.length - 1];
  const x = (v: number) => M.l + 8 + ((v - x0) / Math.max(1, x1 - x0)) * (W - M.l - M.r - 8);
  const y = (v: number) => H - M.b - (Math.min(v, top) / top) * (H - M.t - M.b);

  // A missing year or an excluded entry breaks the line instead of being joined up.
  const runs: (typeof pts)[] = [];
  let prev = -1;
  for (const p of pts) {
    if (p.out) continue;
    if (p.x === prev + 1) runs[runs.length - 1].push(p);
    else runs.push([p]);
    prev = p.x;
  }
  const from = d.tier === "field" ? start(d.period[0]) : pts[Math.max(0, pts.length - d.years_used)].x;
  const bandL = Math.max(M.l, x(Math.max(from, x0)) - 8);
  const bandR = x(x1) + 8;
  const hit = at === null ? null : pts[at];

  function move(e: React.PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setAt(pts.reduce((best, p, i) => (Math.abs(x(p.x) - px) < Math.abs(x(pts[best].x) - px) ? i : best), 0));
  }

  const every = Math.max(1, Math.ceil((x1 - x0) / 4));
  return (
    <figure className="yield-chart">
      <figcaption>
        <strong>{t(d.tier === "field" ? "chart.title" : "chart.titleState")}</strong>
        <span className="muted small">{unit.unit}</span>
      </figcaption>
      <div className="chart-box">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={t("chart.alt", { from: pts[0].label, to: last.label })}
          onPointerMove={move}
          onPointerDown={move}
          onPointerLeave={() => setAt(null)}
        >
          {ys.map((v) => (
            <g key={v}>
              <line x1={M.l} x2={W - M.r + 8} y1={y(v)} y2={y(v)} className="grid" />
              <text x={M.l - 8} y={y(v) + 5} textAnchor="end">{num(v)}</text>
            </g>
          ))}
          {!d.standing && <rect
            x={bandL}
            width={bandR - bandL}
            y={y(unit.acre(d.high))}
            height={Math.max(2, y(unit.acre(d.low)) - y(unit.acre(d.high)))}
            className="band"
          />}
          <line x1={bandL} x2={bandR} y1={y(unit.acre(d.yield))} y2={y(unit.acre(d.yield))} className="mean" />
          {hit && <line x1={x(hit.x)} x2={x(hit.x)} y1={M.t} y2={H - M.b} className="cross" />}
          {runs.map((run) => (
            <polyline key={run[0].x} points={run.map((p) => `${x(p.x)},${y(p.v)}`).join(" ")} className="line" />
          ))}
          {pts.map((p) => (
            <circle key={p.x} cx={x(p.x)} cy={y(p.v)} r={p.x === hit?.x ? 6 : 4} className={p.out ? "dot out" : "dot"} />
          ))}
          {pts
            .filter((p) => (x1 - p.x) % every === 0)
            .map((p) => (
              <text key={p.x} x={x(p.x)} y={H - 8} textAnchor={p.x === x1 ? "end" : p.x === x0 ? "start" : "middle"}>{p.label}</text>
            ))}
        </svg>
        {hit && (
          <div className="tip" style={{ left: `${Math.min(80, Math.max(20, (x(hit.x) / W) * 100))}%` }}>
            <strong>{num(hit.v)} {unit.unit}</strong>
            <span>{hit.label}</span>
            {hit.area !== null && <span>{t("chart.area", { area: num(hit.area) })}</span>}
            {hit.out && <span>{t("chart.left")}</span>}
          </div>
        )}
      </div>
      <p className="legend">
        <span><i className="key-line" />{t("chart.harvest")}</span>
        {!d.standing && <span><i className="key-band" />{t(d.tier === "field" ? "chart.range" : "chart.rangeState")}</span>}
        <span><i className="key-mean" />{t("chart.mean")}</span>
        {pts.some((p) => p.out) && <span><i className="key-out" />{t("chart.left")}</span>}
      </p>
      <details>
        <summary>{t("chart.table")}</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t("chart.year")}</th>
                <th className="n">{unit.unit}</th>
                <th className="n">{t("units.kgHa")}</th>
                {d.tier === "field" && <th className="n">{t("chart.areaHead")}</th>}
                {pts.some((p) => p.out) && <th>{t("chart.note")}</th>}
              </tr>
            </thead>
            <tbody>
              {[...pts].reverse().map((p) => (
                <tr key={p.x}>
                  <td>{p.label}</td>
                  <td className="n">{num(p.v)}</td>
                  <td className="n">{num(p.kg)}</td>
                  {d.tier === "field" && <td className="n">{p.area === null ? "" : num(p.area)}</td>}
                  {pts.some((q) => q.out) && <td>{p.out ? t("chart.left") : ""}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
