# Vehicle Image Sourcing for Browse/Explore Features

## Pattern

When a vehicle browse or explore feature needs actual product images:

### Source
- **CarExpert CDN** (`images.carexpert.com.au`) — reliable source of official Australian press photos
- Navigate to `https://www.carexpert.com.au/car-reviews/<model>` to find hero images
- Hero images: `https://images.carexpert.com.au/resize/800/-/cms/v1/media/<filename>`
- Cutout/thumbnail PNGs also available (transparent background)

### Models Not Yet in AU Market
- SEAL URBAN → BYD Atto 1/Seagull → use Atto 1 images from CarExpert
- SEAL 7 → BYD Seal 07/DM-i → use Seal 07 images from CarExpert

### Storage
- Local: `app/static/assets/vehicles/<model>.jpg` (lowercase, hyphenated)
- DB: `vehicle.image_url` = full URL (`http://localhost:8010/static/assets/vehicles/<model>.jpg`)
- Container: `docker compose cp` files into `/app/app/static/assets/vehicles/`

### Template Wiring
- `browse.html` already checks `v.images[0].image_url` then falls back to `v.image_url`
- No template changes needed if `image_url` column is populated

### Spec Documentation
Add a "Vehicle Image Assets" subsection to the Data Model section:
```markdown
### Vehicle Image Assets

| Model | File Path | Source |
|-------|-----------|--------|
| MODEL  | `/static/assets/vehicles/model.jpg` | CarExpert CDN |

**Implementation:** `vehicle.image_url` column populated with full URLs.
Images served via FastAPI static mount at `/static/`.
```

## Pitfalls
- Bing image search blocks `curl` from VM (no `murl` attributes returned)
- BYD.com.au doesn't resolve from the VM
- Container volume sync lag — use `docker compose cp` to force-update static files
- `__pycache__` files can get staged — exclude from git staging
