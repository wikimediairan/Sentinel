#!/usr/bin/env node
/**
 * Validate translatewiki locale files.
 * Usage: node scripts/i18n-check.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const localesDir = path.join(__dirname, "../frontend/src/i18n/locales");

/** @param {unknown} node @param {string} prefix */
function flattenKeys(node, prefix = "") {
  /** @type {string[]} */
  const keys = [];
  if (!node || typeof node !== "object" || Array.isArray(node)) return keys;
  for (const [key, value] of Object.entries(node)) {
    if (key === "@metadata") continue;
    const full = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") keys.push(full);
    else keys.push(...flattenKeys(value, full));
  }
  return keys;
}

const en = JSON.parse(fs.readFileSync(path.join(localesDir, "en.json"), "utf8"));
const qqq = JSON.parse(fs.readFileSync(path.join(localesDir, "qqq.json"), "utf8"));

const enKeys = new Set(flattenKeys(en));
const qqqKeys = new Set(Object.keys(qqq).filter((k) => k !== "@metadata"));

/** @type {string[]} */
const missingQqq = [...enKeys].filter((k) => !qqqKeys.has(k)).sort();
/** @type {string[]} */
const extraQqq = [...qqqKeys].filter((k) => !enKeys.has(k)).sort();

let failed = false;

if (missingQqq.length) {
  failed = true;
  console.error("Missing qqq.json entries for en.json keys:");
  for (const key of missingQqq) console.error(`  - ${key}`);
}

if (extraQqq.length) {
  failed = true;
  console.error("qqq.json contains keys not present in en.json:");
  for (const key of extraQqq) console.error(`  - ${key}`);
}

for (const file of fs.readdirSync(localesDir)) {
  if (!file.endsWith(".json") || file === "en.json" || file === "qqq.json") continue;
  const data = JSON.parse(fs.readFileSync(path.join(localesDir, file), "utf8"));
  const localeKeys = new Set(flattenKeys(data));
  const missing = [...enKeys].filter((k) => !localeKeys.has(k));
  if (missing.length) {
    console.warn(`${file}: missing ${missing.length} keys (ok before translatewiki export)`);
  }
}

if (failed) process.exit(1);
console.log(`i18n check passed (${enKeys.size} en keys, ${qqqKeys.size} qqq entries)`);