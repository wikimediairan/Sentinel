import asyncio
import json
from dataclasses import dataclass
from urllib.parse import quote, urljoin

import httpx

from app.config import get_settings
from app.schemas.feed import UserEditItem
from app.services.redis_client import get_redis, prefixed_key

CONTRIBS_CACHE_TTL = 300
REVISIONS_CACHE_TTL = 300
DIFF_CACHE_TTL = 86400
REV_PARENT_CACHE_TTL = 86400
MAX_PAGEIDS_PER_REQUEST = 50

_http_client: httpx.AsyncClient | None = None


class MediaWikiResolveError(Exception):
    pass


@dataclass
class ResolvedTarget:
    target_id: str
    title: str
    target_url: str


def _shared_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        settings = get_settings()
        _http_client = httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": settings.user_agent},
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _http_client


class MediaWikiClient:
    def __init__(self, wiki_url: str | None = None) -> None:
        settings = get_settings()
        self.wiki_url = (wiki_url or settings.default_wiki_url).rstrip("/")
        self.api_url = urljoin(self.wiki_url + "/", "w/api.php")
        self.headers = {"User-Agent": settings.user_agent}

    async def _get(self, params: dict) -> dict:
        client = _shared_http_client()
        response = await client.get(
            self.api_url,
            params={**params, "format": "json"},
            headers=self.headers,
        )
        response.raise_for_status()
        return response.json()

    def _diff_cache_key(self, torev: int) -> str:
        return prefixed_key(f"diff:{self.wiki_url}:{torev}")

    def _parent_cache_key(self, revid: int) -> str:
        return prefixed_key(f"revparent:{self.wiki_url}:{revid}")

    async def _get_cached_diff(self, torev: int) -> dict | None:
        redis = get_redis()
        cached = await redis.get(self._diff_cache_key(torev))
        if cached:
            return json.loads(cached)
        return None

    async def _store_diff_cache(self, torev: int, payload: dict) -> None:
        redis = get_redis()
        await redis.setex(self._diff_cache_key(torev), DIFF_CACHE_TTL, json.dumps(payload))

    async def _resolve_parent_revid(self, revid: int) -> int:
        redis = get_redis()
        parent_key = self._parent_cache_key(revid)
        cached = await redis.get(parent_key)
        if cached:
            return int(cached)

        rev_data = await self._get(
            {
                "action": "query",
                "revids": revid,
                "prop": "revisions",
                "rvprop": "ids",
            }
        )
        pages = rev_data.get("query", {}).get("pages", {})
        page = next(iter(pages.values()), None)
        if not page or page.get("missing") or not page.get("revisions"):
            raise MediaWikiResolveError(f"Revision not found: {revid}")

        parent_revid = page["revisions"][0].get("parentid")
        if not parent_revid:
            raise MediaWikiResolveError("This is the first revision — no diff available")

        await redis.setex(parent_key, REV_PARENT_CACHE_TTL, str(parent_revid))
        return parent_revid

    async def get_user_contribs(
        self,
        username: str,
        limit: int = 20,
        *,
        refresh: bool = False,
    ) -> list[UserEditItem]:
        cache_key = prefixed_key(f"contribs:{self.wiki_url}:{username}:{limit}")
        redis = get_redis()
        if refresh:
            await redis.delete(cache_key)
        else:
            cached = await redis.get(cache_key)
            if cached:
                return [UserEditItem.model_validate(item) for item in json.loads(cached)]

        data = await self._get(
            {
                "action": "query",
                "list": "usercontribs",
                "ucuser": username,
                "ucprop": "ids|title|timestamp|comment|size",
                "uclimit": limit,
            }
        )
        contribs = data.get("query", {}).get("usercontribs", [])
        items: list[UserEditItem] = []
        for row in contribs:
            revid = row.get("revid")
            if not revid:
                continue
            items.append(
                UserEditItem(
                    revid=revid,
                    username=row.get("user", username),
                    title=row.get("title", ""),
                    timestamp=row.get("timestamp", ""),
                    comment=row.get("comment", ""),
                    sizechange=row.get("sizechange"),
                    wiki_url=self.wiki_url,
                    diff_url=f"{self.wiki_url}/w/index.php?diff={revid}&oldid=prev",
                    source="user",
                )
            )

        await redis.setex(cache_key, CONTRIBS_CACHE_TTL, json.dumps([i.model_dump() for i in items]))
        await asyncio.sleep(1.1)
        return items

    async def get_article_revisions(
        self,
        page_ids: list[str],
        *,
        limit: int = 20,
        refresh: bool = False,
    ) -> list[UserEditItem]:
        if not page_ids:
            return []

        redis = get_redis()
        items: list[UserEditItem] = []
        ids_to_fetch: list[str] = []

        for page_id in page_ids:
            cache_key = prefixed_key(f"revisions:{self.wiki_url}:{page_id}:{limit}")
            if refresh:
                await redis.delete(cache_key)
            cached = await redis.get(cache_key)
            if cached:
                items.extend(
                    UserEditItem.model_validate(row) for row in json.loads(cached)
                )
            else:
                ids_to_fetch.append(page_id)

        for offset in range(0, len(ids_to_fetch), MAX_PAGEIDS_PER_REQUEST):
            batch = ids_to_fetch[offset : offset + MAX_PAGEIDS_PER_REQUEST]
            data = await self._get(
                {
                    "action": "query",
                    "pageids": "|".join(batch),
                    "prop": "revisions",
                    "rvlimit": limit,
                    "rvprop": "ids|timestamp|user|comment|size|parentid",
                }
            )
            pages = data.get("query", {}).get("pages", {})
            for page in pages.values():
                if page.get("missing") is not None or int(page.get("pageid", -1)) < 0:
                    continue
                page_id = str(page["pageid"])
                page_title = page.get("title", "")
                revisions = page.get("revisions", [])
                page_items: list[UserEditItem] = []
                for index, rev in enumerate(revisions):
                    revid = rev.get("revid")
                    if not revid:
                        continue
                    sizechange = None
                    if index + 1 < len(revisions):
                        sizechange = rev.get("size", 0) - revisions[index + 1].get("size", 0)
                    page_items.append(
                        UserEditItem(
                            revid=revid,
                            username=rev.get("user", ""),
                            title=page_title,
                            timestamp=rev.get("timestamp", ""),
                            comment=rev.get("comment", ""),
                            sizechange=sizechange,
                            wiki_url=self.wiki_url,
                            diff_url=f"{self.wiki_url}/w/index.php?diff={revid}&oldid=prev",
                            source="article",
                            page_id=page_id,
                            parent_revid=rev.get("parentid"),
                        )
                    )
                cache_key = prefixed_key(f"revisions:{self.wiki_url}:{page_id}:{limit}")
                await redis.setex(
                    cache_key,
                    REVISIONS_CACHE_TTL,
                    json.dumps([row.model_dump() for row in page_items]),
                )
                items.extend(page_items)
            if offset + MAX_PAGEIDS_PER_REQUEST < len(ids_to_fetch):
                await asyncio.sleep(1.1)

        return items

    async def get_diff(self, fromrev: int, torev: int) -> dict:
        cached = await self._get_cached_diff(torev)
        if cached:
            return cached

        data = await self._get(
            {
                "action": "compare",
                "fromrev": fromrev,
                "torev": torev,
                "prop": "diff|ids|title|user|comment|size",
            }
        )
        result = self._normalize_compare(data)
        await self._store_diff_cache(torev, result)
        return result

    async def get_diff_for_revid(self, revid: int, parent_revid: int | None = None) -> dict:
        cached = await self._get_cached_diff(revid)
        if cached:
            return cached

        if parent_revid is None:
            parent_revid = await self._resolve_parent_revid(revid)

        return await self.get_diff(parent_revid, revid)

    def _normalize_compare(self, data: dict) -> dict:
        if "error" in data:
            err = data["error"]
            raise MediaWikiResolveError(err.get("info", "Diff not available"))

        compare = data.get("compare", {})
        diff_html = compare.get("body") or compare.get("*", "")
        if diff_html and not diff_html.lstrip().startswith("<table"):
            diff_html = f'<table class="diff">{diff_html}</table>'

        return {
            "title": (
                compare.get("totitle")
                or compare.get("fromtitle")
                or compare.get("toslot", {}).get("contenttitle")
                or compare.get("title", "")
            ),
            "from_revid": compare.get("fromrevid"),
            "to_revid": compare.get("torevid"),
            "diff_html": diff_html,
            "diff_size": compare.get("diffsize"),
            "wiki_url": self.wiki_url,
        }

    async def resolve_user(self, query: str) -> ResolvedTarget:
        query = query.strip()
        if not query:
            raise MediaWikiResolveError("Username or user ID is required")

        if query.isdigit():
            data = await self._get(
                {
                    "action": "query",
                    "list": "users",
                    "ususerids": query,
                    "usprop": "userid|name",
                }
            )
        else:
            data = await self._get(
                {
                    "action": "query",
                    "list": "users",
                    "ususers": query,
                    "usprop": "userid|name",
                }
            )

        users = data.get("query", {}).get("users", [])
        if not users or users[0].get("missing") is not None or not users[0].get("userid"):
            raise MediaWikiResolveError(f"User not found: {query}")

        user = users[0]
        username = user["name"]
        userid = str(user["userid"])
        target_url = f"{self.wiki_url}/wiki/Special:Contributions/{quote(username.replace(' ', '_'))}"
        return ResolvedTarget(target_id=userid, title=username, target_url=target_url)

    async def resolve_article(self, query: str) -> ResolvedTarget:
        query = query.strip()
        if not query:
            raise MediaWikiResolveError("Article title or page ID is required")

        if query.isdigit():
            data = await self._get(
                {
                    "action": "query",
                    "pageids": query,
                    "prop": "info",
                    "inprop": "url",
                }
            )
        else:
            data = await self._get(
                {
                    "action": "query",
                    "titles": query,
                    "prop": "info",
                    "inprop": "url",
                }
            )

        pages = data.get("query", {}).get("pages", {})
        if not pages:
            raise MediaWikiResolveError(f"Article not found: {query}")

        page = next(iter(pages.values()))
        if page.get("missing") is not None or int(page.get("pageid", -1)) < 0:
            raise MediaWikiResolveError(f"Article not found: {query}")

        pageid = str(page["pageid"])
        title = page.get("title", query)
        target_url = page.get("fullurl") or f"{self.wiki_url}/wiki/{quote(title.replace(' ', '_'))}"
        return ResolvedTarget(target_id=pageid, title=title, target_url=target_url)

    async def resolve_revision(self, query: str) -> ResolvedTarget:
        query = query.strip()
        if not query.isdigit():
            raise MediaWikiResolveError("Revision ID must be numeric")
        revid = int(query)

        data = await self._get(
            {
                "action": "query",
                "revids": revid,
                "prop": "revisions|info",
                "rvprop": "ids|timestamp|user|comment",
                "inprop": "url",
            }
        )
        pages = data.get("query", {}).get("pages", {})
        page = next(iter(pages.values()), None)
        if not page or page.get("missing") or not page.get("revisions"):
            raise MediaWikiResolveError(f"Revision not found: {revid}")

        title = page.get("title", "")
        target_url = f"{self.wiki_url}/w/index.php?diff={revid}&oldid=prev"
        display = f"{title} (rev {revid})"
        return ResolvedTarget(target_id=str(revid), title=display, target_url=target_url)