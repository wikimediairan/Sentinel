# Changelog

All notable changes to Sentinel are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- README reframed for all Wikimedia projects and languages; phase sections consolidated into feature groups

## [0.2.1] - 2026-07-03

Stability fixes for Toolforge and local development.

### Changed

- README documents AI-assisted development with human review

### Fixed

- EventStreams listener logs expected server disconnects at info level instead of error tracebacks
- Background tasks (EventStreams, feed poller) shut down promptly on uvicorn `--reload` instead of hanging on "Waiting for background tasks to complete"
- ToolsDB stale connection 500s after idle tabs — shorten pool recycle to 180s and invalidate dead aiomysql transports

## [0.2.0] - 2026-07-01

translatewiki.net integration and JSON-based i18n.

### Added

- translatewiki.net compatibility: JSON locale files (`en.json`, `qqq.json`, `fa.json`)
- banana-i18n for MediaWiki message syntax (`$1`, `{{PLURAL}}`)
- `scripts/i18n-check.mjs` CI validation for en/qqq parity
- Alembic migration `005` — widen `users.locale` to 16 characters

### Changed

- Locale source moved from TypeScript (`en.ts`/`fa.ts`) to JSON for translatewiki export
- Settings language list driven by available locale files
- Backend accepts any BCP 47-style locale code (not only `en`/`fa`)
- Footer refactored for translatewiki-friendly strings (no `i18n-t` slots)
- Codex i18n bridge uses `translate()` for banana message formatting

### Fixed

- banana-i18n message key detection for vue-i18n fallback
- Settings store `locale` sync after save
- Locale codes longer than 8 characters (e.g. `be-tarask`) no longer fail on DB save

## [0.1.0] - 2026-06-30

First public release for [Toolforge](https://wikitech.wikimedia.org/wiki/Portal:Toolforge).

### Added

#### Core (Phase 1)

- Wikimedia OAuth 2.0 login (`mwoauth-authonly`) with admin approval gate
- Bookmark articles and users; dashboard with bookmark list and edit feed
- Shared notes on bookmark targets
- Admin panel for pending user approvals
- Dark mode UI
- FastAPI backend with Vue 3 SPA served from the same webservice

#### Monitoring (Phase 2)

- Collections — private and shared bookmark groups
- Tags — label bookmarks; filter by tag in the sidebar
- Bookmark drawer — notes, activity, and manage tabs
- Live edit feed over WebSocket (`/api/feed/ws`)
- Feed filters — bookmarked users, articles, or both
- Diff preview modal (MediaWiki compare API, Redis-cached)
- Background feed poller (`app.services.poller`) for Toolforge continuous jobs

#### Admin & moderation (Phase 3)

- Admin hub — user suspend/reinstate, flagged notes queue, audit log
- Note flagging and threaded replies
- Edit bookmarks — bookmark a specific wiki revision by ID

#### Polish & i18n (Phase 4)

- Settings page — default wiki preference for new bookmarks
- Multi-wiki support — per-bookmark `wiki_url` and wiki picker
- Table view toggle for bookmark list
- Optional EventStreams listener (`EVENTSTREAMS_ENABLED`)
- English and Persian (fa) locales with RTL support
- Wikimedia Codex design system integration

#### Tooling, deployment & polish

- Docker Compose local stack (MariaDB, Redis, backend, frontend dev server)
- Alembic migrations (`001`–`004`)
- GitLab CI — backend pytest, frontend build artifact
- Toolforge deploy guide (`deploy/toolforge.md`)
- `bin/build-frontend` and `bin/migrate` helper scripts
- Automatic database migrations on webservice startup
- Site footer with attribution, source, Toolforge, and license links
- Shared logo on login page and app header
- 31 backend pytest tests

### Changed

- Login page spacing between feature list and OAuth button

### Fixed

- Toolforge frontend delivery by committing built static assets to the repository
- OAuth login 500 when database tables were missing (migrations not applied)

[Unreleased]: https://gitlab.wikimedia.org/toolforge-repos/sentinel/-/compare/v0.2.1...main
[0.2.1]: https://gitlab.wikimedia.org/toolforge-repos/sentinel/-/compare/v0.2.0...v0.2.1
[0.2.0]: https://gitlab.wikimedia.org/toolforge-repos/sentinel/-/compare/v0.1.0...v0.2.0
[0.1.0]: https://gitlab.wikimedia.org/toolforge-repos/sentinel/-/tags/v0.1.0