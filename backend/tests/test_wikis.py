"""Unit tests for wiki allowlist helper (T431886)."""

import pytest
from fastapi import HTTPException

from app.config import get_settings
from app.services.wikis import (
    allowed_wiki_urls,
    normalize_wiki_url,
    resolve_allowed_wiki_url,
    supported_wiki_options,
)


def test_normalize_strips_whitespace_and_trailing_slash():
    assert normalize_wiki_url("  https://en.wikipedia.org/  ") == "https://en.wikipedia.org"


def test_allowed_urls_include_default_and_supported():
    settings = get_settings()
    allowed = allowed_wiki_urls()
    assert normalize_wiki_url(settings.default_wiki_url) in allowed
    for url in settings.supported_wiki_list:
        assert url in allowed


def test_resolve_none_uses_default():
    settings = get_settings()
    assert resolve_allowed_wiki_url(None) == normalize_wiki_url(settings.default_wiki_url)
    assert resolve_allowed_wiki_url("") == normalize_wiki_url(settings.default_wiki_url)
    assert resolve_allowed_wiki_url("   ") == normalize_wiki_url(settings.default_wiki_url)


def test_resolve_rejects_unknown():
    with pytest.raises(HTTPException) as exc_info:
        resolve_allowed_wiki_url("https://evil.example/")
    assert exc_info.value.status_code == 400
    assert "supported" in str(exc_info.value.detail).lower()


def test_resolve_accepts_supported_with_trailing_slash():
    settings = get_settings()
    if not settings.supported_wiki_list:
        pytest.skip("no supported wikis configured")
    wiki = settings.supported_wiki_list[0]
    assert resolve_allowed_wiki_url(wiki + "/") == wiki


def test_supported_wiki_options_deduped_and_labeled():
    options = supported_wiki_options()
    urls = [o["url"] for o in options]
    assert len(urls) == len(set(urls))
    assert all(o.get("label") for o in options)
