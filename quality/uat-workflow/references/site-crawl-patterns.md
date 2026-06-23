# Site Crawling & Behavior Analysis

## Overview

Systematically discover all routes, test edge cases, and document behavior patterns for a web application.

## Route Discovery Script

```python
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

BASE = 'http://pop-os:8010'
crawl_results = []

async def go():
    async with async_playwright() as pw:
        br = await pw.chromium.launch(headless=True)
        pg = await br.new_page()

        # Static routes
        routes = [
            '/', '/browse', '/membership', '/bookings', '/orders',
            '/garage', '/care', '/signin', '/signup', '/dashboard',
            '/nonexistent', '/404', '/random', '/admin',
            '/favicon.ico', '/robots.txt',
        ]

        # Dynamic routes: discover vehicle UUIDs from browse page
        await pg.goto(f'{BASE}/browse', wait_until='networkidle')
        vehicle_ids = await pg.evaluate('''
            Array.from(document.querySelectorAll('a[href*="/vehicle/"]'))
                .map(a => a.href.match(/\\/vehicle\\/([^/]+)/)?.[1])
                .filter(Boolean)
        ''')
        for vid in set(vehicle_ids):
            routes.extend([
                f'/vehicle/{vid}',
                f'/vehicle/{vid}/configure',
                f'/vehicle/{vid}/test-drive',
            ])

        for route in routes:
            try:
                resp = await pg.goto(f'{BASE}{route}', wait_until='domcontentloaded', timeout=5000)
                heading = ''
                if await pg.locator('h1').first.count() > 0:
                    heading = await pg.locator('h1').first.text_content()

                redirected = '/signin' in pg.url and route not in ['/signin', '/signup']

                crawl_results.append({
                    'route': route,
                    'status': resp.status,
                    'heading': heading.strip(),
                    'redirected_to_signin': redirected,
                })
            except Exception as e:
                crawl_results.append({'route': route, 'status': 0, 'error': str(e)[:80]})

        await br.close()

asyncio.run(go())

# Save report
with open('crawl_report.json', 'w') as f:
    json.dump(crawl_results, f, indent=2)
```

## Filter Discovery

```python
# Test query parameters on browse
for params in ['?minPrice=20000', '?maxPrice=50000', '?drivetrain=AWD', '?brand=BYD', '?sort=price_asc']:
    resp = await pg.goto(f'{BASE}/browse{params}', wait_until='domcontentloaded')
    count = await pg.locator('[class*="vehicle"]').count()
    print(f'{params:30s} | {count} vehicles')
```

## Nav Link Discovery

```python
nav_links = await pg.evaluate('''
    Array.from(document.querySelectorAll('nav a'))
        .map(a => ({text: a.textContent.trim(), href: a.href}))
''')
```

## Behavior Categories

| Category | Routes | Unauthenticated Behavior |
|----------|--------|--------------------------|
| Public | `/`, `/browse`, `/vehicle/<id>` | Full content visible |
| Auth-Required | `/membership`, `/bookings`, `/orders`, `/dashboard` | Redirects to `/signin` |
| Partial Auth | `/garage`, `/care` | Shows page, but forms require login |
| JS-Only | `configureVehicle()`, `bookTestDrive()` | Called from vehicle detail page |
| 404 | Unknown paths, static assets | Returns 404 with minimal content |

## Key Discoveries

- Configure/Test Drive are **JS functions**, not routes — `/vehicle/<id>/configure` returns 404
- No `robots.txt`, `sitemap.xml`, `favicon.ico`, `manifest.json`
- Filters are client-side only (all params return same vehicle count)
- Auth redirect preserves original URL in query params
- All vehicle detail pages are identical in structure (UUID-based routing)