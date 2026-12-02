import { useTranslation } from "react-i18next";

export type ChartBar = {
  label: string;
  value: number;
  color?: string;
};

export default function Chart3D({
  bars,
  max,
  unit = "",
}: {
  bars: ChartBar[];
  max?: number;
  unit?: string;
}) {
  const { t } = useTranslation();
  const peak = max || Math.max(...bars.map((b) => b.value), 1);
  if (!bars.length) return null;

  return (
    <div className="chart" role="img" aria-label={t("chart.label")}>
      {bars.map((b) => {
        const width = Math.max(2, Math.min(100, (b.value / peak) * 100));
        const shown = Number.isInteger(b.value) ? String(b.value) : b.value.toFixed(b.value < 2 ? 2 : 1);
        return (
          <div className="chart-row" key={`${b.label}-${shown}`}>
            <span className="chart-label" title={b.label}>{b.label}</span>
            <div className="chart-track">
              <div className="chart-fill" style={{ width: `${width}%`, background: b.color }} />
            </div>
            <span className="chart-value">
              {shown}
              {unit}
            </span>
          </div>
        );
      })}
    </div>
  );
}
