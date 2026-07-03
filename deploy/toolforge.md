# Deploying Sentinel on Toolforge

## Prerequisites

1. [Wikimedia developer account](https://wikitech.wikimedia.org/wiki/Help:Create_a_Wikimedia_developer_account)
2. Tool account created at [toolsadmin.wikimedia.org](https://toolsadmin.wikimedia.org/)
3. GitLab repo: `https://gitlab.wikimedia.org/toolforge-repos/sentinel`
4. OAuth consumer registered at [Meta-Wiki](https://meta.wikimedia.org/wiki/Special:OAuthConsumerRegistration)
   - Redirect URL: `https://sentinel.toolforge.org/api/auth/oauth/callback`
   - Grant: `mwoauth-authonly`

## 1. Configure secrets

```bash
ssh login.toolforge.org
become sentinel

toolforge envvars create WIKIMEDIA_OAUTH_CLIENT_ID "..."
toolforge envvars create WIKIMEDIA_OAUTH_CLIENT_SECRET "..."
toolforge envvars create SECRET_KEY "$(openssl rand -hex 32)"
toolforge envvars create TOKEN_ENCRYPTION_KEY "$(python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
toolforge envvars create INITIAL_ADMIN_USERNAME "YourWikiUsername"
toolforge envvars create REDIS_KEY_PREFIX "$(openssl rand -base64 32)"
toolforge envvars create USER_AGENT "Sentinel/0.1 (https://sentinel.toolforge.org; your@email.org)"
toolforge envvars create FRONTEND_URL "https://sentinel.toolforge.org"
toolforge envvars create WIKIMEDIA_OAUTH_REDIRECT_URI "https://sentinel.toolforge.org/api/auth/oauth/callback"
toolforge envvars create DEFAULT_WIKI_URL "https://fa.wikipedia.org"
```

`DATABASE_URL` is set automatically for ToolsDB via `TOOL_TOOLSDB_*` env vars in some contexts; for explicit config:

```
mysql+aiomysql://sXXXXX:PASSWORD@tools.db.svc.wikimedia.cloud:3306/sXXXXX__sentinel
```

Create the database:

```bash
sql tools
CREATE DATABASE sXXXXX__sentinel CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Set Redis (shared instance):

```
REDIS_URL=redis://redis.svc.tools.eqiad1.wikimedia.cloud:6379/0
```

**Important:** Always prefix Redis keys (`REDIS_KEY_PREFIX`) — the shared Redis has no access control.

## 2. Build and commit the frontend

Toolforge's build service does **not** reliably run `npm run build` for this repo
(only the Node binary is installed; `heroku-postbuild` is skipped). Commit the
compiled SPA instead:

```bash
# From repo root, before every deploy that changes the frontend:
npm run build:frontend
# or: bash bin/build-frontend

git add backend/app/static package-lock.json
git commit -m "Build frontend for deployment"
git push
```

The Vite output lands in `backend/app/static/` and FastAPI serves it in production.

Verify after deploy:

```bash
curl -s https://sentinel.toolforge.org/health
# expect: "frontend": "built"
```

## 3. Build and start webservice

```bash
become sentinel
toolforge build start https://gitlab.wikimedia.org/toolforge-repos/sentinel.git
toolforge build show    # wait for Succeeded

toolforge webservice buildservice start --mount=none
```

Visit: `https://sentinel.toolforge.org/health`

Migrations run automatically when the webservice starts (`alembic upgrade head` in the
`web` Procfile entry). After the first successful deploy you should see tables in ToolsDB.

To run migrations without restarting the webservice (e.g. after a schema-only change):

```bash
become sentinel
toolforge build show   # note the image tag, e.g. tool-sentinel/tool-sentinel:abc123

toolforge jobs run --wait \
  --image tool-sentinel/tool-sentinel:latest \
  --command migrate \
  migrate
```

Or invoke Alembic directly:

```bash
toolforge jobs run --wait \
  --image tool-sentinel/tool-sentinel:latest \
  --command "sh -c 'cd backend && alembic upgrade head'" \
  migrate
```

Verify tables exist:

```bash
sql tools
USE sXXXXX__sentinel;
SHOW TABLES;
```

## 4. Verify OAuth flow

1. Open `https://sentinel.toolforge.org`
2. Click login → Meta-Wiki OAuth
3. First admin user (`INITIAL_ADMIN_USERNAME`) should land on dashboard
4. Other users should see pending-approval screen
5. Admin approves users at `/admin`

## Continuous job (Phase 2 — live feed poller)

The webservice and the poller must not both poll MediaWiki in production. Disable the in-process poller on the webservice:

```bash
toolforge envvars create FEED_POLLER_ENABLED "false"
toolforge envvars create FEED_POLL_INTERVAL_SECONDS "60"
```

Then start a continuous job (from the backend directory in the built image):

```bash
toolforge jobs run \
  --image <your-built-image> \
  --command "cd backend && python -m app.services.poller" \
  --continuous \
  --emails onfailure \
  edit-poller
```

The poller writes new edits to Redis; connected dashboard clients receive them over WebSocket (`/api/feed/ws`).

## Troubleshooting

| Issue | Fix |
|-------|-----|
| OAuth redirect mismatch | Ensure Meta-Wiki consumer URL matches `WIKIMEDIA_OAUTH_REDIRECT_URI` exactly |
| 502 on startup | Check `toolforge webservice logs`; verify `Procfile` and `requirements.txt` at repo root |
| `/` returns 404, `/health` OK | Frontend not built — check `/health` for `"frontend": "missing"`; rebuild after pushing `project.toml` + root `package.json` |
| `Table '…users' doesn't exist` on login | Migrations not applied — redeploy (auto-migrate on start) or run `toolforge jobs run --command migrate` |
| DB connection failed | Confirm ToolsDB database exists; check `DATABASE_URL` credentials |
| 500 after idle / `TCPTransport closed` | ToolsDB drops idle connections; ensure latest deploy (pool recycle 180s). Optional: `toolforge envvars create DB_POOL_RECYCLE_SECONDS "120"` |
| Redis key collisions | Verify `REDIS_KEY_PREFIX` is set and unique |
| API rate limits | Poller must sleep ≥1s between MediaWiki requests |

## Cloud VPS fallback

If Toolforge limits are insufficient (e.g. dedicated PostgreSQL without ToolsDB), request a [Cloud VPS project](https://wikitech.wikimedia.org/wiki/Help:Cloud_VPS_project) and self-host MariaDB/Redis on instances. See `DESIGN.md` § Hosting.