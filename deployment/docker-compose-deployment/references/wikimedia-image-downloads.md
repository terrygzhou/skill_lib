---
name: wikimedia-image-downloads
description: Wikimedia Commons API image downloads for vehicle seeding
---

# Wikimedia Image Downloads

## Problem
Vehicle images missing from project static directory. Need to source BYD vehicle images from Wikimedia Commons.

## Workflow

### Step 1: Search for vehicle images on Wikimedia Commons
```bash
curl -s "https://commons.wikimedia.org/w/api.php?action=query&search='BYD Atto'&ns=6&limit=5&type=filename&format=json" | python3 -c "
import sys, json
data = json.load(sys.stdin)
pages = data.get('query', {}).get('pages', [])
for p in pages:
    print(f\"{p.get('title')}: {p.get('lastmodiso8601', 'N/A')}\")
"
```

### Step 2: Get download URL via `ioprop=url`
```bash
FILENAME="BYD_Atto.jpg"
curl -s "https://commons.wikimedia.org/w/api.php?action=query&titles=File:${FILENAME}&prop=imageinfo&iiprop=url&format=json" | python3 -c "
import sys, json
data = json.load(sys.stdin)
pages = data.get('query', {}).get('pages', [])
for p in pages:
    for info in p.get('imageinfo', []):
        print(info['url'])  # Direct CDN URL
"
```

### Step 3: Download and verify
```bash
curl -sL -A "Mozilla/5.0 (X11; Linux x86_64)" "CDN_URL" -o output.jpg
file output.jpg  # Should return: JPEG image data
```

## Key Pitfalls

### `ioprop=url` is REQUIRED
Without `ioprop=url`, the API returns image metadata but **no download URL**. All CDN URLs appear as 404.

### 429 Rate Limiting
Wikimedia throttles after ~5-7 requests per session. Even with `time.sleep(2)` delays, you may hit 429 errors.
- **Fix:** Add 2-3s delay between requests. If 429 persists, pause for 30s and retry.

### Deleted/Moved Files
Wikidata P18 claims often reference deleted files. Always search Wikimedia Commons directly to find **currently existing** images.

### User-Agent Required
Wikimedia blocks requests without a proper User-Agent header. Always include:
```python
headers = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)'}
```

## EV Group Australia (`evgroup.com.au`) — DNS Resolution Failure
- `curl` and browser both return `ERR_NAME_NOT_RESOLVED`
- Domain may be parked, expired, or unlaunched
- **Fallback chain:** Local drive → Wikimedia Commons → Web search → SVG placeholders

## Session Outcome
- Successfully seeded 43 BYD vehicles (19 with images, 24 null)
- `seed_byd.py` `UnboundLocalError` fixed by removing shadowed imports
- Wikimedia downloads hit 429 rate limiting — only ~3-5 images per session