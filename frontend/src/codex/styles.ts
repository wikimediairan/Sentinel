import codexLtr from "@wikimedia/codex/dist/codex.style.css?url";
import codexRtl from "@wikimedia/codex/dist/codex.style-rtl.css?url";

const LINK_ID = "codex-styles";

export function loadCodexStyles(dir: "ltr" | "rtl" = document.documentElement.dir === "rtl" ? "rtl" : "ltr"): void {
  const href = dir === "rtl" ? codexRtl : codexLtr;
  let link = document.getElementById(LINK_ID) as HTMLLinkElement | null;
  if (!link) {
    link = document.createElement("link");
    link.id = LINK_ID;
    link.rel = "stylesheet";
    document.head.appendChild(link);
  }
  if (link.href !== href) {
    link.href = href;
  }
}

loadCodexStyles();