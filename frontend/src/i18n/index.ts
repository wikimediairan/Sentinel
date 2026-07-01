import { createI18n, type Composer } from "vue-i18n";

import { loadCodexStyles } from "@/codex/styles";
import {
  createBanana,
  flattenMessages,
  formatBananaMessage,
  hasBananaMessage,
  type BananaBundle,
} from "./banana";

type MessageTree = Record<string, unknown>;

const localeModules = import.meta.glob<{ default: MessageTree }>("./locales/*.json", {
  eager: true,
});

export type AppLocale = string;

export const SOURCE_LOCALE = "en";
export const TRANSLATOR_DOC_LOCALE = "qqq";

const STORAGE_KEY = "sentinel-locale";

const RTL_LOCALES = new Set(["fa", "ar", "he", "ur"]);

function loadLocaleTrees(): Record<string, MessageTree> {
  const trees: Record<string, MessageTree> = {};
  for (const [path, mod] of Object.entries(localeModules)) {
    const code = path.match(/\/([^/]+)\.json$/)?.[1];
    if (!code || code === TRANSLATOR_DOC_LOCALE) continue;
    trees[code] = { ...mod.default };
  }
  return trees;
}

const localeTrees = loadLocaleTrees();
export const availableLocales = Object.keys(localeTrees).sort();

const bananas: Record<string, BananaBundle> = {};
const vueMessages: Record<string, MessageTree> = {};

for (const [code, tree] of Object.entries(localeTrees)) {
  bananas[code] = createBanana(code, tree);
  const copy = { ...tree };
  delete copy["@metadata"];
  vueMessages[code] = copy;
}

function composer(): Composer {
  return i18n.global as unknown as Composer;
}

export function currentLocale(): string {
  return composer().locale.value;
}

function setCurrentLocale(locale: string): void {
  composer().locale.value = locale;
}

export function isRtlLocale(locale: string): boolean {
  return RTL_LOCALES.has(locale) || locale.startsWith("fa-");
}

export function detectBrowserLocale(): AppLocale {
  const lang = navigator.language.toLowerCase();
  if (lang.startsWith("fa") && availableLocales.includes("fa")) return "fa";
  return SOURCE_LOCALE;
}

export function storedLocale(): AppLocale {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved && availableLocales.includes(saved)) return saved;
  return detectBrowserLocale();
}

export function applyDocumentLocale(locale: AppLocale): void {
  const root = document.documentElement;
  root.lang = locale;
  root.dir = isRtlLocale(locale) ? "rtl" : "ltr";
  loadCodexStyles(isRtlLocale(locale) ? "rtl" : "ltr");
}

export function persistLocale(locale: AppLocale): void {
  localStorage.setItem(STORAGE_KEY, locale);
  applyDocumentLocale(locale);
}

const initial = typeof window !== "undefined" ? storedLocale() : SOURCE_LOCALE;
if (typeof window !== "undefined") {
  applyDocumentLocale(initial);
}

export const i18n = createI18n({
  legacy: false,
  locale: initial,
  fallbackLocale: SOURCE_LOCALE,
  // Nested JSON maps to dotted vue-i18n keys; values are MediaWiki-syntax strings.
  messages: vueMessages as never,
});

function normalizeParams(args: unknown[]): (string | number)[] | undefined {
  if (!args.length) return undefined;
  const first = args[0];
  if (Array.isArray(first)) {
    return first as (string | number)[];
  }
  if (first && typeof first === "object") {
    return Object.values(first as Record<string, string | number>);
  }
  return args as (string | number)[];
}

export function translate(key: string, ...args: unknown[]): string {
  const locale = currentLocale();
  const bundle = bananas[locale] ?? bananas[SOURCE_LOCALE];
  const params = normalizeParams(args);
  if (bundle && hasBananaMessage(bundle, key)) {
    return formatBananaMessage(bundle, key, params);
  }
  const fallback = bananas[SOURCE_LOCALE];
  if (fallback && hasBananaMessage(fallback, key)) {
    return formatBananaMessage(fallback, key, params);
  }
  return key;
}

const globalComposer = composer();
const originalT = globalComposer.t.bind(globalComposer);
globalComposer.t = ((key: string, ...args: unknown[]) => {
  const locale = currentLocale();
  const bundle = bananas[locale] ?? bananas[SOURCE_LOCALE];
  if (bundle && hasBananaMessage(bundle, key)) {
    return translate(key, ...args);
  }
  if (args.length === 0) return originalT(key);
  if (args.length === 1) return originalT(key, args[0] as never);
  return originalT(key, args[0] as never, args[1] as never);
}) as typeof globalComposer.t;

export function setAppLocale(locale: AppLocale): void {
  if (!availableLocales.includes(locale)) return;
  setCurrentLocale(locale);
  persistLocale(locale);
}

export function localeLabel(code: string): string {
  const key = `settings.lang.${code}`;
  const sourceBundle = bananas[SOURCE_LOCALE];
  if (sourceBundle && hasBananaMessage(sourceBundle, key)) {
    return translate(key);
  }
  try {
    const display = new Intl.DisplayNames([currentLocale(), SOURCE_LOCALE], {
      type: "language",
    });
    return display.of(code) ?? code;
  } catch {
    return code;
  }
}

export function exportFlatMessages(locale: string): Record<string, string> {
  const tree = localeTrees[locale];
  return tree ? flattenMessages(tree) : {};
}