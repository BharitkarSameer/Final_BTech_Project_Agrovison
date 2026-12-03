import { useTranslation } from "react-i18next";

/** Fruit trees and vines are not sown each season, so days from sowing mean nothing for them. */
export const SOWN_ONCE = ["mango", "orange", "mosambi", "pomegranate", "grapes"];

/** Farmers sell cane by the tonne and everything else by the quintal. */
export const saleUnit = (crop: string) =>
  crop === "sugarcane" ? ({ key: "t", quintals: 10 } as const) : ({ key: "q", quintals: 1 } as const);

/** null when empty, NaN when it is not a usable number. Accepts 1,00,000 and 7,5. */
export function read(text: string, lo: number, hi: number): number | null {
  const s = text.trim();
  if (!s) return null;
  const v = Number(/^\d{1,3}(,\d{2,3})*,\d{3}$/.test(s) ? s.replace(/,/g, "") : s.replace(",", "."));
  return v >= lo && v <= hi ? v : NaN;
}

export type Harvest = { year: string; qty: string; acres: string };
/** What a farmer typed for one crop in one season. */
export type CropNotes = { sowing: string; price: string; cost: string; harvests: Harvest[] };

export const money = (v: number) => `${v < 0 ? "−" : ""}₹${Math.abs(Math.round(v)).toLocaleString("en-IN")}`;

export function useDates() {
  const { i18n } = useTranslation();
  // Latin digits, like every other number on the site.
  const show = (d: Date, o: Intl.DateTimeFormatOptions) => d.toLocaleDateString(`${i18n.resolvedLanguage}-IN-u-nu-latn`, o);
  const at = (iso: string) => new Date(`${iso}T00:00`);
  return {
    day: (iso: string) => show(at(iso), { day: "numeric", month: "short" }),
    full: (iso: string) => show(at(iso), { day: "numeric", month: "long", year: "numeric" }),
    week: (iso: string) => show(at(iso), { weekday: "short" }),
    /** From "11-15", a day in any year. */
    monthDay: (md: string) => show(at(`2024-${md}`), { day: "numeric", month: "long" }),
  };
}
