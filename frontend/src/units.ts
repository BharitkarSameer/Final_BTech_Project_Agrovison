import { useTranslation } from "react-i18next";

/** kg per hectare to quintal per acre: 1 ha = 2.47105 acre, 1 quintal = 100 kg. */
const Q_PER_ACRE = 1 / 247.105;

/** Heavy crops such as sugarcane and fruit read better in tonnes. */
const heavy = (kgPerHa: number) => kgPerHa >= 8000;

const round = (v: number) => (v >= 20 ? Math.round(v) : Math.round(v * 10) / 10);

export function useUnits() {
  const { t, i18n } = useTranslation();
  const num = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 1 });
  return {
    num,
    lang: i18n.resolvedLanguage,
    /** Unit and converter for one crop, decided once so a range never mixes units. */
    forCrop(typical: number) {
      const tonnes = heavy(typical);
      const acre = (kg: number) => round(kg * Q_PER_ACRE * (tonnes ? 0.1 : 1));
      return { acre, text: (kg: number) => num(acre(kg)), unit: t(tonnes ? "units.tAcre" : "units.qAcre") };
    },
  };
}
