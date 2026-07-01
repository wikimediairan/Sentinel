#!/usr/bin/env node
/**
 * One-time / maintenance helper: export nested locale objects to translatewiki JSON.
 * Usage: node scripts/i18n-migrate-to-json.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const localesDir = path.join(__dirname, "../frontend/src/i18n/locales");
const require = createRequire(import.meta.url);

/** @param {string} file */
function loadTsLocale(file) {
  let src = fs.readFileSync(path.join(localesDir, file), "utf8");
  src = src
    .replace(/^import[\s\S]*?;\s*/gm, "")
    .replace(/^type[\s\S]*?;\s*/gm, "")
    .replace(/\s+as const/g, "")
    .replace(/^export default\s+\w+;?\s*$/gm, "")
    .replace(/^export default\s+/m, "const locale = ");
  if (!/^const locale\s*=/.test(src.trim())) {
    src = src.replace(/^const \w+(?::[^=]+)?\s*=\s*/m, "const locale = ");
  }
  if (!src.trimStart().startsWith("const locale")) {
    throw new Error(`Could not parse locale file: ${file}`);
  }
  // eslint-disable-next-line no-eval
  return eval(`${src}; locale;`);
}

/** @param {string} value */
function toTranslatewikiParams(value) {
  let index = 0;
  return value.replace(/\{(\w+)\}/g, () => {
    index += 1;
    return `$${index}`;
  });
}

/** @param {unknown} node */
function convertMessages(node) {
  if (typeof node === "string") return toTranslatewikiParams(node);
  if (node && typeof node === "object" && !Array.isArray(node)) {
    /** @type {Record<string, unknown>} */
    const out = {};
    for (const [key, value] of Object.entries(node)) {
      out[key] = convertMessages(value);
    }
    return out;
  }
  return node;
}

/** @param {Record<string, unknown>} obj @param {string} prefix */
function flattenKeys(obj, prefix = "") {
  /** @type {Record<string, string>} */
  const flat = {};
  for (const [key, value] of Object.entries(obj)) {
    const full = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") {
      flat[full] = value;
    } else if (value && typeof value === "object") {
      Object.assign(flat, flattenKeys(/** @type {Record<string, unknown>} */ (value), full));
    }
  }
  return flat;
}

/** @param {string} key @param {string} value */
function qqqEntry(key, value) {
  const params = [...value.matchAll(/\$(\d+)/g)].map((m) => m[1]);
  let doc = `Message displayed in Sentinel.\nKey: ${key}`;
  if (params.length) {
    doc += `\n\nParameters:\n${params.map((p) => `* $${p} – parameter ${p}`).join("\n")}`;
  }
  return doc;
}

function writeJson(file, data) {
  fs.writeFileSync(path.join(localesDir, file), `${JSON.stringify(data, null, "\t")}\n`);
}

const en = loadTsLocale("en.ts");
const fa = loadTsLocale("fa.ts");

const enConverted = convertMessages(en);
const faConverted = convertMessages(fa);

writeJson("en.json", {
  "@metadata": { authors: ["Arian"] },
  .../** @type {object} */ (enConverted),
});

writeJson("fa.json", {
  "@metadata": { authors: ["Arian"] },
  .../** @type {object} */ (faConverted),
});

const flat = flattenKeys(enConverted);
/** @type {Record<string, string>} */
const qqq = {
  "@metadata": { authors: ["Arian"] },
};
for (const [key, value] of Object.entries(flat)) {
  qqq[key] = qqqEntry(key, value);
}
writeJson("qqq.json", qqq);

console.log(`Wrote en.json, fa.json, qqq.json (${Object.keys(flat).length} message keys)`);