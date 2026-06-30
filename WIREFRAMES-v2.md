# Sentinel — Frontend Wireframes v2

**Version:** 2.0  
**Last Updated:** June 30, 2026  
**Status:** Active specification (aligned with shipped Phases 1–2)  
**Target:** Web — desktop/tablet primary, mobile responsive  
**Language:** English + Persian (fa-IR), RTL — switch in Settings

---

## 1. Product context

**Sentinel** is a centralized monitoring and bookmarking tool for FaWiki patrollers, hosted on Wikimedia Toolforge. It complements RTRC (broad firehose) with **curated watchlists**, **shared notes**, and **collections**.

| Tool | Role |
|------|------|
| RTRC | Real-time recent-changes firehose |
| Native watchlist | Per-user, on-wiki |
| **Sentinel** | Curated bookmarks, collaborative notes, admin-gated access |

---

## 2. Route map

### Shipped (v2.0)

| Route | Screen | Auth |
|-------|--------|------|
| `/login` | Login | Public |
| `/pending` | Pending approval | Authenticated, `pending_approval` |
| `/` | **Unified dashboard** | Active users |
| `/admin` | Pending user approvals | Admin |

OAuth callback is **server-side**: `GET /api/auth/oauth/callback` → session cookie → redirect to app.

### Planned

| Route | Screen | Phase |
|-------|--------|-------|
| — | OAuth connecting spinner (optional SPA) | 3 |
| `/bookmarks/:id` or drawer | Bookmark detail (optional) | 3 |
| overlay | Diff preview modal | 3 |
| `/admin/flagged-notes` | Flagged notes queue | 3 |
| `/admin/logs` | Audit logs | 3 |
| `/admin/users` | User management | 3 |
| `/settings` | User preferences | 4 |
| `/collections` | Full collections management | 4 (only if sidebar insufficient) |

**Removed from v1:** separate `/dashboard`, `/dashboard/feed` tabs, `/search` page — merged into unified dashboard.

---

## 3. Design tokens

Implemented in `frontend/tailwind.config.js` and `frontend/src/style.css`.

| Token | Value | Usage |
|-------|-------|-------|
| `sentinel-blue` | `#2180CD` | Primary CTA, links, focus rings |
| `sentinel-teal` | `#208C88` | Success, approve |
| `sentinel-red` | `#C01547` | Error, delete, reject |
| `sentinel-orange` | `#A84B2F` | Warning, pending |
| `sentinel-text` | `#134252` | Primary text (light mode) |
| `sentinel-muted` | `#627C7F` | Secondary text |
| `sentinel-bg` | `#FCFCF9` | Page background |
| `sentinel-border` | `#D4D8D9` | Borders, dividers |
| `wiki-dark` | `#202122` | Dark mode page background |

### Typography

- **Font:** system-ui, Segoe UI, Roboto
- **H1:** 28px / 600 — page titles
- **H2:** 22px / 600 — section headers
- **Body:** 14px / 400
- **Small:** 12px — metadata, badges

### Spacing

- Base unit: **8px**
- Card padding: 16px
- Section gap: 24px
- Max content width: **1280px** (`max-w-7xl`)

### Components (CSS classes)

| Class | Purpose |
|-------|---------|
| `.card` | Section container |
| `.card-header` / `.card-body` | Section structure |
| `.btn-primary` | Primary action |
| `.btn-secondary` | Secondary action |
| `.btn-success` | Approve, add |
| `.btn-danger` | Delete, reject |
| `.btn-ghost` | Tertiary / icon actions |
| `.input` | Text fields |
| `.badge-user` / `.badge-article` | Bookmark/feed type |
| `.badge-live` / `.badge-offline` | WebSocket status |
| `.list-item` | Bookmark/feed row |
| `.skeleton` | Loading placeholder |

---

## 4. Screen specifications

### 4.1 Login — `/login` ✅

```
┌─────────────────────────────────────┐
│  [S] Sentinel (brand header)        │
│  Shared monitoring for FaWiki       │
│                                     │
│  ✓ Watch users & articles           │
│  ✓ Live feed + shared notes         │
│  ✓ Collections and tags             │
│                                     │
│  [ Log in with Wikimedia ]          │
│                                     │
│  Access limited to approved patrollers│
└─────────────────────────────────────┘
```

- Single CTA → Wikimedia OAuth
- Error message inline below button
- Footer links (Privacy, GitHub): **Phase 4**

---

### 4.2 Pending approval — `/pending` ✅

```
┌─────────────────────────────────────┐
│  ✓ Account connected                │
│  Welcome, {username}!               │
│                                     │
│  Pending moderator approval.        │
│  Usually within 24 hours.           │
│                                     │
│  [ Check status ]  [ Log out ]      │
│                                     │
│  Auto-checks every 30 seconds       │
└─────────────────────────────────────┘
```

- Show Wikimedia username from `/api/auth/me`
- Manual refresh + auto-poll every 30s
- On `active` → redirect to `/` with toast
- On `rejected` → redirect to `/login` with error

---

### 4.3 Unified dashboard — `/` ✅ (primary screen)

**Purpose:** Patrol desk — filter bookmarks (left), manage targets (center), monitor edits (right).

```
┌──────────────────────────────────────────────────────────────────────────┐
│ HEADER: [S] Sentinel   Dashboard | Admin   [● Live] user  [logout]      │
├──────────────┬─────────────────────────────────────┬───────────────────────┤
│ SIDEBAR      │ BOOKMARKS                           │ ACTIVITY FEED         │
│ 260px sticky │                                     │ 360px sticky          │
│              │                                     │                       │
│ Collections  │ [Search bookmarks…]  [+ Add bookmark]│ Recent edits  [↻]    │
│ ───────────  │                                     │                       │
│ ● All (12)   │ Stats: 12 bookmarks · 3 collections │ ┌─ User · 3m ago ─┐  │
│   New (4)    │                                     │ │ user · page     │  │
│   Disputes   │ ┌─ [user] Ahmed_123 ─── [Notes][Del]│ │ +120B  diff →   │  │
│              │ │  tags: spam  [collection chips]   │ └─────────────────┘  │
│ Tags         │ └───────────────────────────────────│                       │
│ ───────────  │ ┌─ [article] Foo ────── [Notes][Del]│ (empty state if none) │
│ #spam (3)    │ └───────────────────────────────────│                       │
│ #vandal (2)  │                                     │                       │
│              │ (expandable add-bookmark form)      │                       │
└──────────────┴─────────────────────────────────────┴───────────────────────┘
```

#### Left sidebar — filters

| Section | Behavior |
|---------|----------|
| **Collections** | Click to filter bookmarks by collection; "All" clears filter |
| **Tags** | Click `#tag` to filter; counts from all user bookmarks |
| **+ New collection** | Collapsible inline form |

#### Center — bookmarks

| Element | Behavior |
|---------|----------|
| Search | Debounced title search (API `?q=`) |
| Add bookmark | Collapsible form; single **query** field resolves via MW API |
| Bookmark card | Type badge, title → wiki, tags, collection chips |
| Notes | Expand inline (not separate page) |
| Tags | Inline edit |
| Delete | Two-step confirm |

**Not in v2:** table view, pagination, bulk select, edit bookmark type.

#### Right — activity feed

| Element | Behavior |
|---------|----------|
| Live indicator | WebSocket connected / offline |
| New edits badge | Count from WS; click refreshes |
| Feed card | Source badge (User/Article), relative time, summary, byte change |
| View diff | Opens Wikipedia diff (external) |
| New highlight | Ring on WS-pushed edits |

**Phase 3:** in-app diff modal via `GET /api/feed/diff`.

---

### 4.4 Admin — `/admin` ✅

Single-page queue (not a multi-section hub until Phase 3).

```
┌──────────────────────────────────────────────────────────┐
│ Admin panel                                              │
│ Review new user registrations                            │
│                                                          │
│ ┌─ username ────────────────────── Registered 2h ago ─┐ │
│ │                        [ Approve ]  [ Reject ]        │ │
│ │  (reject expands inline reason field)                 │ │
│ └───────────────────────────────────────────────────────┘ │
│                                                          │
│ Empty: "All caught up"                                   │
└──────────────────────────────────────────────────────────┘
```

**Phase 3:** admin hub with stats, `/admin/flagged-notes`, `/admin/logs`, `/admin/users`.

---

## 5. Bookmark creation (inline panel, not modal)

v2 uses a **collapsible inline form** on the dashboard (modal optional for mobile in Phase 4).

| Field | Required | Notes |
|-------|----------|-------|
| Type | Yes | `user` or `article` |
| Query | Yes | Username, title, or numeric ID — resolved server-side |
| Tags | No | Comma-separated |
| Collections | No | Checkbox list of owned collections |

**Removed from v1:** separate URL field, edit bookmark type, initial notes in create form.

---

## 6. Notes (inline expand)

Flat shared notes on bookmark targets. No threading in v2.

```
┌─ Shared notes ─────────────────────────────┐
│ author · 2h ago                            │
│ "Monitor uploads — no sources on PDFs"     │
│                                            │
│ [textarea]                                 │
│ ☐ No personal information (required)       │
│ [ Add note ]                               │
└────────────────────────────────────────────┘
```

**Phase 3:** threading, flag, reply, markdown, drafts.

---

## 7. Interaction patterns

| Pattern | v2 behavior |
|---------|-------------|
| **Toasts** | Bottom-right; success / error / info; auto-dismiss |
| **Delete** | Click → Confirm → action |
| **Loading** | Skeleton placeholders in lists |
| **Empty states** | Icon + message + CTA button |
| **Live updates** | WebSocket prepends edits; badge count |
| **Refresh** | Manual feed refresh clears "new" highlights |
| **Modals** | Deferred; ESC/backdrop close when added in Phase 3 |

---

## 8. Responsive breakpoints

| Breakpoint | Layout |
|------------|--------|
| `< 1024px` | Single column: sidebar → bookmarks → feed |
| `≥ 1024px` | 3-column patrol desk |
| `< 640px` | Full-width buttons; sidebar sections stack |

---

## 9. Implementation map

| Wireframe element | Source file |
|-------------------|-------------|
| App shell | `frontend/src/App.vue` |
| Dashboard | `frontend/src/views/DashboardView.vue` |
| Sidebar filters | `frontend/src/components/DashboardSidebar.vue` |
| Feed cards | `frontend/src/components/FeedEditCard.vue` |
| Notes | `frontend/src/components/BookmarkNotes.vue` |
| Toasts | `frontend/src/stores/toast.ts`, `ToastContainer.vue` |
| WebSocket feed | `frontend/src/stores/feed.ts` |
| Design tokens | `tailwind.config.js`, `style.css` |

---

## 10. Phase backlog (wireframe → code)

| Priority | Feature | Phase |
|----------|---------|-------|
| 1 | Tag filter sidebar | **v2.0** ✅ |
| 2 | Pending page refresh + poll | **v2.0** ✅ |
| 3 | Design token alignment | **v2.0** ✅ |
| 4 | Diff preview modal | **v2.1** ✅ |
| 5 | Bookmark detail drawer | **v2.2** ✅ |
| 6 | Admin hub + flagged notes | 3 ✅ |
| 7 | Table view toggle | 4 ✅ |
| 8 | Settings page | 4 ✅ |
| 9 | i18n (fa-IR) | 4 ✅ |
| 10 | Create bookmark modal (mobile) | 4 |

---

## 11. Navigation flow

```
Login
  ├─ OAuth OK + pending  → /pending ──(approved)──→ /
  ├─ OAuth OK + active   → /
  └─ OAuth error         → /login

/ (dashboard)
  ├─ Sidebar: filter by collection or tag
  ├─ Center: manage bookmarks, notes, tags
  ├─ Right: live edit feed
  └─ + Add bookmark (inline form)

/admin (admin only)
  └─ Approve / reject pending users
```

---

*End of Wireframes v2 — supersedes v1 "Wikipedia Monitoring Tool" document.*