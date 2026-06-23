# Garage Service Build — Session Log

## Context
Building the "Garage Service" module for GloryEV CustomerApp (FastAPI + Jinja2).
Project: `/home/terry/workspace/projects/GloryEV_CustomerApp/mvp_output`

## Session Learnings

### 1. Enum Attribute Error — `ServiceStatus.PENDING`
- **Symptom:** API container crash loop with `AttributeError: type object 'ServiceStatus' has no attribute 'PENDING'`
- **Root cause:** Schema used `ServiceStatus.PENDING` as default, but the model enum only defines `SCHEDULED`, `IN_PROGRESS`, `COMPLETED`
- **Fix:** Changed to `ServiceStatus.SCHEDULED`
- **File:** `mvp_output/app/schemas/service_record.py` line 20

### 2. Rate Limiting Decorator Ordering
- **Problem:** After adding `@limiter.limit()` to garage routers, decorators were placed AFTER `@router.` and `async def` had wrong indentation
- **Fix:** Moved `@limiter.limit()` BEFORE `@router.` in all 7 router files
- **Rate limits:** GET = '20/minute', POST/PATCH/DELETE = '10/minute'
- **Files patched:** service_types.py, service_bookings.py, service_records.py, service_feedback.py, service_invoices.py, service_reminders.py, service_gallery.py
- **Verification:** `grep -B1 '@router\.' file.py | grep -c 'limiter.limit'` must equal `grep -c '@router\.' file.py`

### 3. Missing `auth` export from `dependencies.py`
- **Symptom:** `ImportError: cannot import name 'auth' from 'app.dependencies'`
- **Root cause:** `service_types.py` imports `auth` from `app.dependencies`, but `auth` is not defined/exported there
- **Status:** Blocker — API container still in restart loop
- **Fix needed:** Add `auth` to `dependencies.py` or change import source

### 4. Alembic Migration Execution
- **Pattern:** `docker exec mvp_output-api-1 alembic -c alembic/alembic.ini upgrade head`
- **Container state:** API was restarting due to import errors; needed rebuild after each code fix
- **DB access:** Postgres container `mvp_output-postgres-1` running on `mvp_output_default` network at IP `172.29.0.3`
- **Credentials:** `gloryev:gloryev_dev` (from `.env`)

## Files Modified This Session

| File | Change |
|------|--------|
| `app/schemas/service_record.py` | Fixed `ServiceStatus.PENDING` → `ServiceStatus.SCHEDULED` |
| `app/routers/service_types.py` | Moved `@limiter.limit()` before `@router.` (3 endpoints) |
| `app/routers/service_bookings.py` | Removed duplicate `@limiter.limit()` decorators, fixed order (7 endpoints) |
| `app/routers/service_records.py` | Added `@limiter.limit()` before `@router.` (5 endpoints) |
| `app/routers/service_feedback.py` | Moved `@limiter.limit()` before `@router.` (6 endpoints) |
| `app/routers/service_invoices.py` | Added `@limiter.limit()` before `@router.` (5 endpoints) |
| `app/routers/service_reminders.py` | Added `@limiter.limit()` before `@router.` (5 endpoints) |
| `app/routers/service_gallery.py` | Added `@limiter.limit()` before `@router.` (3 endpoints) |
| `scripts/seed_service_types.py` | Created seed script for 12 service types across 4 categories |
| `alembic/versions/004_add_garage_service.py` | Migration for 6 new tables + ALTER service_records |

## Blockers
- `auth` import error in `service_types.py` prevents API container from starting
- Migration not yet applied to DB
- Seed script not yet executed
