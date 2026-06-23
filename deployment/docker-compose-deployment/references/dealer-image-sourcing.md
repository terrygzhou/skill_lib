# Dealer Site Image Sourcing

## Context
Vehicle images were sourced from `evdealergroup-byd.com.au` (BYD Australian dealer site). Wikimedia Commons was also used as a fallback but hit 429 rate limits.

## Workflow

1. **Navigate to dealer inventory:** `https://evdealergroup-byd.com.au/models/all-models`
2. **Extract image URLs** — Use browser_console to extract image URLs from the dealer page.
3. **Download images** — Use `requests` or `curl` to fetch images and save with `brand-model-color.ext` naming.
4. **Place in `app/static/vehicles/`** — Flat directory, no nesting.
5. **Reconcile seed data** — Cross-reference `seed_byd_vehicles.json` image_url values against actual files.
6. **Copy to container** — `docker compose cp app/static/vehicles api:/app/app/static/vehicles`
7. **Flatten nesting** — `docker exec api bash -c "mv /app/app/static/vehicles/vehicles/* /app/app/static/vehicles/ && rmdir /app/app/static/vehicles/vehicles"`
8. **Re-seed database** — Copy updated seed JSON to container and run `seed_byd.py`.
9. **Fix template paths** — Templates must use absolute `/static/` prefixed paths to avoid browser relative URL resolution bugs.

## Key Pitfalls

### Relative URL resolution in templates
When templates render `url('${v.image_url}')` with relative paths, the browser resolves them against the current page URL. From `/browse`, `vehicles/img.jpg` resolves to `/vehicles/img.jpg` instead of `/static/vehicles/img.jpg`. Always prepend `/static/` in templates.

### docker cp directory nesting
`docker cp host_dir container:/path/dest_dir` creates a nested subdirectory. Always flatten immediately after copying.

### Rate limiting on image APIs
Wikimedia Commons API returns 429 after ~5-10 requests. Dealer sites are more reliable for batch downloads.

### Chinese vs Australian market models
BYD has different model lineups for China vs Australia. Filter out Chinese-market-only models (Han, Tang, Dazzle, Dolphin Mini, etc.) that have no AU dealer images available.
