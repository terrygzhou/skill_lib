# Browse Page Filter Fixes

**Session:** June 8, 2026 — GloryEV CustomerApp browse page

## Problems Identified

1. **Brand dropdown empty** — `/api/v1/vehicles/brands` returned 500 because `/{vehicle_id}` was defined before `/brands` in `vehicles.py`, causing `"brands"` to be parsed as a UUID.

2. **Price filter not updating the page** — Frontend JS didn't re-fetch the vehicle list when the price range changed.

3. **Drivetrain filter missing** — No `fwd` option in the drivetrain dropdown, even though the DB has `fwd`, `rwd`, and `awd` values.

## Fixes Applied

### Fix 1: Route ordering in `app/routers/vehicles.py`

```python
# Moved /brands BEFORE /{vehicle_id}
@router.get("/brands")
@router.get("/drivetrains")
@router.get("/{vehicle_id}")  # parameterized route LAST
```

### Fix 2: Price filter JS in `browse.html`

```javascript
// On price range change, re-fetch vehicles with min_price/max_price query params
function onPriceChange() {
    const minPrice = document.getElementById('min-price').value;
    const maxPrice = document.getElementById('max-price').value;
    const params = new URLSearchParams();
    if (minPrice) params.set('min_price', minPrice);
    if (maxPrice) params.set('max_price', maxPrice);
    fetch(`/api/v1/vehicles/?${params}`).then(...);
}
```

### Fix 3: Drivetrain dropdown

```html
<option value="fwd">FWD</option>
<option value="rwd">RWD</option>
<option value="awd">AWD</option>
```

## Root Causes

- **Route ordering:** FastAPI matches routes top-to-bottom. Parameterized routes defined first will capture all requests, including literal paths.
- **JS filter logic:** The browse page JS needed to send specific query parameters (`brand`, `min_price`, `max_price`, `drivetrain`) and re-render the vehicle list.
- **Incomplete dropdown options:** The form didn't include all drivetrain values present in the DB.

## Rule

1. **Route ordering:** Always define literal-path routes (`/brands`, `/drivetrains`) before parameterized routes (`/{vehicle_id}`).
2. **Filter JS:** Frontend filters must send query parameters to the API and re-render the DOM with the filtered results.
3. **Dropdown completeness:** Form `<select>` options must cover all distinct values in the DB column. Verify with `SELECT DISTINCT <column> FROM <table>`.

## Verification

```bash
# Test brand endpoint
curl -s http://localhost:8010/api/v1/vehicles/brands | jq .
# Expected: ["BYD"]

# Test price filter
curl -s "http://localhost:8010/api/v1/vehicles/?price_max=45000" | jq '. | length'
# Expected: 5 vehicles

# Test drivetrain filter
curl -s "http://localhost:8010/api/v1/vehicles/?drivetrain=awd" | jq '. | length'
# Expected: 10 vehicles
```
