# Feature Inventory Process

## Purpose
Identify all implemented features in a codebase — the prerequisite step before retroactive specification.

## Scan Sources

| Source | What it reveals |
|--------|----------------|
| `design/*.md` | Feature intent, data models, API specs |
| `app/routers/*.py` | API endpoints per module |
| `app/services/*.py` | Business logic per module |
| `app/templates/*.html` | UI screens per feature |
| `app/models/*.py` | Data entities |
| `design/prd_audit.md` | Implemented vs planned gap analysis |

## Feature Boundary Heuristics

1. **Router prefix** → Feature domain (e.g., `/api/v1/care/*` → Customer Care)
2. **Service module** → Feature scope (e.g., `garage_service.py` → Service Garage)
3. **Template group** → Feature screens (e.g., `hire.html`, `hire_detail.html` → Car Hiring)
4. **Design doc** → Feature name and intent (e.g., `garage_service_design.md`)

### Decision: One Feature or Two?

| Scenario | Decision |
|----------|----------|
| Same router prefix + service + template group | **One feature** |
| Same models but different routers/services | **Separate features** (e.g., vehicle browse vs configurator) |
| Sub-modules in same domain with shared lifecycle | **One feature** (e.g., service bookings + records + reminders) |
| Shared models across features | **Separate features** — shared models don't merge features |

## Output Format

```markdown
| # | Feature | Design Doc | Router | Service | Template | Status |
|---|---------|-----------|--------|---------|----------|--------|
| 001 | Authentication | README.md | auth.py | auth_service.py | signin/signup.html | ✅ |
| 002 | Vehicle Browse | — | vehicles.py | vehicle_service.py | browse, vehicle_detail | ✅ |
| 003 | Vehicle Configurator | — | (in vehicles.py) | vehicle_service.py | configurator.html | ✅ |
```

## Glory EV Feature Inventory (Example)

| # | Feature | Design Doc | Status |
|---|---------|-----------|--------|
| 001 | Authentication (JWT mock auth, login/register/refresh) | README.md | ✅ |
| 002 | Vehicle Browse (catalog, filters, detail, gallery) | — | ✅ |
| 003 | Vehicle Configurator (trim/color/wheels → order) | proceed_order.md | ✅ |
| 004 | Customer Profile (edit, password change) | — | ✅ |
| 005 | Orders & Checkout (proceed to order, deposit payment) | proceed_order.md | ✅ |
| 006 | Test Drive Bookings (create, list, cancel) | — | ⚠️ Partial |
| 007 | Customer Care (FAQs, support cases, enquiries) | customer_care.md | ✅ |
| 008 | Service Garage (bookings, records, feedback, gallery, reminders, invoices) | garage_service_design.md | ✅ |
| 009 | Car Hiring / Rental (plans, hire lifecycle, payment) | hiring_design.md | ✅ |
| 010 | Membership / Loyalty (tiers, points, rewards) | — | ✅ |
| 011 | Vehicle Fleet (vehicle units, status lifecycle) | vehicle_fleet.md | ✅ |
| 012 | Dashboard (landing page, quick actions) | — | ✅ |
