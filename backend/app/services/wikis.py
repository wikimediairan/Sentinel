"""Supported-wiki allowlist shared by settings, bookmarks, and feed.

Allowlist is ``DEFAULT_WIKI_URL`` plus ``SUPPORTED_WIKIS`` from config
(see README multi-wiki section and ``.env.example``).
"""

from __future__ import annotations

from urllib.parse import urlparse

from fastapi import HTTPException

from app.config import get_settings


def normalize_wiki_url(url: str) -> str:
    return url.strip().rstrip("/")


def wiki_label(url: str) -> str:
    host = urlparse(url).netloc or url
    return host.replace(".wikipedia.org", "").replace(".", " ").title() or host


def allowed_wiki_urls() -> set[str]:
    """Normalized set of wiki base URLs users may select."""
    settings = get_settings()
    urls = [settings.default_wiki_url, *settings.supported_wiki_list]
    return {normalize_wiki_url(u) for u in urls if u and u.strip()}


def supported_wiki_options() -> list[dict[str, str]]:
    """Ordered list of ``{url, label}`` for settings / UI (deduped)."""
    settings = get_settings()
    wikis = [settings.default_wiki_url, *settings.supported_wiki_list]
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for url in wikis:
        if not url or not url.strip():
            continue
        normalized = normalize_wiki_url(url)
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append({"url": normalized, "label": wiki_label(normalized)})
    return result


def resolve_allowed_wiki_url(wiki_url: str | None) -> str:
    """Return a normalized allowlisted wiki URL, or raise HTTP 400.

    ``None`` or empty uses ``default_wiki_url`` (always allowlisted by construction).
    """
    settings = get_settings()
    if wiki_url is None or not str(wiki_url).strip():
        return normalize_wiki_url(settings.default_wiki_url)

    normalized = normalize_wiki_url(wiki_url)
    if normalized not in allowed_wiki_urls():
        raise HTTPException(status_code=400, detail="Wiki not in supported list")
    return normalized
