# Hire Page: Vehicle Images and Progress Stepper (Session Log)

## Date
2026-06-12

## Problem
The hire page (`/hire`) needed:
1. Real vehicle images from `/static/vehicles/` instead of gradient placeholders
2. "How It Works" section as a progress stepper view instead of list view
3. Hire detail page (`/hire/{unit_id}`) to work without "Network Error"

## Root Causes

### Vehicle images not loading
All vehicle records had `image_url: null` in the DB. The hire page template used `image_url` to set `background-image: url(...)`, but since all values were `null`, the fallback showed brand-colored gradients with emoji icons.

### Progress stepper as list view
The original "How It Works" section used grid of step cards instead of a horizontal progress stepper with connectors.

### Network Error on detail page
`main.py` route rendered `vehicle_detail.html` instead of `hire_detail.html` — template file mismatch.

## Fixes

### 1. Vehicle image URL population
Created `scripts/update_vehicle_images.py` to update vehicle records:
```python
model_image_map = {
    'Apex': '/static/vehicles/byd-sealion-7.jpg',
    'Aura': '/static/vehicles/byd-seal.jpg',
}
# Bulk update: UPDATE vehicles SET image_url = '...' WHERE model = '...'
```

Deployed to container:
```bash
docker cp scripts/update_vehicle_images.py mvp_output-api-1:/app/scripts/
docker exec mvp_output-api-1 python3 /app/scripts/update_vehicle_images.py
```

Result: `GET /api/v1/hire/vehicles/` returns `image_url` values for all vehicles.

### 2. Progress stepper implementation
**List page (`hire.html`):**
- Added horizontal progress stepper with 4 steps: Browse → Apply → Pick Up → Drive
- Connected by gradient lines with step badges (48px circles)
- Mobile responsive: stacks vertically

**Detail page (`hire_detail.html`):**
- Wizard stepper with 5 steps: Vehicle → Plan → Details → Payment → Confirmation
- Active step tracking via `currentStep` variable
- Step validation before advancing
- Plan selection cards with `selected` state

### 3. Detail page route fix
Updated `main.py`:
```python
# Before: wrong template name
return templates.TemplateResponse(
    request=request, name="vehicle_detail.html",
    context={"request": request, "hiring_id": hiring_id},
)

# After: correct template name
return templates.TemplateResponse(
    request=request, name="hire_detail.html",
    context={"request": request, "hiring_id": hiring_id},
)
```

## Key Learnings

### Route template name mismatch
When creating a new template file (`hire_detail.html`), the `main.py` route must reference the exact filename. A mismatch causes 500 error or blank page. The route path (`/hire/{id}`) doesn't affect which template renders — only `name=` matters.

### Vehicle image loading pattern
1. Static images in `/static/vehicles/` served at `/static/vehicles/<filename>`
2. DB records need `image_url` populated (e.g., `/static/vehicles/byd-sealion-7.jpg`)
3. API returns `image_url` in vehicle listing
4. Frontend uses `background-image: url('${v.image_url}')` with gradient fallback
5. If `image_url` is null, frontend shows brand-colored gradients + emoji

### Progress stepper CSS pattern
- **Horizontal list:** `display: flex` with `gap: 0`, connectors via `::after`
- **Wizard:** State-driven with `classList.toggle('completed')`, `classList.toggle('active')`
- **Responsive:** `@media (max-width: 768px)` stacks vertically with `flex-direction: column`

### Stepper step sizes
| Type | Icon size | Label | Use case |
|---|---|---|---|
| Info (How It Works) | 48px | Large | Marketing/informational pages |
| Wizard (Application) | 36px | Small | Multi-step forms |

## Files Modified
- `app/templates/hire.html` — Added progress stepper, vehicle images
- `app/templates/hire_detail.html` — Created wizard stepper, application form
- `app/main.py` — Fixed template name for detail route
- `scripts/update_vehicle_images.py` — Bulk image URL updater

## Test Results
- 37/37 tests passing (1.01s)
- Hire list page: 6 vehicles with images, filters, pagination
- Hire detail page: Wizard with 5 steps, plan selection, application form
- Progress stepper: Horizontal on desktop, vertical on mobile
