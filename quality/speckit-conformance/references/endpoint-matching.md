# Endpoint Matching & Gap Analysis

## Path Normalization

Spec endpoints and code endpoints use different param naming conventions. Normalize both before comparing.

```python
import re

def _normalize(path):
    """Strip trailing slash, normalize all {param} → {p}."""
    path = path.rstrip("/")
    return re.sub(r"\{[\w_]+\}", "{p}", path)
```

Examples:
- `/api/v1/vehicles/{vehicle_id}/units` → `/api/v1/vehicles/{p}/units`
- `/api/v1/bookings/{booking_id}` → `/api/v1/bookings/{p}`
- `/api/v1/orders/` → `/api/v1/orders`

## Route Discovery from Source

Read source files with regex — do NOT import the app (avoids DB/connection deps).

```python
import re

def _discover_routes(router_dir, prefix_map, main_py):
    routes = []
    for mod_name, prefix in prefix_map.items():
        rp = router_dir / f"{mod_name}.py"
        if not rp.exists():
            continue
        for raw in rp.read_text().splitlines():
            raw = raw.strip()
            m = re.match(r"@router\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)", raw)
            if m:
                full = prefix + "/" + m.group(2).lstrip("/")
                routes.append((m.group(1).upper(), full))
    # Also scan main.py for @app.get/...
    for raw in main_py.read_text().splitlines():
        raw = raw.strip()
        m = re.match(r"@app\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)", raw)
        if m:
            routes.append((m.group(1).upper(), m.group(2)))
    return routes
```

## Gap Categorization

When a spec endpoint is not found in code, categorize:

### 1. Genuine Gap
No similar endpoint exists in code. The spec declares something that needs to be built.

Example: `GET /api/v1/configurations/` — no `/configurations` router exists; configurator is under `/vehicles/{id}/configurator`.

### 2. Spec Inaccuracy
Code has a similar endpoint with a different path. Fix the spec to match the actual code.

Example: Spec says `PATCH /api/v1/bookings/{id}`, code has `POST /api/v1/bookings/{booking_id}/cancel`. The actual operation is cancel, not generic PATCH.

### 3. Sub-Path Variant
Code has a more specific path than the spec. The spec used a generic pattern but code implemented it differently.

Example: Spec says `PATCH /api/v1/garage/service/bookings/{id}`, code has `PATCH /api/v1/garage/service/bookings/{booking_id}/status`. The actual endpoint updates status, not the whole resource.

## Matching Algorithm

```python
def _match_endpoint(spec_method, spec_path, actual_routes):
    norm_routes = set((m, _normalize(p)) for m, p in actual_routes)
    return (spec_method, _normalize(spec_path)) in norm_routes
```

## Prefix Map Construction

Build from `main.py` `include_router` calls:

```python
# In main.py:
app.include_router(auth.router, prefix="/api/v1/auth")
# Maps to: "auth" → "/api/v1/auth"

# For garage sub-routers:
app.include_router(service_types_router, prefix="/api/v1/garage/service/types")
# Maps to: "service_types" → "/api/v1/garage/service/types"
```

## Common Pitfalls

1. **Trailing slashes**: `GET /api/v1/vehicles/` and `GET /api/v1/vehicles` are different in FastAPI. Always strip trailing slash during normalization.

2. **Param name differences**: `{id}`, `{vehicle_id}`, `{booking_id}` all normalize to `{p}`. Never compare raw param names.

3. **Method mismatches**: Spec says `PATCH`, code has `PUT`. These are different HTTP methods — treat as a genuine gap, not a match.

4. **Nested routes**: Code may have `/api/v1/bookings/{id}/cancel` while spec says `DELETE /api/v1/bookings/{id}`. The cancel endpoint IS a form of deletion but uses a different path. Categorize as sub-path variant.

5. **Admin vs customer endpoints**: Some routers have endpoints only accessible to admins. If spec is for customer app, admin endpoints should not be in the spec.
