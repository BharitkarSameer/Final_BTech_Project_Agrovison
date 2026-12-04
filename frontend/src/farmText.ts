import { useTranslation } from "react-i18next";
import type { Check, CostItem } from "./api";

/** Fruit trees and vines are not sown each season, so days from sowing mean nothing for them. */
export const SOWN_ONCE = ["mango", "orange", "mosambi", "pomegranate", "grapes"];

/** Crop on this page: crop name on the leaf scan page. */
export const LEAF_CROPS: Record<string, string> = { maize: "Corn (Maize)", tomato: "Tomato", potato: "Potato", cotton: "Cotton", sugarcane: "Sugarcane" };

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
export type CropNotes = {
  sowing: string;
  price: string;
  cost: string;
  harvests: Harvest[];
  /** Already in the ground. Once a date is there, the date decides. */
  growing: boolean;
  /** Fertiliser rounds given before the farmer began to tick them. */
  fed: string;
  waterings: { date: string; light: boolean }[];
  checks: Check[];
  /** Job name: the day it was ticked. */
  done: Record<string, string>;
  flowered: string;
  days: string;
  /** Costs by item for one acre. Their sum goes into cost. */
  sheet: Record<string, string>;
  /** Money the farmer wants to have left from this crop. */
  target: string;
};
/** A machine the farmer thinks of buying. */
export type MachineNotes = { kind: "tractor" | "other"; price: string; rent: string; run: string; acres: string; interest: string };
/** Printed on the cover of the report. */
export type WhoNotes = { name: string; village: string; taluka: string };

/** A usable number or null. */
export const ok = (v: number | null) => (v === null || Number.isNaN(v) ? null : v);
export const COST_ITEMS: CostItem[] = ["seed", "fertiliser", "manure", "protection", "labour", "machine", "bullock", "water", "other", "family"];
export const MOST_COST = 1000000;
/** The typed costs of one acre as numbers. */
export const costSheet = (s: CropNotes["sheet"]) =>
  Object.fromEntries(COST_ITEMS.flatMap((k) => {
    const v = ok(read(s[k] ?? "", 0, MOST_COST));
    return v === null ? [] : [[k, v]];
  })) as Partial<Record<CostItem, number>>;
/** The income target and the machine as the server wants them. */
export function moneyAsk(notes: CropNotes, m: MachineNotes) {
  const price = ok(read(m.price, 1, 20000000));
  const rent = ok(read(m.rent, 1, 100000));
  const acres = ok(read(m.acres, 0.1, 20000));
  return {
    target: ok(read(notes.target, 1, 100000000)),
    machine: price && rent && acres ? { kind: m.kind, price, rent, acres, run: ok(read(m.run, 0, 100000)) ?? 0, interest: ok(read(m.interest, 0, 40)) } : null,
  };
}

export const money = (v: number) => `${v < 0 ? "−" : ""}₹${Math.abs(Math.round(v)).toLocaleString("en-IN")}`;

export function useDates() {
  const { i18n } = useTranslation();
  // Latin digits, like every other number on the site.
  const show = (d: Date, o: Intl.DateTimeFormatOptions) => d.toLocaleDateString(`${i18n.resolvedLanguage}-IN-u-nu-latn`, o);
  const at = (iso: string) => new Date(`${iso}T00:00`);
  return {
    day: (iso: string) => show(at(iso), { day: "numeric", month: "short" }),
    full: (iso: string) => show(at(iso), { day: "numeric", month: "long", year: "numeric" }),
    month: (iso: string) => show(at(iso), { month: "short" }),
    week: (iso: string) => show(at(iso), { weekday: "short" }),
    /** From "11-15", a day in any year. */
    monthDay: (md: string) => show(at(`2024-${md}`), { day: "numeric", month: "long" }),
  };
}
