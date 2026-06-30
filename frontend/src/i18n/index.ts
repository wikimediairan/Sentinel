import { createI18n } from "vue-i18n";

import { loadCodexStyles } from "@/codex/styles";
import en from "./locales/en";
import fa from "./locales/fa";

export type AppLocale = "en" | "fa";

const STORAGE_KEY = "sentinel-locale";

export function detectBrowserLocale(): AppLocale {
  const lang = navigator.language.toLowerCase();
  if (lang.startsWith("fa")) return "fa";
  return "en";
}

export function storedLocale(): AppLocale {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved === "fa" || saved === "en") return saved;
  return detectBrowserLocale();
}

export function applyDocumentLocale(locale: AppLocale): void {
  const root = document.documentElement;
  root.lang = locale === "fa" ? "fa" : "en";
  root.dir = locale === "fa" ? "rtl" : "ltr";
  loadCodexStyles(locale === "fa" ? "rtl" : "ltr");
}

export function persistLocale(locale: AppLocale): void {
  localStorage.setItem(STORAGE_KEY, locale);
  applyDocumentLocale(locale);
}

const initial = typeof window !== "undefined" ? storedLocale() : "en";
if (typeof window !== "undefined") {
  applyDocumentLocale(initial);
}

export const i18n = createI18n({
  legacy: false,
  locale: initial,
  fallbackLocale: "en",
  messages: { en, fa },
});

export function setAppLocale(locale: AppLocale): void {
  i18n.global.locale.value = locale;
  persistLocale(locale);
}