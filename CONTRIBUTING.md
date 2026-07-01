# Contributing to Sentinel

Thank you for helping improve Sentinel — a centralized monitoring and bookmarking tool for Wikipedia patrollers, built for [Toolforge](https://wikitech.wikimedia.org/wiki/Portal:Toolforge).

## Before you start

- Read the [README](README.md) for a feature overview and local setup.
- See [DESIGN.md](DESIGN.md) for architecture, hosting constraints, and phased scope.
- Deployment notes for maintainers live in [deploy/toolforge.md](deploy/toolforge.md).
- The project is licensed under **GNU GPL v3 or later**. Contributions you submit must be compatible with that license.

## Code of conduct

Follow the [Wikimedia Universal Code of Conduct](https://meta.wikimedia.org/wiki/Universal_Code_of_Conduct) in issues, merge requests, and on-wiki discussion.

## Ways to contribute

- **Bug reports & feature requests** — file a task on [Phabricator](https://phabricator.wikimedia.org/) (include steps to reproduce, expected vs actual behaviour, and browser/environment for UI bugs).
- **Code** — open a merge request on [Wikimedia GitLab](https://gitlab.wikimedia.org/toolforge-repos/sentinel); the default MR template is pre-filled when you create one.
- **Translations** — English source in `en.json`; other languages via [translatewiki.net](https://translatewiki.net/) after onboarding.

## Development setup

### Prerequisites

- Python 3.12+
- Node.js 22+ and npm
- Docker (recommended) for MariaDB and Redis

### Quick start

```bash
git clone https://gitlab.wikimedia.org/toolforge-repos/sentinel.git
cd sentinel

cp .env.example .env
# Set INITIAL_ADMIN_USERNAME to your Wikimedia username for local bootstrap

docker compose up -d db redis
docker compose up backend   # migrations + API on :8000

# Separate terminal
cd frontend && npm install && npm run dev
```

Open http://localhost:5173 — the Vite dev server proxies `/api` to the backend.

### Without Docker

Run MariaDB and Redis locally, then:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Running tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

CI runs the same suite on every push (see `.gitlab-ci.yml`).

Frontend tests are not yet set up; manual smoke-testing of changed views is appreciated.

## Making changes

### Backend (FastAPI)

- Code lives under `backend/app/`.
- Use SQLAlchemy models and Alembic for schema changes — add a new revision under `backend/alembic/versions/`, never edit applied migrations.
- Run `alembic upgrade head` locally before testing.
- Respect MediaWiki API rate limits (≤ 1 request/second) in poller and feed code.
- Prefix all Redis keys with `REDIS_KEY_PREFIX` — the shared Toolforge Redis is multi-tenant.

### Frontend (Vue 3)

- Code lives under `frontend/src/`.
- Use [Wikimedia Codex](https://doc.wikimedia.org/codex/latest/) components and tokens — avoid ad-hoc CSS frameworks.
- Layout helpers belong in `frontend/src/assets/sentinel.css`.
- **Every user-facing string** must be added to `frontend/src/i18n/locales/en.json` with documentation in `qqq.json`.
- Use MediaWiki message syntax (`$1`, `{{PLURAL:$1|…}}`) — formatted via banana-i18n.
- RTL locales (e.g. Persian) set `dir="rtl"` automatically; check both directions when changing layout.
- Do not edit non-English JSON files by hand after translatewiki onboarding — merge bot MRs instead.

### Database migrations

```bash
cd backend
alembic revision -m "describe change"   # create
alembic upgrade head                    # apply
```

On Toolforge, migrations also run on webservice start (`Procfile`). For a one-off run:

```bash
toolforge jobs run --wait --image tool-sentinel/tool-sentinel:latest --command migrate migrate
```

### Production frontend build

Toolforge does not reliably build the Vue app at deploy time. Commit compiled assets before pushing:

```bash
npm run build:frontend   # output → backend/app/static/
git add backend/app/static
```

Or use `bash bin/build-frontend`.

## Merge request guidelines

Use the template at `.gitlab/merge_request_templates/Default.md` (GitLab fills it in automatically). Link the Phabricator task in the summary.

1. **Branch** from `main` with a short descriptive name (`fix/login-spacing`, `feat/tag-filter`).
2. **Scope** — one logical change per MR when possible.
3. **Tests** — add or update pytest coverage for backend behaviour changes.
4. **i18n** — update `en.json` and `qqq.json`; run `node scripts/i18n-check.mjs`.
5. **Changelog** — add a bullet under `[Unreleased]` in [CHANGELOG.md](CHANGELOG.md) for user-visible changes.
6. **Description** — explain what changed and why; link related Phabricator/GitLab issues if any.

Maintainers will review for correctness, WMCS constraints (OAuth scope, Redis prefixing, API rate limits), and Codex consistency.

## OAuth and secrets

Never commit secrets, `.env`, or `.npmrc`.

For local OAuth testing, register a development consumer at [Meta-Wiki](https://meta.wikimedia.org/wiki/Special:OAuthConsumerRegistration) with redirect URI `http://localhost:8000/api/auth/oauth/callback` and grant `mwoauth-authonly`.

Production secrets are set via `toolforge envvars` (see `deploy/toolforge.md`).

## Toolforge maintainers

After merging to `main`:

```bash
become sentinel
toolforge build start https://gitlab.wikimedia.org/toolforge-repos/sentinel.git
toolforge build show    # wait for Succeeded
toolforge webservice buildservice restart
```

Verify:

```bash
curl -s https://sentinel.toolforge.org/health
```

## Questions

- On-wiki: [User:Arian on Meta-Wiki](https://meta.wikimedia.org/wiki/User:Arian)
- Source: [GitLab repository](https://gitlab.wikimedia.org/toolforge-repos/sentinel)