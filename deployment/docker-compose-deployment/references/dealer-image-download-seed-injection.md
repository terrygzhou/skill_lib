---
title: Dealer Image Download & Seed Injection Workflow
tags: [docker, seed-data, vehicle-images, docker-cp, static-files]
session: "2026-06-08"
---

# Dealer Image Download & Seed Injection

## Context

Source: `evdealergroup-byd.com.au` — BYD dealer site with vehicle inventory and images.

## Workflow

### 1. Download images from dealer site
```bash\n# Navigate to inventory page and extract image URLs via browser_console\n# Use browser_console to extract structured model→image mapping:\n#   JSON.parse(document.querySelectorAll('...').length\n# Download images to app/static/vehicles/\n```\n\n### 1b. Extract color from page content\n- **Dealer site color extraction** — The EV Dealer Group site (`evdealergroup-byd.com.au`) does NOT embed color information in image URLs or data attributes. Color is only available as **text content** on the page (e.g., "White", "Silver").\n- **Fix:** Parse page text to find color labels near each vehicle card, then map them to the image files.\n- **Fallback:** When color text is ambiguous or missing, use the default color from the seed data or skip color info in the filename (e.g., `byd-{model}.{ext}`).

### 3. Handle `docker cp` directory nesting
**Gotcha:** `docker cp host/vehicles container:/app/app/static/vehicles` creates a **nested** directory:
```
/app/app/static/vehicles/vehicles/byd-atto-1-white.jpg
```
**Fix:**
```bash
docker exec <container> bash -c "mv /app/app/static/vehicles/vehicles/* /app/app/static/vehicles/ && rmdir /app/app/static/vehicles/vehicles"
```

### 4. Update seed data image URLs
- Cross-reference seed JSON `image_url` values against actual files in container
- URLs must match the **actual path** inside the container (including nested `vehicles/vehicles/` if not flattened)
- Set `null` for vehicles without images

### 5. Copy seed JSON + static images to container
```bash
docker cp seed/data/seed_byd_vehicles.json <container>:/app/seed/data/seed_byd_vehicles.json
docker cp app/static/vehicles <container>:/app/app/static/vehicles
```

### 6. Run seed script
```bash
docker exec <container> python seed/scripts/seed_byd.py
```
Seed script uses `TRUNCATE TABLE vehicles CASCADE` then inserts all vehicles.

### 7. Verify
```bash
# Check static file serving
curl -s -o /dev/null -w "%{http_code}" "http://localhost:8010/static/vehicles/vehicles/byd-atto-1-white.jpg"
# Expected: 200

# Check API returns correct image_url
curl -s "http://localhost:8010/api/v1/vehicles/?brand=BYD&limit=50"
# Verify vehicles WITH images have correct paths
```

## Model Name Normalization

Vehicle model names in seed data (e.g., "Atto 1", "Seal 06", "Shark") don't match image filenames (e.g., "atto-1", "seal6", "shark-6"). Normalization rules:

```python
def normalize_model(model_name):
    key = model_name.lower().replace(" ", "-")
    # Seal 06 -> seal-6 (zero to letter o, then normalize)
    key = key.replace("-06", "-6").replace("-o6", "-6")
    return key
```

**Normalization for matching:**
- Strip all separators and digits for comparison: `normalize_key("Atto 1")` → `atto1`, `normalize_key("atto-1")` → `atto1`
- `"Seal 06"` → `seal6`, `"Seal 6 Touring"` → `seal6touring`
- `"Shark"` → `shark`, `"shark-6"` → `shark6`

## Image Selection Priority

When multiple images exist for a model, select by priority:
1. **Priority 0 (best):** Generic image (no color/special suffix) — `byd-atto-1.jpg`
2. **Priority 1:** Colored image — `byd-atto-1-white.jpg`, `byd-seal6-silver.png`
3. **Priority 2:** Special-purpose images — `byd-atto1-hero-blue.png`, `byd-atto1-banner-blue.jpg`, `byd-atto1-swatch-white.jpg`

## Outcome (updated 2026-06-08 — flat structure, AU models only)

- **12 image files** in `app/static/vehicles/` (flat, no nesting)
- **16 vehicles** have image URLs mapped to `/static/vehicles/byd-*.{ext}` (flat path)
- **19 Chinese-market models removed** from seed data
- **25 orphaned images** purged from host AND container
- **Decision:** Flat directory structure (`app/static/vehicles/`) chosen over nested — more flexible and secure for multi-brand support

## Key Rules

1. **`docker cp` directories nest** — always flatten or update paths accordingly
2. **Seed URLs must match container paths** — `vehicles/vehicles/byd-*.{ext}` when nested
3. **Verify with curl** — 200 confirms files are servable
4. **API path = `/api/v1/vehicles/`** — trailing slash required (FastAPI redirect on `/api/v1/vehicles`)
5. **Model normalization** — vehicle model names must be normalized to match image filenames
6. **Image priority** — prefer generic > colored > special images for vehicle thumbnails