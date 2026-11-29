import en from "./en.json";
import hi from "./hi.json";

export type Locale = "en" | "hi";
const DICT = { en, hi };

export function t(locale: Locale, key: keyof typeof en): string {
  return DICT[locale][key] ?? en[key];
}
