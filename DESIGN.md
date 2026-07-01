# Sentinel — Centralized Wikipedia Monitoring & Bookmarking

**Version:** 1.5  
**Status:** Phase 4 complete (polish + i18n)
**Primary wiki:** Persian Wikipedia (`fa.wikipedia.org`)  
**Hosting:** Wikimedia Cloud Services (Toolforge primary; Cloud VPS fallback)  
**Complements:** RTRC (real-time firehose) with curated watchlists, shared notes, and admin oversight

---

## 1. Problem & Positioning

Wikipedia patrollers use native watchlists and tools like RTRC to catch vandalism. RTRC streams *all* recent changes; watchlists are per-user and lack shared context. Sentinel fills the gap:

| Tool | Role |
|------|------|
| **RTRC** | Broad, real-time recent-changes firehose |
| **Native watchlist** | Per-user article monitoring on-wiki |
| **Sentinel** | Curated bookmarks, collaborative notes, collections, admin-gated access |

Patrollers bookmark suspicious users/articles, attach community-visible notes, organize cases into collections, and monitor bookmarked users' edits from one dashboard.

---

## 2. Hosting: Wikimedia Cloud Services

### Recommended: Toolforge

Sentinel fits Toolforge well: OAuth web tool, FaWiki API polling, community patrollers, public URL at `https://sentinel.toolforge.org`.

| Component | Toolforge solution |
|-----------|-------------------|
| **Web app** | [Build Service](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Build_Service) + Kubernetes webservice; FastAPI ASGI via Gunicorn/Uvicorn ([tutorial](https://wikitech.wikimedia.org/wiki/Help:Toolforge/My_first_Python_ASGI_tool)) |
| **App database** | [ToolsDB](https://wikitech.wikimedia.org/wiki/Help:Toolforge/ToolsDB) (MariaDB) — default for tool data |
| **Cache / sessions** | Shared [Redis](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Redis) at `redis.svc.tools.eqiad1.wikimedia.cloud:6379` — **must prefix all keys** (`openssl rand -base64 32`) |
| **Background poller** | [Continuous job](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Kubernetes#Kubernetes_continuous_jobs) (`python -m app.services.poller`); webservice sets `FEED_POLLER_ENABLED=false` |
| **Secrets** | `toolforge envvars` for OAuth client secret, encryption keys |
| **Source** | GitLab repo on `gitlab.wikimedia.org/toolforge-repos/` |
| **OAuth redirect** | `https://sentinel.toolforge.org/api/auth/oauth/callback` |

**Toolforge constraints to respect:**

- OSI-approved open-source license (GPLv3+ recommended)
- No collection of private data beyond WMCS Terms of Use
- MediaWiki API rate limit: ≤ 1 req/sec; shared egress IP — batch and cache aggressively
- Redis is multi-tenant: prefix every key with app-specific secret
- ToolsDB is MariaDB, not PostgreSQL — schema uses portable SQLAlchemy types

### Fallback: Cloud VPS

Use Cloud VPS only if Toolforge limits block you (e.g. need dedicated PostgreSQL without Trove approval, custom networking). Cloud VPS gives full VM control but requires project approval, instance lifecycle management, and self-operated DB/Redis.

| Need | Cloud VPS approach |
|------|-------------------|
| PostgreSQL | Trove instance (Phabricator approval) or self-managed on VM |
| Redis | Self-managed on VM or private container |
| HTTPS | [Web proxy](https://wikitech.wikimedia.org/wiki/Help:Web_server) + LetsEncrypt or WMCS proxy |

### Local development

Docker Compose runs MariaDB + Redis to mirror Toolforge's data layer. Production config via environment variables only.

---

## 3. Scope

### Phase 1 — MVP (complete)

- Wikimedia OAuth 2.0 login (`mwoauth-authonly`)
- Manual admin approval before tool access
- Bookmark **articles** and **users**
- Public notes on bookmark targets (flat, no threading)
- Dashboard: bookmark list + edit feed for bookmarked users and articles
- Admin panel: pending user approvals
- Single wiki: `fa.wikipedia.org` (schema supports multi-wiki later)
- Dark mode UI
- Static SPA served by FastAPI (single Toolforge webservice)

### Phase 2 — Monitoring (complete)

- **Collections** — private or shared groupings via `collection_bookmarks` pivot
- **Tags** — JSON tag list on bookmarks; filter via `GET /api/bookmarks?tag=`
- **Bookmark PATCH** — update tags and collection membership
- **Live feed** — background poller (in-process locally; continuous job on Toolforge)
- **WebSocket** — `GET /api/feed/ws` pushes new edits to connected dashboards
- **Feed filters** — `GET /api/feed/user-edits?source=user|article`
- **Diff preview** — `GET /api/feed/diff?revid=` with Redis cache (24 h)
- **Bookmark drawer** — notes, activity, manage (tags + collections)
- **Diff modal** — in-app diff preview from FaWiki compare API

### Phase 3 — Admin (complete)

- **Admin hub** — tabbed UI: pending users, user management, flagged notes, audit log
- **User suspension** — suspend/reinstate active users (admins protected)
- **Note flagging** — any user can flag; admins restore or remove
- **Audit logs** — append-only trail for approvals, rejections, suspensions, note moderation
- **Threaded notes** — replies via `parent_note_id` (one level deep in UI)
- **Edit bookmarks** — bookmark a specific revision by rev ID

### Phase 4 — Polish (complete)

- **Settings page** — default wiki preference (`user.wiki_url`)
- **Multi-wiki UI** — wiki selector when adding bookmarks
- **Table view** — toggle bookmark list layout on dashboard
- **EventStreams** — optional SSE listener for faster edit detection (no external services)
- **i18n** — English + Persian (`fa`), RTL layout, locale in `localStorage`
- PII stays **checkbox attestation only** (no automated scanning)

### Deferred (Phase 5+)

- Email/push notifications
- Mobile bookmark modal, deep note threading UI

---

## 4. Architecture

```
┌─────────────────────────────────────────────────────────────┐
│     Frontend (Vue 3 SPA — built to backend/static/)          │
└────────────────────────────┬────────────────────────────────┘
                             │ HTTPS
                    ┌────────▼────────┐
                    │  FastAPI        │
                    │  (Toolforge     │
                    │   Build Svc)    │
                    └────────┬────────┘
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
   ┌───────────┐      ┌─────────────┐     ┌─────────────┐
   │ OAuth     │      │ Bookmarks   │     │ Feed        │
   │ Sessions  │      │ Notes       │     │ (MW API)    │
   └─────┬─────┘      └──────┬──────┘     └──────┬──────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             ▼
              ┌──────────────────────────┐
              │ ToolsDB (MariaDB)        │
              │ Redis (sessions, cache)  │
              └──────────────────────────┘

External:
  ├─ meta.wikimedia.org (OAuth 2.0)
  └─ fa.wikipedia.org/w/api.php (usercontribs, compare, revisions)
```

### Phase 2: Background poller (Toolforge continuous job)

```
┌──────────────┐     every 30-60s      ┌─────────────────┐
│ Continuous   │ ──► MediaWiki API ──► │ Redis (prefixed)│
│ K8s job      │                       │ last_revid/user │
└──────────────┘                       └────────┬────────┘
                                                ▼
                                         WebSocket push (API pod)
```

---

## 5. Technology Stack

| Layer | Choice |
|-------|--------|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic |
| Database | MariaDB (ToolsDB prod; MariaDB container locally) |
| Cache | Redis 7 (shared Toolforge Redis prod) |
| Frontend | Vue 3, Vite, TypeScript, Pinia, Vue Router, Tailwind CSS |
| HTTP client | httpx (async MediaWiki API) |
| Prod deploy | Toolforge Build Service + `Procfile` |
| Dev deploy | Docker Compose |

---

## 6. Data Model

### Users

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | PK |
| wikimedia_id | int | From OAuth |
| username | string | Wikimedia username |
| wiki_url | string | Default `https://fa.wikipedia.org` |
| email | string? | From OAuth if available |
| role | enum | `user`, `admin` |
| status | enum | `pending_approval`, `active`, `suspended`, `rejected` |
| oauth_access_token | encrypted text | |
| oauth_refresh_token | encrypted text? | |
| approved_by | UUID? | FK → users |
| approved_at | datetime? | |
| created_at, last_login | datetime | |

**Bootstrap:** `INITIAL_ADMIN_USERNAME` env var auto-promotes matching OAuth user to `admin` + `active`.

### Bookmarks

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | PK |
| user_id | UUID | Creator (owner) |
| bookmark_type | enum | `article`, `user`, `edit` |
| wiki_url | string | Target wiki |
| target_id | string | Page ID, user ID, or rev ID |
| target_url | string | Canonical wiki URL |
| title | string | Display title |
| tags | JSON text | String array, e.g. `["vandal","new-editor"]` |
| created_at, updated_at | datetime | |

Bookmarks are **per-user** watchlist entries. Notes attach to the **target** (shared across tool users).

### Notes

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | PK |
| author_id | UUID | FK → users |
| target_type | enum | `article`, `user` |
| target_wiki_url | string | |
| target_id | string | Same key as bookmark target |
| content | text | Markdown |
| status | enum | `published`, `flagged`, `removed` |
| parent_note_id | UUID? | Phase 2 threading |
| created_at, updated_at | datetime | |

### Collections

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | PK |
| user_id | UUID | Owner |
| name | string | |
| description | string | |
| is_shared | bool | Visible to all active tool users |
| created_at, updated_at | datetime | |

Pivot table `collection_bookmarks` links collections to bookmarks.

### Audit logs

| Column | Type | Notes |
|--------|------|-------|
| id | UUID | PK |
| admin_id | UUID | FK → users |
| action | enum | `user_approved`, `user_rejected`, `user_suspended`, `user_reinstated`, `note_flagged`, `note_restored`, `note_removed` |
| target_type | string | e.g. `user`, `note` |
| target_id | string | Target entity ID |
| details | JSON text | Context (username, reason, etc.) |
| created_at | datetime | |

---

## 7. API

### Auth

```
POST /api/auth/oauth/start     → { authorization_url, state }
GET  /api/auth/oauth/callback  → session cookie, redirect to app
POST /api/auth/logout
GET  /api/auth/me              → current user + status
```

### Bookmarks

```
POST   /api/bookmarks              body: { bookmark_type, query, tags?, collection_ids? }
GET    /api/bookmarks?type=&collection_id=&tag=&q=
PATCH  /api/bookmarks/{id}         body: { tags?, collection_ids? }
DELETE /api/bookmarks/{id}
```

### Collections

```
GET    /api/collections
POST   /api/collections            body: { name, description?, is_shared? }
PUT    /api/collections/{id}       body: { name?, description?, is_shared? }
DELETE /api/collections/{id}
POST   /api/collections/{id}/bookmarks/{bookmark_id}
DELETE /api/collections/{id}/bookmarks/{bookmark_id}
```

### Notes

```
POST   /api/notes          body: { target_type, target_wiki_url, target_id, content, pii_attestation }
GET    /api/notes?target_type=&target_wiki_url=&target_id=
DELETE /api/notes/{id}      author or admin only
```

### Feed

```
GET  /api/feed/user-edits?refresh=false&source=user|article
WS   /api/feed/ws                    → live edit push (session cookie auth)
GET  /api/feed/diff?revid=&wiki_url=&parent_revid=
GET  /api/feed/diff?fromrev=&torev=  → legacy explicit compare
```

### Admin

```
GET  /api/admin/pending-users
GET  /api/admin/users?status=active|suspended
POST /api/admin/users/{id}/approve
POST /api/admin/users/{id}/reject      body: { reason }
POST /api/admin/users/{id}/suspend     body: { reason }
POST /api/admin/users/{id}/reinstate
GET  /api/admin/flagged-notes
POST /api/admin/notes/{id}/restore
POST /api/admin/notes/{id}/remove
GET  /api/admin/audit-logs?limit=50
```

### Settings (Phase 4)

```
GET   /api/settings              → { wiki_url, supported_wikis }
PATCH /api/settings              body: { wiki_url }
```

### Notes (Phase 3 additions)

```
POST /api/notes/{id}/flag
POST /api/notes   body: { ..., parent_note_id? }   # threaded replies
```

---

## 8. Authentication Flow

1. User clicks “Login with Wikimedia” → backend generates `state`, stores in prefixed Redis key, returns authorize URL.
2. User authorizes on Meta-Wiki → callback with `code` + `state`.
3. Backend exchanges code for tokens, fetches identity, upserts user.
4. New users → `status: pending_approval`. Matching `INITIAL_ADMIN_USERNAME` → `admin` + `active`.
5. Session stored in Redis (HTTP-only cookie).
6. Middleware checks `status == active` (or `admin`) for protected routes.

OAuth endpoints:

- Authorize: `https://meta.wikimedia.org/w/oauth2/authorize`
- Token: `https://meta.wikimedia.org/w/oauth2/access_token`

Register consumer: [Meta-Wiki OAuth registration](https://meta.wikimedia.org/wiki/Special:OAuthConsumerRegistration)

---

## 9. MediaWiki Integration

**User-Agent:** `Sentinel/0.1 (https://sentinel.toolforge.org; contact@example.org)`

| Operation | API |
|-----------|-----|
| User contributions | `action=query&list=usercontribs` |
| Diff | `action=compare&fromrev=&torev=` |
| Revision detail | `action=query&revids=&prop=revisions` |

**Rate limit:** ≤ 1 req/sec. On-demand refresh clears Redis cache; background poller batches in continuous job (or in-process when `FEED_POLLER_ENABLED=true`).

**Caching (Redis, prefixed):**

| Data | TTL |
|------|-----|
| User contribs | 5 min |
| Diffs | 24 h |
| User info | 1 h |

---

## 10. Security & WMCS Compliance

- HTTPS only (`*.toolforge.org` provides TLS)
- OAuth `state` CSRF validation
- Redis session cookies: `HttpOnly`, `Secure`, `SameSite=Lax`
- Encrypted OAuth tokens at rest (Fernet key via `toolforge envvars`)
- Per-IP and per-user rate limiting
- Input validation on note content
- PII: UI guidelines + checkbox attestation; no automated PII scanning; no storage of IP addresses in app DB unless required and disclosed
- WMCS Terms: tool for good-faith moderation; no scraping beyond API use

---

## 11. Design Decisions (resolved)

| Question | Decision |
|----------|----------|
| Hosting | Toolforge primary; Cloud VPS fallback |
| Database | MariaDB (ToolsDB); not PostgreSQL unless Trove approved |
| Threading | Flat notes only; threaded replies Phase 3+ |
| PII | Guidelines + checkbox attestation only |
| Edit filters | All / user / article toggle on dashboard |
| Notifications | In-app WebSocket only (no email/push) |
| Multi-wiki | User preference + per-bookmark wiki URL |
| Reputation | Binary user/admin roles |
| Export | Defer |
| Dark mode | Yes, Tailwind `dark:` |
| Frontend deploy | Build to static; served by FastAPI (one webservice) |

---

## 12. Roadmap

| Phase | Duration | Deliverables |
|-------|----------|--------------|
| **1 — MVP** | 4–6 wk | OAuth, admin approval, bookmarks, notes, feed ✅ |
| **2 — Monitoring** | 2–3 wk | Poller, WebSocket, collections, tags, diff preview ✅ |
| **3 — Admin** | 1–2 wk | Audit logs, suspension, note moderation ✅ |
| **4 — Polish** | ongoing | Settings, table view, EventStreams, multi-wiki UI |

---

## 13. Toolforge Deployment Checklist

1. Create tool account at [toolsadmin](https://toolsadmin.wikimedia.org/)
2. Create GitLab repo under `toolforge-repos/sentinel`
3. Register OAuth consumer with Toolforge callback URL
4. Set env vars: `toolforge envvars create WIKIMEDIA_OAUTH_CLIENT_ID ...` (etc.)
5. Create ToolsDB schema: `sql tools` → run migrations
6. Generate Redis key prefix: `openssl rand -base64 32` → `REDIS_KEY_PREFIX`
7. Build: `toolforge build start https://gitlab.wikimedia.org/toolforge-repos/sentinel.git`
8. Start: `toolforge webservice buildservice start --mount=none`
9. Verify: `https://sentinel.toolforge.org/health`

See `deploy/toolforge.md` for step-by-step instructions.

---

## Appendix: Environment Variables

```bash
# OAuth
WIKIMEDIA_OAUTH_CLIENT_ID=
WIKIMEDIA_OAUTH_CLIENT_SECRET=
WIKIMEDIA_OAUTH_REDIRECT_URI=https://sentinel.toolforge.org/api/auth/oauth/callback

# App
SECRET_KEY=
TOKEN_ENCRYPTION_KEY=          # Fernet key
INITIAL_ADMIN_USERNAME=
DEFAULT_WIKI_URL=https://fa.wikipedia.org
USER_AGENT=Sentinel/0.1 (https://sentinel.toolforge.org; contact@example.org)

# Infrastructure
DATABASE_URL=mysql+aiomysql://user:pass@tools.db.svc.wikimedia.cloud:3306/sXXXXX__sentinel
REDIS_URL=redis://redis.svc.tools.eqiad1.wikimedia.cloud:6379/0
REDIS_KEY_PREFIX=                # required on Toolforge shared Redis
FRONTEND_URL=https://sentinel.toolforge.org

# Phase 2 — poller (webservice: false; continuous job: true in job only)
FEED_POLLER_ENABLED=false
FEED_POLL_INTERVAL_SECONDS=60
```