# Admin Sub-App Pattern

Creating a separate admin app within an existing FastAPI + Jinja2 SSR project.

## Architecture

Admin functionality lives in `app/admin/` as a **separate FastAPI application** on a **separate port** (8020). It shares the same database, Redis, and Docker network with the customer app but has its own:
- FastAPI app instance (`admin/main.py`)
- Dockerfile (`Dockerfile.admin`)
- Docker Compose service (`admin-api`)
- Router set, templates, and schemas
- Authentication flow (admin login → **server session**)

## Directory Structure

```
app/admin/
├── __init__.py
├── main.py              # FastAPI app on port 8020
├── dependencies.py      # admin_required(), get_current_admin_id()
├── routers/
│   ├── auth.py          # POST /login, /logout, GET /me
│   ├── customers.py     # GET /customers, /customers/{id}
│   ├── vehicles.py      # GET /vehicles, /vehicle-units, PUT /{id}/status
│   ├── dashboard.py     # GET /dashboard
│   └── ...              # orders, bookings, payments, care_cases, service_records
├── services/
│   ├── admin_auth_service.py
│   ├── admin_customer_service.py
│   ├── admin_vehicle_service.py
│   ├── admin_dashboard_service.py
│   └── ...
├── schemas/
│   ├── admin_auth.py
│   ├── admin_customer.py
│   ├── admin_vehicle.py
│   └── ...
├── templates/
│   ├── base.html        # Admin layout (sidebar nav, Bootstrap 5)
│   ├── login.html
│   ├── dashboard.html
│   └── ...
└── utils/
    ├── struct_logger.py # structlog config
    ├── admin_log_filter.py  # PII redaction
    └── admin_paginator.py   # pagination
```

## Docker Setup

### Dockerfile.admin
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8020
CMD ["uvicorn", "app.admin.main:app", "--host", "0.0.0.0", "--port", "8020"]
```

### docker-compose service
```yaml
admin-api:
  build:
    context: .
    dockerfile: Dockerfile.admin
  ports:
    - "8020:8020"
  depends_on:
    postgres:
      condition: service_healthy
    redis:
      condition: service_healthy
  environment:
    - DATABASE_URL=postgresql+asyncpg://gloryev:password@postgres:5432/gloryev_uat
    - REDIS_URL=redis://redis:6379/0
    - SECRET_KEY=${SECRET_KEY}
```

## Authentication — Server Sessions (NOT JWT)

**Use server sessions, not JWT, for web UI admin pages.** JWT tokens require manual `Authorization` header injection on every page load, and `window.location.href` redirects don't carry custom headers. Server sessions use cookies that browsers automatically include in all requests.

### Session middleware (in `admin/main.py`)
```python
from starlette.middleware.sessions import SessionMiddleware
from fastapi import FastAPI

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)
```

### Auth guard for page routes
```python
from fastapi import Request
from fastapi.responses import RedirectResponse

def require_auth(request: Request):
    """Check if user is authenticated via session. Redirect to login if not."""
    if not request.session.get("admin_user_id"):
        return RedirectResponse(url="/", status_code=303)
    return request.session.get("admin_email", "Admin")
```

### Page routes — use the guard, skip `Depends(get_current_admin_id)`
```python
@app.get("/")
async def page_login(request: Request):
    if request.session.get("admin_user_id"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return template_response("login.html")

@app.get("/dashboard")
async def page_dashboard(request: Request):
    guard = require_auth(request)
    if isinstance(guard, RedirectResponse):
        return guard
    return template_response("dashboard.html", {"username": guard})

@app.get("/logout")
async def page_logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)
```

### Auth router — Login endpoint (writes session)
```python
@app.post("/api/admin/auth/login")
async def login(request: Request, body: LoginRequest):
    user = await AuthService.verify_user(body.email, body.password)
    if not user or user.role != "admin":
        raise HTTPException(status_code=401, detail="Invalid credentials")
    request.session["admin_user_id"] = str(user.id)
    request.session["admin_email"] = user.email
    return {"access_token": "...", "refresh_token": "...", "token_type": "bearer", "expires_in": 2700}
```

**Why sessions over JWT for web UI:**
- JWT tokens require manual `Authorization` header injection on every page load
- Page redirects (`window.location.href`) don't carry custom headers
- Server sessions use cookies that browsers automatically include in all requests
- `request.session` survives across all page routes without extra work

## Nginx Reverse Proxy (CRITICAL — 3 pieces required)

Proxy the admin app under `/admin` prefix on port 80. Requires **three changes** that must work together: nginx config, environment variable, and template context.

### 1. Nginx config (`nginx.conf`)

```nginx
upstream gloryev-admin {
    server admin-api:8020;
}

server {
    # ... existing config ...

    # Bare /admin → 301 to /admin/ (regex requires trailing /)
    location = /admin {
        return 301 /admin/;
    }

    # Admin app — strip /admin/ prefix, rewrite redirects back
    location /admin/ {
        rewrite ^/admin(/.*)$ $1 break;
        proxy_pass http://gloryev-admin;
        proxy_redirect / /admin/;        # ← CRITICAL: rewrites app redirects with /admin prefix
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Admin static assets
    location /admin/static/ {
        rewrite ^/admin(/.*)$ $1 break;
        proxy_pass http://gloryev-admin;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

**Why `proxy_redirect / /admin/;` is mandatory:** The admin app generates absolute redirects (`RedirectResponse(url="/dashboard")`). Without `proxy_redirect`, the browser receives `/dashboard` which hits the **customer app**, not the admin app. This directive rewrites the redirect to `/admin/dashboard` before sending it to the browser.

**Why `location = /admin` is mandatory:** The regex `^/admin(/.*)$` requires a `/` after `/admin`. A request for bare `/admin` falls through to the catch-all location (customer app) and returns 404. The `=` exact match intercepts and issues `301 /admin/`.

**Do NOT set `root_path="/admin"` on the FastAPI app** — it conflicts with `proxy_redirect` and causes double-prefixing (`/admin/admin/dashboard`). Use `proxy_redirect` alone.

### 2. Environment variable (`.env.uat`)

```bash
ADMIN_ROOT_PATH=/admin
```

For direct access on port 8020, set `ADMIN_ROOT_PATH=` (empty).

### 3. Template context (`admin/main.py`)

```python
import os

ADMIN_ROOT_PATH = os.environ.get("ADMIN_ROOT_PATH", "")

def template_response(name: str, context: dict | None = None):
    ctx = context or {}
    ctx["base_path"] = ADMIN_ROOT_PATH       # ← pass to every template
    tmpl = jinja2_env.get_template(name)
    return HTMLResponse(tmpl.render(**ctx))
```

### 4. Template links — always use `{{ base_path }}`

**Navigation links (in `admin/base.html`):**
```html
<a href="{{ base_path }}/dashboard">Dashboard</a>
<a href="{{ base_path }}/customers">Customers</a>
<a href="{{ base_path }}/logout">Logout</a>
```

**JavaScript redirects:**
```javascript
window.location.href = '{{ base_path }}/dashboard';
window.location.href = '{{ base_path }}';       // for 401 redirects
```

**Fetch calls:**
```javascript
const res = await fetch('{{ base_path }}/api/admin/auth/login', { ... });
```

**Rule:** Every URL in admin templates that is an absolute path (`/...`) must be prefixed with `{{ base_path }}`. When `base_path` is empty (direct 8020 access), the paths work as-is. When `base_path` is `/admin` (behind nginx), the paths get the prefix.

### Deploy

```bash
docker compose -f docker-compose.uat.yml build admin-api && \
docker compose -f docker-compose.uat.yml up -d --force-recreate admin-api nginx
```

### Verification checklist

| Check | Expected |
|-------|----------|
| `curl http://localhost/admin` | `301` → `/admin/` |
| `curl http://localhost/admin/` | `200` (login page) |
| Login then visit `/admin/` | `303` → `/admin/dashboard` |
| `curl http://localhost/admin/dashboard` | `200` (dashboard HTML) |
| `curl http://localhost/admin/api/admin/customers` | `200` (JSON) |

### Common failures

| Symptom | Cause |
|---------|-------|
| `/admin` returns 404 | Missing `location = /admin { return 301 /admin/; }` |
| After login, browser goes to `/dashboard` (customer app) | Missing `proxy_redirect / /admin/;` |
| After login, browser goes to `/admin/admin/dashboard` | `root_path="/admin"` set on FastAPI app — remove it |
| Nav links go to customer app paths | Template links not prefixed with `{{ base_path }}` |
| Login form submits but doesn't redirect | `login.html` JS uses `'/dashboard'` instead of `'{{ base_path }}/dashboard'` |
| After login, browser goes to `/signin?next=/dashboard` (customer app) | JavaScript `window.location.href` in `login.html` hardcoded `/dashboard` — must use `{{ base_path }}/dashboard` |

## Shared DB Models

Admin services use the **same SQLAlchemy models** as the customer app (`app/models/`). No duplication.
New admin-specific models (like `audit_log.py`) go in `app/models/` so both apps can reference them.

## PII Redaction

Admin logs see customer PII. Add a log filter that redacts sensitive fields:
```python
def redact_pii(log_entry):
    pii_fields = {'first_name', 'last_name', 'phone', 'email', 'address_line1', 'address_line2'}
    for key in pii_fields:
        if key in log_entry:
            log_entry[key] = '[REDACTED]'
    return log_entry
```

**CRITICAL: Wire the filter into structlog processor chain.** Create the filter file is not enough — it must be imported and placed in the `structlog.configure()` processors list BEFORE `JSONRenderer()`. See `references/admin-logging-and-audit.md` for the complete logging stack (structlog config, request middleware, audit logging model/service, error handler logging).

## Transition Validation

For status management (e.g. vehicle unit delivery status), define allowed transitions as a dict:
```python
ALLOWED_TRANSITIONS = {
    'in_production': ['in_transit'],
    'in_transit': ['delivered'],
    'delivered': ['allocated'],
    'allocated': ['returned'],
    'returned': ['used'],
    'used': [],  # terminal
}
```

## Redis Connection String

Use `redis://redis:6379/0` (the Docker service name `redis`, not `localhost`).

## Pitfalls

**REDIRECT LOOP — never use `ADMIN_ROOT_PATH` in RedirectResponse when behind nginx.** The admin app must send BARE paths (`/`, `/dashboard`, `/login`) in all `RedirectResponse` calls. Nginx's `proxy_redirect / /admin/;` adds the prefix before the browser sees it. If the app includes `ADMIN_ROOT_PATH` (`/admin`) in the redirect URL, nginx's `proxy_redirect` appends `/admin` AGAIN → `/admin/admin/dashboard` → 404 → redirect loop. The symptom is 10+ requests/sec to `/` and `/dashboard` from a single nginx IP. Fix: always use `RedirectResponse(url="/", status_code=303)` and `RedirectResponse(url="/dashboard", status_code=303)` regardless of `ADMIN_ROOT_PATH` value.

**ALIAS ROUTE — always add `/login` alias in `main.py`.** The `require_auth` guard and all template JS redirect to `/login`. Without an explicit `@app.get("/login")` route, these go to nginx as `/admin/login`, which strips to `/login` and hits 404. Add:
```python
@app.get("/login", response_class=HTMLResponse)
async def page_login_alias(request: Request):
    if request.session.get("admin_user_id"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return template_response("login.html")
```

**TEMPLATE REDIRECT LOOP — redirect to `/login`, not root, on auth failure in JS.** When a template's JS redirects to `{{ base_path }}` (i.e. `/admin/`) on auth failure, the root route returns `303 → /dashboard`, the dashboard JS runs again, finds no token, and loops. Fix in ALL admin templates: replace `window.location.href = '{{ base_path }}'` with `window.location.href = '{{ base_path }}/login'`.

1. **Don't create a second `app/__init__.py` in `admin/`** — use `app.admin` as a regular Python subpackage.
2. **Admin templates must NOT extend the customer `base.html`** — create a separate `admin/templates/base.html`.
3. **Share `app/models/` and `app/database.py`** between both apps — don't duplicate ORM setup.
4. **Static assets**: Admin app needs its own static mount in `admin/main.py`.
5. **Route prefix**: All admin API routes should use `/api/admin/` prefix to avoid collision with customer app.
6. **Starlette 1.3.1 + Jinja2 3.1.6 bug**: `Jinja2Templates` crashes on `{% extends %}` with `TypeError: unhashable type: 'dict'`. Use raw Jinja2 `Environment` instead — see SKILL.md Jinja2 Patterns section.
7. **Session vs JWT**: Use server sessions for web UI pages (automatic cookie persistence). Use JWT only for programmatic API clients.
8. **`Depends(get_current_admin_id)` must be called with `Depends()` wrapper** — `admin_id = Depends(get_current_admin_id)` not `admin_id = get_current_admin_id`.
9. **`db: AsyncSession = Depends(get_db)` must use `Depends()`** — same as above, omitting `Depends()` causes a 500 at startup.
10. **`execute_code` write_file is more reliable than delegate_task for bulk file creation** — subagents frequently fail to create files in isolated sessions. Use `execute_code` to write all files in one Python script.
