# Sentinel

Centralized Wikipedia monitoring and bookmarking tool for FaWiki patrollers. Complements RTRC with curated watchlists, shared notes, and admin-gated community access.

**Hosting target:** [Toolforge](https://wikitech.wikimedia.org/wiki/Portal:Toolforge) (see `deploy/toolforge.md`)

## Quick start (local)

```bash
cp .env.example .env
# Edit .env — set INITIAL_ADMIN_USERNAME to your Wikimedia username for local bootstrap

docker compose up -d db redis
docker compose up backend   # runs migrations + API on :8000

# Separate terminal — frontend dev server with API proxy
cd frontend && npm install && npm run dev
```

Open http://localhost:5173

## Phase 2 features (monitoring)

- **Collections** — group bookmarks into private or shared collections
- **Tags** — label bookmarks; filter the list by tag in the sidebar
- **Bookmark drawer** — notes, activity, and manage tabs (tags + collections)
- **Live feed** — WebSocket push when the poller finds new edits (`/api/feed/ws`)
- **Feed filters** — show edits from bookmarked users, articles, or both
- **Diff preview** — in-app diff modal (MediaWiki compare API, Redis-cached)

Local dev runs the poller inside the backend process (`FEED_POLLER_ENABLED=true` in `.env`). On Toolforge, use a [continuous job](deploy/toolforge.md) and set `FEED_POLLER_ENABLED=false` on the webservice.

## Phase 4 features (polish)

- **Settings** (`/settings`) — default wiki preference for new bookmarks
- **Multi-wiki** — pick wiki when adding bookmarks; per-bookmark `wiki_url` supported
- **Table view** — toggle bookmark list layout on the dashboard
- **EventStreams** — optional Wikimedia SSE listener (`EVENTSTREAMS_ENABLED=true`); uses `stream.wikimedia.org` only. The server closes long-lived connections periodically; Sentinel reconnects automatically (info-level log, not an error).

```bash
# Smoke-test the stream (from backend/)
USER_AGENT='Sentinel/0.1 (http://localhost:8000; dev@localhost)' PYTHONPATH=. python scripts/test_eventstreams.py
```

PII handling stays **checkbox attestation only** — no LLM or external scanning services.

## UI — Wikimedia Codex

The frontend uses [**Codex**](https://doc.wikimedia.org/codex/latest/) (`@wikimedia/codex` 2.6.0), Wikimedia’s design system:

- **Components** — `CdxButton`, `CdxDialog`, `CdxTabs`, `CdxField`, `CdxTextInput`, `CdxSelect`, `CdxMessage`, `CdxToast`, etc.
- **Styles** — Codex design tokens (`codex.style.css` / `codex.style-rtl.css`); layout helpers in `frontend/src/assets/sentinel.css`
- **i18n bridge** — `CdxI18nFunction` wired to vue-i18n (`frontend/src/codex/i18n.ts`)
- **RTL** — Persian locale loads the RTL stylesheet and sets `dir="rtl"`

No Tailwind or custom dark mode — matches Vector/Wikimedia tool conventions.

## Internationalization

- **English** (default) plus community translations via [translatewiki.net](https://translatewiki.net/)
- [vue-i18n](https://vue-i18n.intlify.dev/) + [banana-i18n](https://github.com/wikimedia/banana-i18n) for MediaWiki message syntax
- Switch language in **Settings** — preference stored in `localStorage` (`sentinel-locale`)
- RTL locales (e.g. Persian) enable `dir="rtl"` automatically
- Locale files: `frontend/src/i18n/locales/*.json` (`en.json` + `qqq.json` maintained by developers)

## Phase 3 features (admin)

- **Admin hub** (`/admin`) — pending approvals, user suspend/reinstate, flagged notes queue, audit log
- **Note flagging** — patrollers flag inappropriate notes; admins restore or remove
- **Threaded notes** — reply to notes on bookmark targets
- **Edit bookmarks** — bookmark a specific wiki revision by ID

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

### Without Docker

```bash
# MariaDB + Redis running locally
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Production build (Toolforge)

```bash
npm run build:frontend   # → backend/app/static/
git add backend/app/static && git commit -m "Build frontend"
```

Commit the static assets before pushing — Toolforge does not build the Vue app
automatically. See `deploy/toolforge.md`.

## Project layout

```
sentinel/
├── .gitlab/            # Merge request template
├── CHANGELOG.md        # Release history
├── CONTRIBUTING.md     # How to contribute
├── DESIGN.md           # System design (WMCS-aware)
├── deploy/             # Toolforge deployment guide
├── backend/            # FastAPI + SQLAlchemy + Alembic
├── frontend/           # Vue 3 SPA
├── Procfile            # Toolforge webservice entry
└── docker-compose.yml  # Local dev (MariaDB + Redis)
```

## API docs

When the backend is running: http://localhost:8000/docs

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Release history is in [CHANGELOG.md](CHANGELOG.md).

## Development

Much of this codebase was written with the help of AI coding assistants. Every change is manually reviewed and tested by humans before it is merged or released.

## License

GPLv3+ (recommended for Toolforge; see [right to fork policy](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Right_to_fork_policy))