# SSR Admin Dashboard: FastAPI + Jinja2 + Docker + Nginx Pitfalls

Patterns discovered building GloryEV Admin Dashboard. Every one caused production bugs.

## Jinja2 / JavaScript Template Literal Conflict

Jinja2 consumes backticks and `${}` in inline JS, causing syntax errors that only surface at runtime.

**Broken (template literal):**
```js
const url = '{{ base_path }}/api/admin/customers?page=${page}';
const header = { 'Authorization': 'Bearer ${token}' };
```

**Working (string concatenation):**
```js
const BASE_PATH = '{{ base_path }}';
const url = BASE_PATH + '/api/admin/customers?page=' + page;
const header = { 'Authorization': 'Bearer ' + token };
```

Apply to ALL inline JS in Jinja2 templates. Never use backticks, `${}`, or `let`/`const` with interpolation inside `<script>` blocks.

## Session vs SessionStorage Auth Bridge

Server-side Starlette sessions (cookies) persist across reloads; client-side `sessionStorage` does not. Direct navigation or browser restart = valid cookie but empty `sessionStorage` = JS redirects to `/login` = infinite loop.

**Fix:** Add `/api/admin/auth/token` GET endpoint that issues a fresh JWT from the session cookie. In `base.html`, add an IIFE that fetches from this endpoint when `sessionStorage` is empty:

```js
(function() {
  const token = sessionStorage.getItem('token');
  if (token) return;
  fetch('{{ base_path }}/api/admin/auth/token')
    .then(r => r.json()).then(data => {
      sessionStorage.setItem('token', data.access_token);
    });
})();
```

## Nginx Proxy Prefix Routing

FastAPI must return **bare paths** (`/`, `/dashboard`, `/login`). Nginx `proxy_redirect` prepends `/admin`. Returning `/admin/*` from FastAPI causes double-prefixing (`/admin/admin/dashboard`).

- `proxy_redirect / /admin/;` in nginx config
- All FastAPI redirects use bare paths
- Template base_path = `{{ base_path }}` for client-side URLs only

Setting `cookie_path="/admin/"` on `SessionMiddleware` **breaks login**. Leave default (`/`).

## Pagination Determinism

Identical `created_at` timestamps (common in seed data) cause non-deterministic `OFFSET` pagination. Pages overlap.

**Fix:** Always add secondary sort key: `.order_by(Model.created_at.desc(), Model.id.asc())`.

Separate count and item queries in the paginator — never chain `.offset()/.limit()` after `.subquery()` or `.with_only_columns()` in async SQLAlchemy.

## Async ORM Retrieval

`db.get(Model, id)` fails on un-eager-loaded relationships in async contexts.

**Fix:** Use `select(Model).where(Model.id == id).options(selectinload(Model.relation))` and extract `.scalars().first()`.

Enums must use `.value` for JSON serialization: `obj.status.value` not `obj.status`.

All list/detail responses must use `.model_dump()` or explicit dict mapping for Pydantic/JSON serialization.

## Bootstrap CSS in Templates

Local proxy paths (`{{ base_path }}/npm/...`) break on misconfigured nginx. Use direct CDN:
```html
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
```
