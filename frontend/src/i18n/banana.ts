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

export function createBanana(locale: string, tree: MessageTree): Banana {
  const banana = new Banana(locale);
  banana.load(flattenMessages(tree));
  return banana;
}

export function formatBananaMessage(
  banana: Banana,
  key: string,
  params?: (string | number)[],
): string {
  if (!params?.length) {
    return banana.i18n(key);
  }
  return banana.i18n(key, ...params.map(String));
}

export function hasBananaMessage(banana: Banana, key: string): boolean {
  try {
    banana.getMessage(key);
    return true;
  } catch {
    return false;
  }
}