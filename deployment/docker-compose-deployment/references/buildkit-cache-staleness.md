# BuildKit Cache Staleness — COPY . . Pitfall

## Symptom
`docker compose build --no-cache api` completes successfully, but the container still runs old code. `docker exec <container> grep` shows the previous file version.

## Root Cause
BuildKit caches `COPY . .` instructions at the layer level. Even with `--no-cache`, intermediate layers for directory copies can persist because Docker's cache is keyed on the full directory hash. When only a few files changed, Docker may serve the cached copy layer instead of re-copied files.

## Fix — `docker cp` hot-deploy
```bash
# Python code — requires restart
docker cp app/routers/customers.py mvp_output-api-1:/app/app/routers/customers.py
docker compose restart api

# Jinja2 templates — NO restart needed
docker cp app/templates/profile.html mvp_output-api-1:/app/app/templates/profile.html

# Static JS/CSS — NO restart needed
docker cp app/static/js/main.js mvp_output-api-1:/app/app/static/js/main.js
```

## Verification
```bash
# Confirm the new code is in the container
docker exec mvp_output-api-1 grep -n 'expected_keyword' /app/app/path/to/file.py
```
When `grep` returns a match, the hot-deploy succeeded.

## When to use `docker compose build`
Reserve `docker compose build` for:
1. **Dependency changes** — `requirements.txt` modifications, new pip packages
2. **New files** — files that don't exist in the image yet
3. **Dockerfile edits** — base image changes, new COPY directives
4. **Batch updates** — when `docker cp` for every file is impractical

## Rule
For incremental code changes (router edits, template updates, JS/CSS modifications), **always prefer `docker cp`**. It's instant, reliable, and avoids BuildKit caching issues. `docker compose build` is a slow, cache-prone fallback for structural changes.

## Session Context
Discovered during profile update feature (June 9, 2026). `docker compose build --no-cache` ran twice but the container still had old Python code. `docker cp` resolved it immediately.