# Admin Dashboard Playwright Verification

## Purpose
Use Playwright to verify admin sub-app login → dashboard flow through nginx reverse proxy.

## Quick Test Script

```python
import asyncio
from playwright.async_api import async_playwright

BASE = "http://localhost"  # or http://pop-os

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        # Catch errors
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda msg: errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)

        # 1. Go to login
        await page.goto(f"{BASE}/admin/login", wait_until="networkidle")

        # 2. Fill credentials
        await page.fill('input[name="email"]', "terry.zhou@example.com")
        await page.fill('input[type="password"]', "pass123")

        # 3. Submit and wait for dashboard
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/dashboard**", timeout=8000)

        # 4. Verify
        body = await page.inner_text("body")
        print(f"Dashboard: {'Dashboard' in body}")
        print(f"Errors: {len(errors)}")

        await browser.close()

asyncio.run(main())
```

## What to Verify

1. `/admin/login` renders without 404 (requires explicit `/login` route in `main.py`)
2. Login form fetches `/admin/api/admin/auth/login` successfully (no "Failed to fetch")
3. Post-login redirects to `/admin/dashboard` with styled cards
4. Zero console errors (Bootstrap CSS loads from CDN, not `/admin/npm/...`)
5. Session cookie present
6. **Session↔token bridge:** After login, clear `sessionStorage` via `page.evaluate("sessionStorage.removeItem('admin_access_token')")`, then navigate to `/admin/dashboard`. Page should load and auto-restore token from `/admin/api/admin/auth/token` — no redirect loop.
7. **Clickable cards:** Dashboard cards with `data-href` navigate to their list pages.

## Common Failures

| Symptom | Cause | Fix |
|---------|-------|-----|
| 404 on `/admin/login` | No `/login` route in `main.py` | Add `@app.get("/login")` serving `login.html` |
| "Failed to fetch" on login | Bootstrap CDN link broken → page malformed | Use `https://cdn.jsdelivr.net/npm/bootstrap...` not `{{ base_path }}/npm/...` |
| Redirect loop | Templates redirect to `{{ base_path }}` on auth failure | Change to `{{ base_path }}/login` |
| Unstyled dashboard | Bootstrap CSS not loading | Fix CDN URL in `base.html` |
| Redirect loop on direct URL access | `sessionStorage` has no token; JS redirects to `/login` → session validates → loop | Add `/auth/token` endpoint + `ensureToken()` IIFE in `base.html` to bridge session↔token |

## Deployment Pattern

```bash
# Template-only change
docker cp mvp_output/app/admin/templates/base.html mvp_output-admin-api-1:/app/app/admin/templates/base.py

# Python code change
docker compose build admin-api && docker compose up -d admin-api
```
