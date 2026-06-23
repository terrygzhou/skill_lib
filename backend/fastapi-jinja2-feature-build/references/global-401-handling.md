# Global 401 Handling — FastAPI + Jinja2 SSR

**Session:** 2026-06-13 (GloryEV Customer App)
**Problem:** Raw "Error: API 401: Unauthorized" messages displayed in browser on unauthenticated pages.

## Root Cause

Three layers of failure:

1. **No server-side 401 handler** — FastAPI returns JSON `{"detail":"Unauthorized"}` for browser HTML requests.
2. **No client-side 401 interception** — Templates call `fetch('/api/...')` and display raw error text on failure.
3. **No unified redirect** — No single place to clear session and redirect to `/signin`.

## Solution Architecture

Dual-layer pattern (server + client) because FastAPI + Jinja2 SSR has two request paths:

| Path | Trigger | Handler |
|------|---------|---------|
| Direct navigation | User types `/dashboard` in browser | Server-side exception handler |
| AJAX/fetch calls | Dashboard loads data via `fetch('/api/v1/orders')` | Client-side `window.fetch` shadow |

## Implementation

### Server-Side (main.py)

```python
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code == 401:
        accept = request.headers.get('accept', '')
        if 'text/html' in accept or 'application/xhtml+xml' in accept:
            next_url = request.url.path
            return RedirectResponse(f'/signin?next={next_url}', status_code=302)
    return JSONResponse({'detail': str(exc.detail)}, status_code=exc.status_code)
```

### Client-Side (base.html `<head>`)

Shadow `window.fetch` in the `<head>` of `base.html`, BEFORE `</head>`:

- Auto-injects `Authorization: Bearer <token>` header for any `/api/` call
- On 401 response: clears localStorage tokens, hides auth-user UI, redirects to `/signin?next=<current_path>`
- Aliases as `window.apiFetch` for explicit use

**CRITICAL:** Must be in `<head>`, NOT in footer. Page inline `<script>` tags in `<body>` execute before footer loads, so a footer shadow never intercepts their `fetch()` calls.

Verification in browser console:
```js
window.fetch.toString().substring(0, 50)
// Should show custom code, NOT "function fetch() { [native code] }"
```

### Per-Template Fallback

Templates using custom wrappers (`apiGet`, `fetchJSON`, `apiPost`) may not route through the shadowed `window.fetch`. Each needs:

```javascript
function handleUnauthorized() {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user_name');
    window.location.href = '/signin?next=' + encodeURIComponent(window.location.pathname);
}
// In fetch-based helpers:
if (res.status === 401) { handleUnauthorized(); return; }
```

## Templates Patched

| Template | Issue | Fix |
|----------|-------|-----|
| `base.html` | No `window.fetch` shadow | Added in `<head>` (moved from footer) |
| `dashboard.html` | `fetchJSON()` swallowed 401 silently | Added 401 check → `handleUnauthorized()` |
| `garage.html` | `apiGet/Post/Delete` displayed raw errors | Added `handleUnauthorized()` + 401 guards |
| `care.html` | `loadCases/loadEnquiries` displayed raw errors | Added `handleUnauthorized()` + 401 guards |

## Docker Pitfall

`docker compose restart` does NOT pick up changed `.html` template files — `COPY . .` bakes them at build time.

1. **Hotfix (instant):** `docker cp host/path/template.html mvp_output-api-1:/app/app/templates/template.html`
2. **Permanent:** `docker compose build api && docker compose up -d api`
3. **Full rebuild (stale cache):** `docker compose down api && docker image rm mvp_output-api && docker compose build api && docker compose up -d api`

## Verification

1. Clear browser cookies/localStorage
2. Navigate to `/dashboard` → should show Sign In page with `?next=/dashboard`
3. Sign in → navigate to `/dashboard` → data loads
4. Invalidate token → refresh → redirects to Sign In
5. No raw error messages on any page

## Known Bug: `URL` Objects Crash `window.fetch` Shadow

**Error:** `Failed to load FAQs: url.indexOf is not a function`

**Cause:** `care.html` line 572 passes `new URL('/api/v1/care/faqs')` to `fetch()`. The `window.fetch` shadow calls `.indexOf()` on the first parameter, but `URL` objects (and `Request` objects) don't have that method.

**Fix:** Convert to string before checking:
```javascript
var urlStr = (url instanceof URL || url instanceof Request) ? url.toString() : String(url || '');
if (urlStr.indexOf('/api/') === 0) { /* ... */ }
```
