import { i18n } from "@/i18n";

export function formatRelativeTime(timestamp: string): string {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return timestamp;

  const t = i18n.global.t;
  const diffMs = Date.now() - date.getTime();
  const mins = Math.floor(diffMs / 60_000);

  if (mins < 1) return t("time.justNow");
  if (mins < 60) return t("time.minutesAgo", { n: mins });

  const hours = Math.floor(mins / 60);
  if (hours < 24) return t("time.hoursAgo", { n: hours });

  const days = Math.floor(hours / 24);
  if (days < 7) return t("time.daysAgo", { n: days });

  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: date.getFullYear() !== new Date().getFullYear() ? "numeric" : undefined,
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatSizeChange(bytes: number | null | undefined): string | null {
  if (bytes == null) return null;
  const sign = bytes >= 0 ? "+" : "";
  return `${sign}${bytes.toLocaleString()} B`;
}