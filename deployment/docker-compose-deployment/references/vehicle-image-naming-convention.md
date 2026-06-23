# Vehicle Image Naming & Seed Reconciliation

## Session: 2026-06-08

## Naming Convention

**Pattern:** `brand-model-{variant}-{color}.{ext}`

- `brand`: lowercase brand name (e.g., `byd`, `tesla`, `xiaomi`)
- `model`: lowercase model name with digits (e.g., `atto3`, `seal6`, `sealion7`)
- `variant`: optional suffix for trims/variants (e.g., `long_range`, `awd`, `performance`)
- `color`: detected car color (e.g., `silver`, `blue`, `black`)
- Detail images use `{type}` instead of `{color}`: `byd-atto1-hero-blue.png`, `byd-atto1-banner-blue.jpg`

**Examples:**
- `byd-atto3-blue.png` — BYD Atto 3 menu image
- `byd-sealion7-blue.png` — BYD Sealion 7 menu image
- `byd-atto1-hero-blue.png` — hero detail image
- `byd-atto1-swatch-black.jpg` — color swatch

## Color Detection Workflow

When source images lack color info in the filename, extract the car's color programmatically:

```python
from PIL import Image
import collections

def get_car_color(image_path):
    img = Image.open(image_path)
    pixels = list(img.getdata())
    # Filter out background (white/light) pixels to isolate the car
    car_pixels = [p for p in pixels if sum(p[:3]) < 600]
    if not car_pixels:
        return "unknown"
    color_counts = collections.Counter(
        (r // 64 * 64, g // 64 * 64, b // 64 * 64)
        for r, g, b, *_ in car_pixels
    )
    dominant = color_counts.most_common(1)[0][0]
    # Map RGB to color name
    r, g, b = dominant
    if r > 128 and g > 128 and b > 140:
        return "silver" if r < 140 else "white"
    elif r > 100 and g > 100 and b > 180:
        return "blue"
    elif r < 64 and g < 64 and b < 64:
        return "black"
    return f"rgb-{r}{g}{b}"
```

**Pitfall:** Dominant color extraction returns the **background** color for menu images (white). For car images, sample non-background pixels to find the actual vehicle color.

## Seed-to-Image Reconciliation

### Problem
Seed data (`seed_byd_vehicles.json`) references `image_url` paths that don't match actual files. Old naming (`byd_atto3.png`) vs new naming (`byd-atto3-blue.png`).

### Model Name Normalization

Vehicle model names in seed data don't match image filenames. Must normalize both to a common key for matching:

```python
def normalize_key(s):
    """Strip spaces, hyphens, zeros for comparison."""
    return s.lower().replace(" ", "").replace("-", "").replace("0", "")

# Examples:
# "Atto 1"  → "atto1"
# "Seal 06" → "seal6"
# "Shark"   → "shark"
# "atto-1"  → "atto1"
# "seal6"   → "seal6"
# "shark-6" → "shark6"
```

### Image Selection Priority

When multiple images match a model, select by priority:
- **Priority 0 (best):** Generic (no color/suffix) — `byd-atto-1.jpg`
- **Priority 1:** Colored — `byd-atto-1-white.jpg`, `byd-seal6-silver.png`
- **Priority 2:** Special-purpose — `byd-atto1-hero-blue.png`, `byd-atto1-banner-blue.jpg`

### Workflow
1. **Inventory** — List all files in `app/static/vehicles/` and `app/static/vehicles/vehicles/`
2. **Normalize** — Parse each image filename to extract model identifier
3. **Match** — Normalize vehicle model names and compare against normalized image model keys
4. **Select best** — For each model, pick the highest-priority (lowest number) matching image
5. **Update** — Rewrite `image_url` values in seed JSON
6. **Nullify** — Set `image_url` to `null` for vehicles without available images
7. **Verify** — Confirm every referenced file exists on disk

### Python reconciliation script pattern
```python
import json, os

seed_path = "seed/data/seed_byd_vehicles.json"
dst_dir = "app/static/vehicles"

# Load seed data
with open(seed_path) as f:
    seed_data = json.load(f)

# Available files
actual_files = set(os.listdir(dst_dir))

# Model-to-file mapping
model_to_file = {
    ("Atto 3", ""): "byd-atto3-blue.png",
    ("Seal", ""): "byd-seal-blue.png",
    # ... all mappings
}

# Update vehicles
for vehicle in seed_data["vehicles"]:
    key = (vehicle["model"], variant)
    fname = model_to_file.get(key)
    vehicle["image_url"] = f"/static/vehicles/{fname}" if fname else None

# Verify
for v in seed_data["vehicles"]:
    url = v.get("image_url")
    if url:
        assert url.split("/")[-1] in actual_files, f"Missing: {url}"

# Write back
with open(seed_path, "w") as f:
    json.dump(seed_data, f, indent=2)
```

### Rebuild & Re-seed
After updating the seed JSON:
```bash
# Copy updated seed file to container
docker compose cp seed/data/seed_byd_vehicles.json api:/app/seed/data/seed_byd_vehicles.json
# Rebuild and re-seed
docker compose build api
docker compose up api -d
docker compose exec api python3 /app/seed/scripts/seed_all.py
```

## Google Drive Source Files

**Path:** `~/GoogleDrive/workspace/images/BYD/`

**Copy pattern** — use `shutil.copy()` (not `copy2`) to avoid extended attribute errors:
```python
import shutil, os
shutil.copy(src, dst)  # avoids Google Drive xattr errors
```

**Fallback** — if the source file is missing from the expected location, check subdirectories (`electric/`, `phev/`).

## Directory Structure Decision (2026-06-08)

**Chosen:** Flat structure — all images in `app/static/vehicles/` (single level)
- Seed paths: `vehicles/byd-{model}.jpg` (not `vehicles/vehicles/byd-{model}.jpg`)
- **Rationale:** More flexible (easy to add `vehicles/tesla-*`, `vehicles/xiaomi-*`) and simpler path resolution
- **Status:** 37 images flattened, 16 vehicles mapped, 27 vehicles without images (18 Chinese-market models)
