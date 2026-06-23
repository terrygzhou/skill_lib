# Admin Dashboard Stabilization (2026-06-14)

Complete session log for stabilizing the GloryEV admin dashboard behind nginx reverse proxy.

## Issues Fixed

### 1. Auth Redirect Loop (19 requests/200ms)
- **Symptom:** `/admin` refreshed too fast — logs showed 19 requests in 200ms
- **Root cause:** 10 admin templates had `window.location.href = '{{ base_path }}'` on auth failure → nginx 303 → `/dashboard` → JS runs again → no token → loop
- **Fix:** Changed all 10 templates to redirect to `{{ base_path }}/login` instead of `{{ base_path }}`
- **Pattern:** Search for `window.location.href = '{{ base_path }}';` in admin templates — always change to `/login`

### 2. `/admin/login` Returned 404
- **Root cause:** No `/login` route in `admin/main.py` — only `/` served login page
- **Fix:** Added `@app.get("/login")` route serving `login.html` with same context

### 3. Server-Side Redirect Double-Prefixing
- **Root cause:** `require_auth()` and login handlers used `ADMIN_ROOT_PATH` (`/admin`) in `RedirectResponse` — nginx `proxy_redirect` then added another `/admin` prefix → `/admin/admin` → 404
- **Fix:** Changed server-side redirects to bare paths (`/`, `/dashboard`, `/login`). nginx `proxy_redirect / /admin/;` handles the prefix. `ADMIN_ROOT_PATH` is for CLIENT-side links only.

### 5. All List Pages Returned Empty Tables (JS Syntax Error)
- **Symptom:** 8 list pages (customers, vehicles, orders, etc.) showed table headers but no data. Console error: `"Unexpected string"`
- **Root cause:** Jinja2 consumes `${...}` in JS template literals and escapes backticks. Templates used `` `Bearer ${token}` `` which Jinja2 rendered as `'Bearer '` (stripped variable). Backticks became `\`` producing `SyntaxError`.
- **Fix:** Rewrote all inline `<script>` to use `var` declarations and `+` string concatenation instead of template literals. See `references/jinja2-js-template-literal-conflict.md`
- **Lesson:** NEVER use JS template literals (backtick + `${}`) in Jinja2 inline `<script>` blocks. Always use `'string' + var`.

### 6. Bootstrap CSS Not Loading (Unstyled Dashboard)
- **Root cause:** `base.html` had broken href path for Bootstrap CDN
- **Fix:** Changed to direct CDN URL: `https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css`

### 7. Dashboard Rapid Reload (Error Handler Redirect Loop)
- **Symptom:** `/admin/dashboard` rapidly refreshes, clicking cards does nothing
- **Root cause:** `loadSummary()` catch block redirected to `/login` — any fetch error triggers redirect → login sees session cookie → redirects to dashboard → fetch errors again → loop
- **Fix:** Removed redirect from catch block — just `console.error()` and continue. Let user click Logout if auth is broken.

### 8. Non-Clickable Dashboard Cards
- **Symptom:** Dashboard stat cards displayed data but were not interactive
- **Root cause:** Cards had no click handlers — they were pure display elements
- **Fix:** Added `data-href="{{ base_path }}/page"` attributes and delegated click listeners. Cards now navigate to their respective list pages.

### 9. Session `cookie_path` Pitfall
- **Trap:** Setting `cookie_path="/admin/"` on SessionMiddleware breaks login. The app sees stripped paths (`/dashboard`) so the cookie path mismatch causes the session to be unreadable.
- **Fix:** NEVER set `cookie_path` — leave it at default (`/`).

### 10. Session Cookie ↔ sessionStorage Token Bridge (Direct URL Access)
- **Symptom:** User types `/admin/dashboard` directly or opens in new tab. Session cookie exists but `sessionStorage` has no JWT token. JS checks `!token` → redirects to `/login` → login sees session → redirects to `/dashboard` → infinite loop.
- **Root cause:** Session auth (server-side, cookie) and JWT auth (client-side, sessionStorage) are not synchronized. After login, both are set. After page refresh or direct URL access, only the cookie persists.
- **Fix (3 parts):**
  1. **`/auth/token` endpoint** — returns fresh JWT from session cookie:
     ```python
     @router.get("/token")
     async def admin_token_from_session(request: Request):
         user_id = request.session.get("admin_user_id")
         if not user_id: raise HTTPException(status_code=401)
         access_token = generate_access_token(user_id)
         return {"access_token": access_token, "token_type": "bearer"}
     ```
  2. **`ensureToken()` IIFE in `base.html`** — auto-populates sessionStorage when session cookie exists but token is missing:
     ```html
     <script>
     (function ensureToken() {
         var token = sessionStorage.getItem('admin_access_token');
         if (!token && document.cookie.indexOf('session=') !== -1) {
             fetch('{{ base_path }}/api/admin/auth/token')
                 .then(function(r) { if (r.ok) return r.json(); })
                 .then(function(d) { if (d) sessionStorage.setItem('admin_access_token', d.access_token); })
                 .catch(function() {});
         }
     })();
     </script>
     ```
  3. **Page scripts fetch token instead of redirecting** — dashboard `loadSummary()` fetches from `/token` instead of redirecting to `/login`.
- **Also fix:** List pages that redirect to `/login` on 401 should just log and return — session cookie already proves auth.
- **See also:** `fastapi-jinja2-feature-build` skill section "Admin sub-app authentication" for full pattern.

## Admin Template Auth-Failure Redirect Pattern

All admin templates that use client-side auth checks MUST redirect to `/login`, never to root:

```javascript
// ❌ Wrong — creates redirect loop
if (!token) { window.location.href = '{{ base_path }}'; return; }

// ✅ Correct — goes to login page
if (!token) { window.location.href = '{{ base_path }}/login'; return; }
```

## Nginx Proxy Pattern for Admin Sub-App

```nginx
location /admin/ {
    rewrite ^/admin(/.*)$ $1 break;
    proxy_pass http://gloryev-admin;
    proxy_redirect / /admin/;
}
```

**Rules:**
- `rewrite` strips `/admin` prefix before proxying to FastAPI
- `proxy_redirect` adds `/admin` prefix back to server-side redirects
- Server-side redirects MUST use bare paths (`/`, `/dashboard`) — NOT `ADMIN_ROOT_PATH`
- Client-side links (templates, JS) MUST use `{{ base_path }}` which equals `ADMIN_ROOT_PATH` (`/admin`)

## Playwright Verification

Test script at `/tmp/admin_test2.py` validates:
1. `/admin/login` renders correctly
2. Login form fills and submits via fetch
3. Redirects to `/admin/dashboard` with styled Bootstrap cards
4. Session cookie present
5. Zero console/JS errors
