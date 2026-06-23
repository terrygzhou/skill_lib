# P1 Backlog Fix & Audit Patterns

When working through P1 backlog items in the GloryEV project, use this checklist to verify what actually needs fixing vs. what's already done.

## Audit Logging — Read-Only vs Mutation Services

**Backlog items often claim "X service lacks audit logging" but the service is read-only.** Before adding audit code, verify whether the service actually mutates data.

```bash
# Check which admin services have audit logging
for f in mvp_output/app/admin/services/*.py; do
    if grep -q 'log_change' "$f"; then
        echo "✓ $(basename $f)"
    else
        echo "✗ $(basename $f)"
    fi
done

# For those WITHOUT audit, check if they have any mutations
for f in <missing services>; do
    if grep -q 'update\|delete\|\.update\|\.delete' "$f"; then
        echo "✗ $(basename $f) (has mutations, needs audit)"
    else
        echo "  $(basename $f) (read-only, no audit needed)"
    fi
done
```

**Rule:** Only services that do `session.add()`, `session.delete()`, or attribute mutations on ORM objects need audit logging. Read-only services (list, get, detail, search) do NOT.

## OpenTelemetry — Already Active

**Both apps already have OTel wired up:**
- Customer app: `instrument_app(app)` in `main.py:56` with try/except
- Admin app: `instrument_app(app)` in `admin/main.py:36`
- `app/utils/otel.py` — shared module, guarded by `OTEL_ENABLED` env var
- `app/admin/utils/otel.py` — re-exports from shared module for import compatibility
- `.env.uat` has `OTEL_ENABLED=false`, `OTEL_SERVICE_NAME`, `OTEL_SERVICE_NAME_ADMIN`, `OTEL_ENDPOINT`

**Backlog items 014-B3 through 014-B5 are all ALREADY DONE.** Do not re-implement. To activate, set `OTEL_ENABLED=true` in `.env.uat` and restart.

## Prometheus Metrics — Already Active

Both `app/middleware.py` and `app/admin/middleware.py` have `Counter`, `Histogram`, `Gauge` imports with `.inc()` and `.observe()` calls. Admin middleware imports from `app.admin.routers.metrics`. Both `app/routers/metrics.py` and `app/admin/routers/metrics.py` provide the `/metrics` endpoint.

## Frontend-Backend URL Mismatch Pattern

**Common pattern:** Frontend calls `/api/v1/vehicles/finance-comparison` but backend endpoint is `/vehicles/finance-calculator`.

```bash
# Find URL mismatches — search frontend for API paths
grep -n 'fetch.*\(/api/v1/.*\)' mvp_output/app/templates/*.html

# Cross-reference against backend routers
grep -n '@router\.\(get\|post\|put\|delete\)' mvp_output/app/routers/*.py
```

**Fix:** Always check the actual backend endpoint path before assuming the frontend is correct. Backend route definitions in `@router` decorators are authoritative.

## Cart Feature Scaffolding Pattern

When adding a new feature with session-scoped state (cart, wishlist, etc.):

1. **Model** — `app/models/<feature>.py` with `customer_id` FK, optional config fields
2. **Schema** — `app/schemas/<feature>.py` with `Create`, `Response`, `Item` classes
3. **Service** — `app/services/<feature>_service.py` singleton with add/get/clear methods
4. **Router** — `app/routers/<feature>.py` with `APIRouter(prefix="/api/v1/<feature>")`
5. **Template** — `app/templates/<feature>.html` extending `base.html`
6. **Wire up** — add to `app/schemas/__init__.py` exports, `app/routers/__init__.py` exports, and `main.py` imports + `include_router()`

## Test Drive Form — Already Fixed

The `loadTestDriveModal()` function in `vehicle_detail.html` was already calling `/api/v1/bookings/slots` with the correct body `{vehicle_id, dealership, date, time_slot, notes}`. The test drive DOM containers (`#test-drive-section`, `#test-drive-root`) exist at lines 26-28.

## Dealership Endpoint — Fallback Pattern

When no `dealerships` table exists, return a hardcoded list from the endpoint:

```python
@router.get("/{vehicle_id}/dealerships", response_model=List[dict])
async def get_dealerships(vehicle_id: str, db: AsyncSession = Depends(get_db)):
    return [
        {"id": "melbourne", "name": "Glory EV Melbourne", "location": "Melbourne, VIC"},
        {"id": "brisbane", "name": "Glory EV Brisbane", "location": "Brisbane, QLD"},
        {"id": "sydney", "name": "Glory EV Sydney", "location": "Sydney, NSW"},
    ]
```

## Checkout Page Pattern

When building a checkout page from cart data:

1. **Template** — `checkout.html` extending `base.html` with:
   - Cart review section fetching from `/api/v1/cart/`
   - Delivery details form (name, email, phone, address, notes)
   - Place Order button that reads cart items, builds `order` body, POSTs to `/api/v1/orders/`, then clears cart
2. **Route** — Add `@app.get("/checkout", response_class=HTMLResponse)` in `main.py`
3. **JS pattern** — Load cart on page load, disable form if cart empty, on submit build `orderData` from cart item fields (`vehicle_id`, `trim`, `config`, `total_price`), POST to orders, clear cart on success, redirect to `/orders`
4. **Always auth-guard:** Check `localStorage.getItem('access_token')` at top of script, redirect to `/signin` if missing

## Backlog Update Discipline

After completing P1 fixes, update `build/backlog.md` immediately:
- Remove completed P1 rows from their section tables
- Add `*(P1 items X completed YYYY-MM-DD)*` note per section
- Update summary counts at bottom (P1 count → 0, recalculate total)
- Do NOT add completed items to a separate "done" section — just remove them

**Lesson learned:** Delegating multi-file edits to subagents hits max iteration limits before completing. For complex cross-file changes (router + service + template + schema + main.py wiring), prefer direct edits over subagent delegation. Subagents work best for:
- Single-file CSS or template changes
- Research/gathering tasks
- Independent features that don't require coordination across 4+ files

## Stale `.py.new` References in Backlog

**Backlog items often reference `.py.new` files that never materialized.** Always verify on disk before assuming code exists:

```bash
cd mvp_output && find . -name "*.py.new" -type f | wc -l
```

If this returns `0`, the backlog references are stale. The code was planned but never written — you'll need to implement from scratch. Never trust backlog descriptions of `.py.new` files as authoritative; always verify with `find` or `ls`.

## Batch Multi-File Edits via `execute_code`

**Pattern:** For backlog runs touching 5+ files, use `execute_code` Python scripts with `pathlib` for batch edits. This avoids subagent iteration limits and lets you verify syntax before deploying.

```python
from pathlib import Path
BASE = Path("/path/to/mvp_output/app")

# Read, modify, write multiple files in one script
service = BASE / "services/membership_service.py"
content = service.read_text()
# ... insert method before instantiation line ...
service.write_text(content)

# Verify all files at once
import ast
for f in ['services/x.py', 'routers/y.py']:
    ast.parse((BASE / f).read_text())
    print(f'OK: {f}')
```

**Always run `import ast; ast.parse(file.read())` on every modified file before Docker rebuild.** Catches `IndentationError` early instead of waiting for container crash loop.
