import { useTranslation } from "react-i18next";
import { read } from "./farmText";

/** A number box that accepts 1,00,000 and 7,5 and says which values are possible. */
export default function Num(p: {
  id: string;
  label: string;
  value: string;
  lo: number;
  hi: number;
  hint?: string;
  placeholder?: string;
  /** In a table the column and row already show the label. */
  bare?: boolean;
  onChange: (v: string) => void;
}) {
  const { t } = useTranslation();
  const bad = Number.isNaN(read(p.value, p.lo, p.hi) ?? 0);
  const help = bad ? t("farm.numBad", { lo: p.lo.toLocaleString("en-IN"), hi: p.hi.toLocaleString("en-IN") }) : p.hint;
  return (
    <div className="field">
      <label htmlFor={p.id} className={p.bare ? "sr" : undefined}>{p.label}</label>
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
      {(help || !p.bare) && <p id={`${p.id}-help`} className={bad ? "error small" : "muted small"}>{help}</p>}
    </div>
  );
}
