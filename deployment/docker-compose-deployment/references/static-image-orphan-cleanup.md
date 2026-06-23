---
title: Static Image Orphan Cleanup Workflow
tags: [docker, static-files, seed-data, orphan-cleanup]
session: "2026-06-08"
---

# Static Image Orphan Cleanup

## Context

When removing vehicle models from seed data (e.g., Chinese-market models not sold in AU), associated image files become orphaned — present in the filesystem but no longer referenced by any seed entry.

## Workflow

### 1. Identify orphaned images

```python
import json, os

seed_path = "seed/data/seed_byd_vehicles.json"
with open(seed_path) as f:
    seed_data = json.load(f)

kept_images = set()
for v in seed_data["vehicles"]:
    url = v.get("image_url")
    if url:
        kept_images.add(url)

vehicles_dir = "app/static/vehicles"
all_files = [f for f in os.listdir(vehicles_dir)
               if f.startswith("byd-") and f.endswith((".jpg", ".png"))]

orphaned = []
for f in all_files:
    path = f"vehicles/{f}"
    if path not in kept_images:
        orphaned.append(f)
```

### 2. Remove orphans from host

```python
removed_count = 0
for fname in orphaned:
    os.remove(os.path.join(vehicles_dir, fname))
    removed_count += 1
```

### 3. Sync to container

```bash
docker cp app/static/vehicles/ <container>:/app/app/static/
docker exec <container> bash -c "mv /app/app/static/vehicles/vehicles/* /app/app/static/vehicles/ && rmdir /app/app/static/vehicles/vehicles"
```

### 4. Remove orphans from container (case-based)

```bash
docker exec <container> bash -c 'for f in /app/app/static/vehicles/byd-*; do
  bn=$(basename "$f")
  case "$bn" in
    byd-atto-1.jpg|byd-atto-2.jpg|byd-atto-3.jpg|byd-dolphin.jpg|byd-seal.jpg|byd-seal6-silver.png|byd-seal6-touring-black.png|byd-sealion-5.jpg|byd-sealion-6.jpg|byd-sealion-7.jpg|byd-sealion-8.jpg|byd-shark6-black.png) ;;
    *) rm "$f" && echo "Removed: $bn" ;;
  esac
done'
```

### 5. Verify

```bash
for img in byd-atto-1.jpg byd-atto-2.jpg byd-atto-3.jpg byd-dolphin.jpg byd-seal.jpg byd-seal6-silver.png byd-seal6-touring-black.png byd-sealion-5.jpg byd-sealion-6.jpg byd-sealion-7.jpg byd-sealion-8.jpg byd-shark6-black.png; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:8010/static/vehicles/$img")
  echo "$img -> $code"
done
# All must return 200
```

## Key Rules

1. **Orphan cleanup is mandatory** after removing models from seed data.
2. **Clean both host AND container** — independent filesystems.
3. **Case-based removal** — use bash `case` to keep active images.
4. **Verify every kept image** returns HTTP 200.
5. **Flat structure** — prefer `app/static/vehicles/byd-*.{ext}` (flat) over nested.

## When to use

- After pruning seed data (removing models/vehicles)
- After adding new image files that displace older variants
- Routine cleanup: periodically audit static directory against seed data