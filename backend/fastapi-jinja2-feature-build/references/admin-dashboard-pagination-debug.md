# Admin Dashboard Pagination Debug

## Session: 2026-06-14 — GloryEV Admin Dashboard Stabilization

### Problem Statement
All 7 admin list endpoints (customers, vehicles, vehicle-units, orders, bookings, payments, care-cases, service-records) had one or more of these failures:
1. Pagination returned identical items across pages (offset not applied)
2. 500 Internal Server Error on list endpoints
3. Status transition validation always failed

### Root Causes & Fixes

#### 1. Pagination Non-Determinism (ALL endpoints)
- **Cause:** All 104 customers, 2134 vehicle units, and other seed data share identical `created_at` timestamps (bulk-seeded). `ORDER BY created_at DESC` alone gives non-deterministic ordering.
- **Fix:** Added `.order_by(Model.id.asc())` as secondary sort key on every list query.
- **Special case:** `ServiceRecord` has no `created_at` — uses `date` column instead.

#### 2. `with_only_columns()` Mutation (paginator.py)
- **Cause:** Original paginator used `.subquery()` then `.with_only_columns()` which mutates the SQLAlchemy query object in place, losing the `.offset()` and `.limit()` state.
- **Fix:** Replaced with separate count query using `select(func.count()).select_from(query.subquery())` and item query using `select(*columns).select_from(query.subquery()).offset().limit()`.

#### 3. Model-Attribute Mismatches (vehicle units, service records)
- `Vehicle.name` → actually `Vehicle.brand` + `Vehicle.model` + `Vehicle.year` (no single `name` column)
- `VehicleUnit.delivery_eta` → actually `VehicleUnit.eta_date`
- `VehicleUnit.price` → actually `VehicleUnit.purchase_price`
- `VehicleUnit.region` → column doesn't exist (empty string placeholder)
- `ServiceRecord.created_at` → actually `ServiceRecord.date`

**Fix approach:** Use a helper method `_unit_to_dict()` that maps DB attributes to schema fields, avoiding direct attribute assumptions.

#### 4. Pydantic Empty String for Date Fields
- **Cause:** Code passed `""` (empty string) for `delivery_eta` field which expects `date` or `datetime`.
- **Error:** `datetime_from_date_parsing: Input should be a valid datetime or date, input is too short`
- **Fix:** Pass `u.eta_date` directly (None or date object), not `str(u.eta_date) if u.eta_date else ""`.

#### 5. Enum-to-String Comparison in Status Transitions
- **Cause:** `unit.status` returns `VehicleUnitStatus.DELIVERED` (Python enum). String comparison `"delivered" in valid_transitions["delivered"]` fails because enum key doesn't match.
- **Fix:** `old_status = str(unit.status).split(".")[-1].lower()` converts `VehicleUnitStatus.DELIVERED` → `"delivered"`.
- Also: assignment must use enum: `unit.status = VehicleUnitStatus[new_status.upper()]`.

#### 6. ORM Objects in Dict Returns
- **Cause:** Services returned raw ORM objects inside `{"items": [...]}` dict.
- **Fix:** Always call `.model_dump()` on each Pydantic schema instance before adding to dict list.

### Pagination Test Results (All Pass)
| Endpoint | Total | Page 1 | Page 2 | Page 3 |
|----------|-------|--------|--------|--------|
| Customers | 104 | 5 unique | 5 unique | 5 unique |
| Vehicle Units | 2134 | 5 unique | 5 unique | 5 unique |
| Orders | 6 | 5 unique | 1 unique | 0 |
| Bookings | 4 | 4 unique | 0 | 0 |
| Payments | 8 | 5 unique | 3 unique | 0 |
| Care Cases | 10 | 5 unique | 5 unique | 0 |
| Service Records | 6 | 5 unique | 1 unique | 0 |

### Key Takeaways for Future Admin/List Endpoints
1. **Always** add `.order_by(Model.id.asc())` as secondary sort — never rely on `created_at` alone
2. **Always** call `.model_dump()` on Pydantic schemas when returning dict lists
3. **Always** check actual model attributes with `grep "Mapped\[" app/models/<model>.py` before writing service code
4. **Always** convert enums to strings before comparing: `str(obj.status).split(".")[-1].lower()`
5. **Never** pass `""` for date/datetime fields — pass `None` or the actual value
