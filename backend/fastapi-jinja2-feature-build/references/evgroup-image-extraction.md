---
title: EV Dealer Group Image Extraction
tags: [browser, image-download, vehicle-images, ev-dealer-group]
session: "2026-06-08"
---

# EV Dealer Group Image Extraction

## Context

Source: `evdealergroup-byd.com.au` — BYD dealer site with vehicle inventory pages and images.

## Key Discovery: Color is NOT in image URLs or data attributes

The dealer site does **not** embed color information in image URLs or HTML data attributes. Color labels exist only as **text content** on the page (e.g., "White", "Silver", "Black").

## Extraction Workflow

### Step 1: Navigate to inventory page
```bash
browser_navigate("https://evdealergroup-byd.com.au")
```

### Step 2: Extract image URLs + model mapping
```js
// Extract image URLs from vehicle cards
const cards = document.querySelectorAll('.vehicle-card, .car-listing, [data-vehicle]');
// Adjust selectors based on actual page structure
const results = [];
for (const card of cards) {
    const img = card.querySelector('img');
    const model = card.querySelector('.model, h2, h3')?.textContent?.trim();
    const color = card.querySelector('.color, [data-color]')?.textContent?.trim();
    if (img && model) {
        results.push({ model, color, url: img.src });
    }
}
JSON.stringify(results, null, 2)
```

### Step 3: Fallback — extract from page text
When structured data attributes are missing, parse the **entire card text** to find color mentions:
```js
const text = card.textContent.toLowerCase();
const color_keywords = ['white', 'black', 'silver', 'blue', 'red', 'green', 'grey', 'gold'];
const color = color_keywords.find(c => text.includes(c)) || 'unknown';
```

### Step 4: Download + rename
```python
# Download image and rename to brand-model-color.ext
urllib.request.urlretrieve(url, f"app/static/vehicles/byd-{normalized_model}-{color}.jpg")
```

## Pitfalls

| Pitfall | Symptom | Fix |
|---------|---------|-----|
| No color in data attributes | `data-color` is empty or missing | Parse card text for color keywords |
| Image URLs are relative | `src="/images/vehicle.jpg"` | Prepend base URL before downloading |
| 403/429 on downloads | HTTP 403 Forbidden or 429 Too Many Requests | Add `User-Agent` header, 2-3s delay |
| DNS failure for `evgroup.com.au` | `evgroup.com.au` doesn't resolve | Correct URL: `evdealergroup-byd.com.au` |

## Rules

1. **URL correction:** `evgroup.com.au` fails DNS; use `evdealergroup-byd.com.au`
2. **Color extraction:** Must parse page text for color keywords when structured data is absent
3. **Download headers:** Always set `User-Agent: HermesImageDownloader/1.0`
4. **Rate limiting:** Add 2-3s delay between image downloads
5. **Model normalization:** Apply `normalize_model()` to align with `brand-model-{color}` naming
6. **Filename priority:** Prefer generic > colored > special images

## Related

- `docker-compose-deployment` skill for `docker cp` nesting and seed injection
- `references/wikimedia-api-image-downloads.md` for Wikimedia fallback
- `references/vehicle-image-naming-convention.md` for naming patterns