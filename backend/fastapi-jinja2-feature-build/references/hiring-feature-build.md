# Hiring Feature Build — Session Reference

## Date
2026-06-11

## Feature
Car rental/hiring feature for Glory EV Customer App. Full-stack build with models, schemas, services, routers, templates, and tests.

## Key Learnings

### 1. SQLAlchemy ambiguous join — `.select_from()` fix
When `select().join()` can't determine join direction:
```python
# WRONG — ambiguous join
count_q = select(func.count()).join(Vehicle, VehicleUnit.vehicle_id == Vehicle.id)

# CORRECT — explicit left side
count_q = select(func.count()).select_from(VehicleUnit).join(Vehicle, VehicleUnit.vehicle_id == Vehicle.id)
```
Applies to both count query and main query in paginated list methods.

### 2. Decimal × float in service methods
`Numeric(p,s)` columns return `Decimal`. Arithmetic with floats crashes.
```python
# Service method
weekly_rate = float(plan.weekly_rate)  # Cast first
discount_pct = float(plan.discount_gold) if plan.discount_gold else 0.0
discounted_rate = weekly_rate * (1 - discount_pct / 100)
```

### 3. Enum `.value` for `.in()` queries
```python
hireable_statuses = [VehicleUnitStatus.DELIVERED.value, VehicleUnitStatus.ALLOCATED.value]
q = q.where(VehicleUnit.status.in_(hireable_statuses))
```

### 4. Async test fixtures
```python
@pytest_asyncio.fixture
async def async_client(session):
    from httpx import AsyncClient, ASGITransport
    from app.main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

### Test strategy: service layer > API layer
- **Model tests** — Direct ORM on `session` (create, FK, constraints)
- **Service tests** — `ServiceMethod()` with `session` (pricing, lifecycle)
- **API tests** — `async_client` for endpoint wiring only
- **Integration tests** — Full workflow (create → transition → cancel)
- Tests 1-2 cover 90% of business logic without auth complexity

### UAT workflow (Phase 3.5)
After Phase 3 wiring, before Phase 4 deployment:
1. **Test case doc** — `design/<feature>_test_cases.md` (70+ cases, TC ID + Given/When/Then)
2. **Execute** — `pytest -v --tb=short`, capture pass/fail
3. **UAT report** — `tests/uat_output.md` (pass/fail table, bug log, seed validation, sign-off)
4. **Pre-existing isolation** — Document pre-existing failures to prevent false attribution

### Complete build order
Model → Schema → Service → Router → Template → Test → UAT → Deploy

### Phase 3.5: Testing & UAT
7.  **Unit tests** — `pytest` with model/service/API tests. 30+ tests. Target 90%+ coverage.
8.  **Test case doc** — `design/<feature>_test_cases.md` with TC ID + Given/When/Then.
9.  **UAT report** — `tests/uat_output.md` with pass/fail table, bug log, seed validation.
10. **Pre-existing isolation** — Document pre-existing failures separately to prevent false attribution.

### Phase 4: Deployment
11. **Rebuild** — `docker compose up -d --build api` to pick up code changes.

### Registration checklist (commonly missed)
- [ ] `models/__init__.py` imports new models
- [ ] `schemas/__init__.py` imports new schemas
- [ ] `main.py` imports and registers router
- [ ] `conftest.py` imports models (creates tables) + fixtures
- [ ] Bidirectional relationships on BOTH models
- [ ] `dependencies.py` exports all auth dependencies used by router
- [ ] `schemas/__init__.py` exports all schemas used by router
- [ ] `conftest.py` has backward-compatible `TestSessionLocal` alias

### 7. Complete build order
Model → Schema → Service → Router → Template → Test → UAT → Deploy
Each step depends on the previous. Register at each step.

### Phase 3.5: Testing & UAT
9.  **Unit tests** — `pytest` with model/service/API tests. Target 90%+ coverage.
10. **Test case doc** — `design/<feature>_test_cases.md` with Given/When/Then format.
11. **UAT report** — `tests/uat_output.md` with pass/fail table, bug log, seed validation.
12. **Pre-existing isolation** — Document which failures existed BEFORE this feature.

### Phase 4: Deployment
13. **Rebuild** — `docker compose up -d --build api` to pick up code changes.
- `mvp_output/app/schemas/hiring.py` — 180 lines
- `mvp_output/app/services/hiring_service.py` — 295 lines
- `mvp_output/app/routers/hiring.py` — 220 lines
- `mvp_output/app/templates/hire.html` — 240 lines
- `mvp_output/tests/test_hiring.py` — 680 lines (37 tests)
- `mvp_output/tests/conftest.py` — +30 lines (fixtures)

## Test Results
37/37 passing (1.02s)
- 10 model tests
- 17 service tests
- 8 API tests
- 2 integration tests

## Model Reuse Pattern
- `Customer` — `hiring.customer_id` FK (bidirectional: `customer.hirings`)
- `VehicleUnit` — `hiring.vehicle_unit_id` FK
- `Vehicle` — join for hireable listing
- `Membership` — lookup tier → discount %
- `Document` — secondary ID uploads (reuse)
- `Payment` — payment lodgement (reuse)

### Enum comparison in service methods
When filtering by enum values in service methods, compare `.value` strings:
```python
# CORRECT — .value gives the string stored in DB
if unit.status == VehicleUnitStatus.AVAILABLE.value:
    ...
# WRONG — compares str column to enum member
if unit.status == VehicleUnitStatus.AVAILABLE:  # str != VehicleUnitStatus
```

### Test fixture: auth dependency override
When testing endpoints that require authentication, `conftest.py` must override auth dependencies to return a test user:
```python
# Override auth dependency in tests
app.dependency_overrides[get_current_user] = lambda: test_user
app.dependency_overrides[get_customer_id] = lambda: str(test_user.customer_id)
```
- **Pitfall** — Legacy test imports `TestSessionLocal` from `conftest.py`. If you remove it, legacy tests crash. Add `TestSessionLocal = sessionmaker(...)` alias and note it's for backward compatibility.
- **Pitfall** — Test auth override requires both `get_current_user` AND `get_customer_id`. Missing `get_customer_id` override causes `Depends(None)` errors (phantom `kw` param).

### Seed data: standalone vs master script
- **Standalone seed** — Idempotent: check-if-exists, skip if present. For targeted dev seeding.
- **Master seed** — Destructive: TRUNCATE CASCADE + recreate. For full env resets.
- **Seed script portability** — Use `sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))` so scripts run from any directory.
- **Seed validation** — After seeding, verify: entity counts, discount amounts, membership tier alignment.

### conftest.py backward compatibility
Legacy tests import `TestSessionLocal` from `conftest.py`. If you remove it, legacy tests crash with `ImportError`. Add `TestSessionLocal = async_sessionmaker(...)` alias for backward compatibility.

### Enum comparison gotcha in service methods
```python
# DB stores status as VARCHAR (enum.value). When comparing in Python:
unit.status == VehicleUnitStatus.AVAILABLE.value  # CORRECT — compares str to str
unit.status == VehicleUnitStatus.AVAILABLE  # WRONG — compares str to Enum member
```

### conftest.py backward compatibility
Legacy tests import `TestSessionLocal` from `conftest.py`. If you remove it, legacy tests crash with `ImportError`. Add a `TestSessionLocal = async_sessionmaker(...)` alias and document it's for backward compatibility only.

### Navigation menu update pattern
Replace deprecated nav items (e.g., "Bookings" → "Hire") in `base.html`. Place new items in logical order. Link to feature route.

### UAT workflow (test case doc → execution → report)
1. **Test case doc** — `design/<feature>_test_cases.md` with TC IDs, Given/When/Then.
2. **Execute** — Run automated tests, capture pass/fail.
3. **UAT report** — `tests/uat_output.md` with pass/fail table, bug log, seed validation, pre-existing failure tracking.
4. **Pre-existing isolation** — Note which failures existed before the feature. Prevents false attribution.

### conftest.py backward compatibility
Add `TestSessionLocal = async_sessionmaker(None, expire_on_commit=False)` alias for legacy tests that import it.

### Pricing snapshot pattern
All pricing fields calculated ONCE at creation. Snapshot prevents plan template changes from altering existing records. Use `Decimal(str(float_value))` — never store raw floats.

### UAT workflow
1. **Test case doc** — `design/<feature>_test_cases.md` with 70+ cases, TC ID + Given/When/Then
2. **Execute** — `pytest -v --tb=short`, capture pass/fail
3. **UAT report** — `tests/uat_output.md` with pass/fail table, bug log, seed validation, sign-off
4. **Pre-existing isolation** — Document failures existing BEFORE feature; prevent false attribution

### UAT report structure
```markdown
# UAT Report — <Feature>
## Test Summary
| Category | Pass | Fail |
|----------|------|------|
| Model | X | 0 |
| Service | X | 0 |
| API | X | 0 |
| Integration | X | 0 |
| **Total** | **X** | **0** |

## Bug Log
| ID | Severity | Status |
|----|----------|--------|
| B-001 | Info | Known (pre-existing) |

## Seed Data Validation
| Entity | Expected | Actual | Status |
|--------|----------|--------|--------|
| Plans | 4 | 4 | ✅ |

## Sign-Off
- [ ] All tests passing
- [ ] Seed data valid
- [ ] Known issues documented
```

### Pre-existing failure isolation
Before UAT, run the full test suite and document which failures existed BEFORE the feature. This prevents false attribution in UAT reports. Track known failures separately (e.g., `B-001: vehicle_service.py syntax` — pre-existing, not related to hiring feature).