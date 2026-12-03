import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { FieldReading } from "./api";
import { useDates } from "./farmText";

const W = 720;
const H = 240;
const M = { l: 44, r: 20, t: 14, b: 30 };

/** The field against the farmland around it, on every clear day the satellite passed. */
export default function GreenChart({ rows }: { rows: FieldReading[] }) {
  const { t } = useTranslation();
  const d = useDates();
  const [at, setAt] = useState<number | null>(null);
  const time = rows.map((r) => Date.parse(r.date));
  const top = Math.max(...rows.flatMap((r) => [r.field, r.around])) > 0.78 ? 1 : 0.8;
  const x = (i: number) => M.l + 10 + ((time[i] - time[0]) / (time[time.length - 1] - time[0])) * (W - M.l - M.r - 20);
  const y = (v: number) => H - M.b - (Math.max(0, v) / top) * (H - M.t - M.b);
  const path = (k: "field" | "around") => rows.map((r, i) => `${x(i)},${y(r[k])}`).join(" ");
  const hit = at === null ? null : rows[at];

  function move(e: React.PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    setAt(rows.reduce((best, _, i) => (Math.abs(x(i) - px) < Math.abs(x(best) - px) ? i : best), 0));
  }

  return (
    <figure className="yield-chart">
      <figcaption>
        <strong>{t("fieldMap.chart")}</strong>
        <span className="muted small">{t("fieldMap.chartUnit")}</span>
      </figcaption>
      <div className="chart-box">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={t("fieldMap.chartAlt")}
          onPointerMove={move}
          onPointerDown={move}
          onPointerLeave={() => setAt(null)}
        >
          {[0, 0.2, 0.4, 0.6, 0.8, 1].filter((v) => v <= top).map((v) => (
            <g key={v}>
              <line x1={M.l} x2={W - M.r} y1={y(v)} y2={y(v)} className="grid" />
              <text x={M.l - 8} y={y(v) + 5} textAnchor="end">{v}</text>
            </g>
          ))}
          {hit && <line x1={x(at!)} x2={x(at!)} y1={M.t} y2={H - M.b} className="cross" />}
          <polyline points={path("around")} className="line around" />
          <polyline points={path("field")} className="line" />
          {rows.map((r, i) => (
            <g key={r.date}>
              <circle cx={x(i)} cy={y(r.around)} r={4} className="dot around" />
              <circle cx={x(i)} cy={y(r.field)} r={i === at ? 6 : 4} className="dot" />
            </g>
          ))}
          <text x={x(0)} y={H - 8} textAnchor="start">{d.day(rows[0].date)}</text>
          <text x={x(rows.length - 1)} y={H - 8} textAnchor="end">{d.day(rows[rows.length - 1].date)}</text>
        </svg>
        {hit && (
          <div className="tip" style={{ left: `${Math.min(76, Math.max(24, (x(at!) / W) * 100))}%` }}>
            <strong>{d.day(hit.date)}</strong>
            <span>{t("fieldMap.mine")}: {hit.field}</span>
            <span>{t("fieldMap.around")}: {hit.around}</span>
          </div>
        )}
      </div>
      <p className="legend">
        <span><i className="key-line" />{t("fieldMap.mine")}</span>
        <span><i className="key-around" />{t("fieldMap.around")}</span>
      </p>
      <details>
        <summary>{t("chart.table")}</summary>
        <table>
          <thead>
            <tr><th>{t("fieldMap.date")}</th><th className="n">{t("fieldMap.mine")}</th><th className="n">{t("fieldMap.around")}</th></tr>
          </thead>
          <tbody>
            {[...rows].reverse().map((r) => (
              <tr key={r.date}><td>{d.day(r.date)}</td><td className="n">{r.field}</td><td className="n">{r.around}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
