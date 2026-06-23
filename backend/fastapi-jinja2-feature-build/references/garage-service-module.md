# Garage Service Module — Multi-Entity Feature Pattern

## Context

Built for Glory EV Customer App (`/home/terry/workspace/projects/GloryEV_CustomerApp`). Demonstrates the pattern for building features that span multiple interrelated entities with complex workflows.

## Current Implementation Status (as of 2026-06-07)

**Backend: ~85% complete.** Models (6 new tables), schemas, service layer, and routers are fully implemented and wired in `main.py`. Frontend `garage.html` is a single tabbed page (not 6 separate templates) with inline JS that calls `/api/v1/garage/*` endpoints.

### What exists

| Component | Status |
|---|---|
| Design doc | ✅ `design/garage_service_design.md` — 721 lines |
| Models (6 new) | ✅ All 6 models + extended `service_record.py` |
| Schemas (6) | ✅ All Pydantic schemas |
| Service layer | ✅ `garage_service.py` — 746 lines, full CRUD |
| Routers (7) | ✅ All routers mounted under `/api/v1/garage/` |
| Frontend template | ✅ `garage.html` — 724 lines, tabbed UI with JS fetch calls |
| Nav link | ✅ "Garage" in `base.html` |

### What's missing

| Item | Severity |
|---|---|
| **Alembic migration** | 🔴 CRITICAL — No migration for the 6 new tables or `service_records` ALTER TABLE |
| Tests | 🔴 No test coverage for any garage endpoint or service method |
| Rate limiting | ⚠️ Garage endpoints lack `@limiter.limit(...)` decorators |
| Notification integration | ⚠️ Design specifies SMS/email/push but no wiring to Azure Communication Services |
| Payment integration | ⚠️ Invoice → Payment link designed but not connected to Stripe |
| Service type seed data | ⚠️ Catalog is empty; booking flow needs pre-populated service types |

### Code Bugs Found (session 2026-06-07)

1. **`list_public_feedback` missing join** — Filters by `ServiceRecord.type` but never joins `ServiceRecord`. The `category` filter silently does nothing.
2. **`complete_booking` null-safety** — `booking.service_type.name` used without null check. If FK points to a deleted type, `AttributeError` on `.name`.
3. **`list_public_feedback` category filter** — The query does `where(ServiceRecord.type == category)` without joining `ServiceRecord`.

## Design Approach

1. **Write the design first** — `design/garage_service_design.md` documents:
   - 7 business objects (tables) with full attribute specs
   - Entity relationship map
   - Complete API endpoint table (7 groups, 25+ endpoints)
   - 3 state machines (booking, record, invoice lifecycles)
   - Auto-workflow triggers (booking→record→invoice)
   - 5-phase implementation plan
   - Database migrations (CREATE TABLE + ALTER TABLE)

2. **Dependency order matters** — Tables with FK references must be created first:
   - Level 0: `service_types` (catalog, no internal FKs)
   - Level 1: `service_bookings` (FK → service_types, vehicles, users)
   - Level 2: `invoices` (FK → service_records)
   - Level 3: `service_feedback` (FK → service_records, service_bookings)
   - Level 4: `service_galleries` (FK → service_records)
   - Level 4: `service_reminders` (FK → service_types, vehicles, users)

3. **Extend existing `service_records`** — Add nullable FKs for `service_type_id`, `booking_id`, `invoice_id`. Backward compatible since nullable.

## Key Architectural Decisions

- **Separate `ServiceBooking` from existing `Booking`** — Test drive bookings ≠ service bookings. Different lifecycle, fields, and workflow.
- **Unified `GarageService` class** — Single service layer handles bookings, records, feedback, invoices, reminders.
- **Unified router grouping** — All endpoints under `/api/v1/garage/` via `APIRouter(prefix="/api/v1/garage")` in `main.py`. Individual routers for each entity.
- **Single-page frontend** — `garage.html` uses tabbed UI (Bookings, Records, Feedback, Invoices, Reminders, Gallery) with inline JS fetch calls to the API.
- **Auto-workflow** — `complete_booking()` orchestrates: booking status → record creation → invoice generation.

## Migration Strategy

Create **one** alembic migration that does BOTH:
1. Creates 6 new tables (`service_types`, `service_bookings`, `invoices`, `service_feedback`, `service_reminders`, `service_galleries`)
2. Alters `service_records` to add `service_type_id`, `booking_id`, `invoice_id`

**Order within migration:** Create catalog tables first, then transactional tables, then ALTER TABLE. This respects FK dependencies.

## Pitfalls to Watch

1. **Migration ordering** — `service_types` must exist before `service_bookings` (FK reference). Create catalog tables first.
2. **Nullable FKs on existing tables** — ALTER TABLE additions must be nullable to avoid NOT NULL violations on existing rows.
3. **State machine completeness** — Each status enum needs all valid transitions documented. Admin endpoints need `update_booking_status()` and `update_record_status()`.
4. **Auto-workflow idempotency** — `complete_booking()` should check if record already exists before creating to prevent duplicates on retry.
5. **Payment integration** — Service invoices must integrate with the existing `Payment` model and Stripe checkout. Reuse `payment_service.process_payment()`.
6. **Public feedback join bug** — When filtering public feedback by category, always JOIN the `ServiceRecord` table. A bare `where(ServiceRecord.type == ...)` without a join silently ignores the filter.
7. **`complete_booking` null-safety** — Always check `booking.service_type` for `None` before accessing `.name`. Use fallback: `booking.service_type.name if booking.service_type else "General Service"`.
