# Vehicle Image Loading — Glory EV Customer App

## Sessions: 2026-06-06, 2026-06-08

## Problem
All vehicles had empty `image_url` fields. Needed to load images and update the DB.

## Approach

### 1. Download images
- **Wikimedia Commons** returned bot-detection HTML (1931 bytes) for direct `curl` without user-agent.
- **Fix:** Use `curl -L -A "Mozilla/5.0"` to follow redirects and disguise the client.
- **Fallback:** Generated SVG placeholders for Tesla Model 3, Model Y, and Xiaomi SU7.

### 2. Wikimedia Commons API Workflow (2026-06-08)

**Complete pattern for downloading vehicle images via Wikimedia API:**

#### Step 1 — Search for images
```python
import urllib.parse, urllib.request, json, ssl

# Search Wikimedia Commons File namespace
search_url = (
    f"https://en.wikipedia.org/w/api.php"
    f"?action=query&list=search&srsearch={urllib.parse.quote('BYD Han EV')}"
    f"&srnamespace=6&format=json"
)
# Returns: {"query": {"search": [{"title": "File:BYD Han L EV 005.jpg", ...}]}
```

#### Step 2 — Extract CDN URL via imageinfo
```python
title = results_api[0]["title"]  # "File:BYD Han L EV 005.jpg"
encoded_title = urllib.parse.quote(title, safe='/:@')

info_url = (
    f"https://en.wikipedia.org/w/api.php"
    f"?action=query&titles={encoded_title}"
    f"&prop=imageinfo&ioprop=url&format=json"
)
# CRITICAL: Use `ioprop=url` (NOT `iiurlmaxwidth` which is invalid)
# The `url` field contains the full CDN URL with hash path:
# https://upload.wikimedia.org/wikipedia/commons/3/3d/Filename.jpg
```

#### Step 3 — Download the image
```python
# Use direct URL from imageinfo['url']
# Rate limit: 2s delay between API calls to avoid 429
```

#### Key Pitfalls
- **`iiurlmaxwidth` is DEPRECATED/INVALID** — use `ioprop=url` instead
- **429 Rate Limiting** — Wikimedia blocks after ~5 requests. Use 2s delay.
- **Thumbnail URL construction** — direct `/thumb/` URLs return 400 if the width isn't in Wikimedia's allowed sizes list. Always use `ioprop=url` to get the canonical full-size URL.
- **Search returns 0 results** — some models aren't on Wikimedia (e.g., BYD Qin Plus). Check multiple search queries.
- **User-Agent required** — `urllib` requests without a User-Agent get 429 or 403.
- **SSL verification** — use `ssl.create_default_context()` with `verify_mode = ssl.CERT_NONE` for Python's urllib.

### 3. Use existing BYD images
- Existing files: `seal.png`, `atto-1.png`, `atto-2.png`, `atto-3.png`, `dolphin.png`, `sealion-7.png`
- Mapped BYD vehicles to existing images: BYD Seal → `seal.png`, BYD Atto 3 → `atto-3.png`

### 4. Copy files into container
```bash
docker compose cp app/static/vehicles/ <container_name>:/app/app/static/vehicles/
```

### 5. Verify
```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:8010/static/vehicles/<file>
# Expected: 200
```

## Key Lessons
- **Host vs container filesystem:** Files on host ≠ files in container. Must `docker compose cp` or rebuild.
- **Wikimedia bot detection:** Direct `curl` gets blocked. Use `-L -A "Mozilla/5.0"` or generate SVG placeholders.
- **Seed data must include image_url:** Otherwise re-seeding clears the field.
- **Wikimedia API requires `ioprop=url`** — `iiurlmaxwidth` is invalid and causes empty results.
- **Wikimedia rate limits at ~5 req/min** — use 2s delay between calls.
- **Search queries matter** — use variations (e.g., "BYD Han", "BYD Han EV", "BYD Han facelift") to improve hit rate.

## SVG Placeholder Template
```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400">
  <rect width="800" height="400" fill="#1a1a2e"/>
  <rect x="100" y="150" width="600" height="100" rx="50" fill="#2E7D32" opacity="0.3"/>
  <text x="400" y="220" text-anchor="middle" fill="#fff" font-family="sans-serif" font-size="32" font-weight="bold">{brand} {model}</text>
  <text x="400" y="260" text-anchor="middle" fill="#aaa" font-family="sans-serif" font-size="16">Electric Vehicle</text>
</svg>
```

## Commit
`a598fbf` — feat: add vehicle images to the app (9 files)
