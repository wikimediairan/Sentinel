## Summary

<!-- What does this MR change and why? Link the Phabricator task: T… -->

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] UI / UX polish
- [ ] i18n / translation
- [ ] Database migration
- [ ] Toolforge / deployment
- [ ] Documentation
- [ ] Tests

## Changes

<!-- Bullet list of notable changes -->

-

## Screenshots / recordings

<!-- For UI changes — light mode, dark mode, and RTL if layout is affected. -->

## Checklist

- [ ] Branch is up to date with `main`
- [ ] Backend tests pass (`cd backend && pytest`)
- [ ] New/changed API behaviour has pytest coverage (if applicable)
- [ ] UI strings added to `frontend/src/i18n/locales/en.ts` **and** `fa.ts` (if applicable)
- [ ] Codex components and tokens used — no ad-hoc CSS frameworks (if UI)
- [ ] RTL layout checked for Persian locale (if UI)
- [ ] Alembic migration added for schema changes (if applicable)
- [ ] `npm run build:frontend` run and `backend/app/static/` committed (if frontend changed)
- [ ] [CHANGELOG.md](CHANGELOG.md) updated under `[Unreleased]` (if user-visible)
- [ ] No secrets, `.env`, or `.npmrc` committed

## Deployment notes

<!-- For maintainers after merge. Leave "None" if standard deploy suffices. -->

- [ ] Requires `toolforge webservice buildservice restart` only
- [ ] Requires one-off migration job
- [ ] Requires env var changes (`toolforge envvars create …`)
- [ ] None

## How to test

<!-- Steps for reviewers to verify the change locally or on Toolforge -->

1.
2.