# Garage Page Deployment & Styling Debug

## Session: 2026-06-07

### Problem
`http://pop-os:8010/garage` rendered without styles despite `style.css` existing on the host with all garage-specific CSS rules (`.garage-page`, `.garage-tabs`, `.garage-tab`, `.card`, `.record-card`, etc.).

### Root Causes

1. **Stale CSS in container** — The Docker image was built before the garage CSS section was added. The container served a 30,621-byte version while the host file was 32,897 bytes. A simple `docker compose restart` didn't update the file because it only restarts with the same image.

   **Fix:** `docker compose build api` then `docker compose up -d api`.

2. **SyntaxError in `vehicle_service.py`** — Six methods had broken syntax:
   - `list_vehicles()` — missing opening `(`
   - `search_vehicles`, `get_similar_vehicles`, `list_brands`, `get_configurations`, `get_configurator_data` — `await db.execute()` with the `select(...)` on the next line instead of inside the call
   - `ConfigOption()` and `TrimConfigDetail()` — constructor args on the next line
   - `result.append(ConfigOption(` — missing closing `)` for the `append()` call

   **Fix:** Wrap queries inside `db.execute(...)`, fix constructor calls, close all parentheses properly.

### Diagnosis Commands Used
```bash
# Compare file sizes
wc -c /path/to/style.css
docker exec mvp_output-api-1 wc -c /app/app/static/css/style.css

# Check container status
docker ps --filter "name=mvp_output-api" --format "{{.Names}} {{.Status}}"

# Check startup errors
docker logs mvp_output-api-1 --tail 50

# Cross-reference HTML classes vs CSS selectors
# Extract HTML classes, extract CSS selectors, compute difference
```

### Resolution Steps
1. Patched all `db.execute()` syntax issues in `vehicle_service.py`
2. Rebuilt image: `docker compose build api`
3. Recreated container: `docker compose up -d api`
4. Verified CSS is now served correctly with all 35+ garage selectors
5. Verified container is running and healthy

### Key Pattern: HTML-CSS Class Mismatch
When a page renders unstyled:
1. Extract all class names from the rendered HTML
2. Extract all CSS class selectors from `style.css`
3. Compute the set difference
4. Add missing CSS rules to `style.css`
5. Rebuild Docker image to serve the updated CSS
6. Restart container

### Docker Image Staleness Rule
Every file change (CSS, JS, templates, Python code) requires:
```bash
docker compose build <service> && docker compose up -d <service>
```
A `docker compose restart` alone does NOT pick up host file changes.
