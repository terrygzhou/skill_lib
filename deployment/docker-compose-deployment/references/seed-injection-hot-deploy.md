# Seed Injection + Hot Deploy Workflow

## Context
Session: June 9, 2026 — GloryEV Customer App project.

## The Workflow

### Problem: Docker build not updating container files
After modifying Python source files (routers, schemas), `docker compose build --no-cache` completed successfully but the container still ran the old code. BuildKit cache layers were not fully invalidated for specific `COPY . .` steps.

### Solution: `docker cp` hot-deploy

**For Python code changes:**
```bash
docker cp app/routers/customers.py mvp_output-api-1:/app/app/routers/customers.py
docker cp app/routers/auth.py mvp_output-api-1:/app/app/routers/auth.py
docker cp app/schemas/auth.py mvp_output-api-1:/app/app/schemas/auth.py
docker compose restart api
```

**For Jinja2 templates:**
```bash
docker cp app/templates/profile.html mvp_output-api-1:/app/app/templates/profile.html
# No restart needed — Jinja2 reloads templates on every request
```

**For static assets (CSS/JS):**
```bash
docker cp app/static/css/style.css mvp_output-api-1:/app/app/static/css/style.css
# No restart needed
```

**Verify deployment:**
```bash
docker exec mvp_output-api-1 grep -n 'PUT /me' /app/app/routers/customers.py
```

### Route shadowing issue
`PUT /api/v1/customers/me` was returning 422 because `PUT /{customer_id}` was defined first and captured `/me` as a customer_id parameter.

**Fix:** Reorder routes — define `PUT /me` BEFORE `PUT /{customer_id}`.

### Profile update pattern
Profile page calls two endpoints:
1. `PUT /api/v1/customers/me` — updates customer details (email, phone, address, postcode)
2. `PUT /api/v1/auth/me` — updates user account (password, email sync)

Both must be called from the frontend JS submit handler.

### Verification
After hot-deploy and restart:
```bash
docker compose logs api --tail=10  # clean startup
curl -s -w "%{http_code}" http://pop-os:8010/api/v1/health  # healthy
```

### When to use `docker compose build` vs `docker cp`
| Change type | Method | Restart needed? |
|---|---|---|
| Python code (routers, schemas, services) | `docker cp` + `docker compose restart api` | Yes |
| Jinja2 templates | `docker cp` | No (Jinja2 reloads on request) |
| Static assets (CSS, JS) | `docker cp` | No |
| Dependencies / Dockerfile | `docker compose build` | Yes |
| Batch of many files | `docker compose build` | Yes |

### Key takeaways
1. `docker cp` is the fastest path for individual file changes
2. Jinja2 templates and static assets don't need restart after `docker cp`
3. Python code requires `docker compose restart api` after `docker cp`
4. Literal routes (`/me`) must be defined before parameterized routes (`/{id}`) in FastAPI
5. `docker compose build --no-cache` may not invalidate all layers — fall back to `docker cp` for reliable deployment