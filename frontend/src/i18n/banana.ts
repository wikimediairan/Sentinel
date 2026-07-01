import Banana from "banana-i18n";

type MessageTree = Record<string, unknown>;

export function flattenMessages(tree: MessageTree, prefix = ""): Record<string, string> {
  const flat: Record<string, string> = {};
  for (const [key, value] of Object.entries(tree)) {
    if (key === "@metadata") continue;
    const fullKey = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") {
      flat[fullKey] = value;
    } else if (value && typeof value === "object") {
      Object.assign(flat, flattenMessages(value as MessageTree, fullKey));
    }
  }
  return flat;
}

export type BananaBundle = {
  banana: Banana;
  keys: Set<string>;
};

export function createBanana(locale: string, tree: MessageTree): BananaBundle {
  const flat = flattenMessages(tree);
  const banana = new Banana(locale);
  banana.load(flat);
  return { banana, keys: new Set(Object.keys(flat)) };
}

export function formatBananaMessage(
  bundle: BananaBundle,
  key: string,
  params?: (string | number)[],
): string {
  if (!params?.length) {
    return bundle.banana.i18n(key);
  }
  return bundle.banana.i18n(key, ...params.map(String));
}

export function hasBananaMessage(bundle: BananaBundle, key: string): boolean {
  return bundle.keys.has(key);
}