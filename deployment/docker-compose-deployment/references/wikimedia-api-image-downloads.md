# Wikimedia Commons API — Vehicle Image Downloads

## Session: 2026-06-08

## Complete Workflow

### Step 1 — Search for vehicle images
```python
# Wikipedia search API — File namespace (ns=6)
search_url = (
    f"https://en.wikipedia.org/w/api.php"
    f"?action=query&list=search&srsearch={urllib.parse.quote('BYD Han EV')}"
    f"&srnamespace=6&format=json"
)
# Returns: {"query": {"search": [{"title": "File:BYD Han L EV 005.jpg", ...}]}
```

### Step 2 — Extract CDN URL via imageinfo
```python
title = results_api[0]["title"]
encoded_title = urllib.parse.quote(title, safe='/:@')

info_url = (
    f"https://en.wikipedia.org/w/api.php"
    f"?action=query&titles={encoded_title}"
    f"&prop=imageinfo&ioprop=url&format=json"
)
```

**CRITICAL:** Use `ioprop=url` — NOT `iiurlmaxwidth`
- `iiurlmaxwidth` is NOT a valid parameter for the `query` action. The API returns `{"warnings": {"main": {"*": "Unrecognized parameter: iiurlmaxwidth."}}` and `imageinfo` only contains `timestamp` and `user`.
- `ioprop=url` returns the full CDN URL with the correct hash path (e.g., `https://upload.wikimedia.org/wikipedia/commons/3/3d/Filename.jpg`)

### Step 3 — Download via direct URL
```python
# The 'url' field from imageinfo gives the canonical full-size CDN URL
# Download with proper User-Agent and SSL context
```

## Key Pitfalls

| Pitfall | Symptom | Fix |
|---------|---------|-----|
| `iiurlmaxwidth` invalid | `imageinfo` returns only `timestamp` + `user` | Use `ioprop=url` |
| 429 rate limiting | `HTTP Error 429: Too Many Requests` | Add **3-5s delay** between API calls. After ~5-10 requests, Wikimedia throttles. Retry after 3s delay, then try alternative search queries. |
| Search returns 0 results | No `search` entries | Try alternative search queries (e.g., model name, variant names) |
| Missing User-Agent | `urlopen` fails silently or 403 | Set `User-Agent: HermesImageDownloader/1.0` |
| SSL verification | `ssl.CertificateError` | Use `ssl.create_default_context()` with `verify_mode = ssl.CERT_NONE` |
| Thumbnail 400 error | `HTTP Error 400: Use thumbnail sizes listed on https://w.wiki/GHai` | Use full-size `url` from `ioprop=url` instead of constructing thumbnail URLs |

## Python Download Script Pattern
```python
import json, os, ssl, time, urllib.request, urllib.parse

TARGET_DIR = "app/static/vehicles"
ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE
USER_AGENT = "HermesImageDownloader/1.0"

def fetch_json(url):
    headers = {"User-Agent": USER_AGENT}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15, context=ssl_ctx) as resp:
        return json.loads(resp.read().decode("utf-8"))

# For each model:
# 1. Search API → get filename
# 2. imageinfo API (ioprop=url) → get CDN URL
# 3. Download with Referer header
# 4. Save as brand-model-color.ext
# 5. Wait 2s between API calls
```

## BYD Models Without Wikimedia Images
The following models returned 0 search results or were rate-limited:
- BYD Qin Plus, BYD Qin Pro, BYD Dazzle, BYD Seagull
- BYD Yangwang U9, U8, U7
- BYD Fang Cheng Bao, BYD Jing, BYD Kang, BYD Song L

**Fallback:** Use SVG placeholders or skip these models (set `image_url = null`).
