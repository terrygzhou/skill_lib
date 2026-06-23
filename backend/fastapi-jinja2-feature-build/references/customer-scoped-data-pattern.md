# Customer-Scoped Data Pattern

## Context
GloryEV app refactored from `User`-centric to `Customer`-centric architecture. All business entities (orders, bookings, service records, invoices, etc.) must be scoped to a `Customer`, not a `User`.

## The Problem

The JWT `auth_data["sub"]` returns a **User UUID**, but all business tables have `customer_id` columns (FK to `customers`). Without a resolution layer, queries filter by the wrong ID and return empty results.

## The Solution: `get_customer_id` Dependency

```python
# app/dependencies.py
async def get_customer_id(
    auth_data: dict = Depends(get_auth_data),
    db: AsyncSession = Depends(get_db),
) -> str:
    user_id = UUID(auth_data["sub"])
    user = await db.get(User, user_id)
    if not user or not user.customer_id:
        raise HTTPException(status_code=401, detail="No linked customer")
    return str(user.customer_id)
```

## Routers — Replace `user_id` with `customer_id`

**Before:**
```python
@router.get("/")
async def list_records(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await service.list_user_records(user.id, db)
```

**After:**
```python
@router.get("/")
async def list_records(
    customer_id: str = Depends(get_customer_id),
    db: AsyncSession = Depends(get_db),
):
    return await service.list_customer_records(customer_id, db)
```

## Files Updated

### Models
All models with `user_id` attribute renamed to `customer_id`:
- `ServiceBooking`, `ServiceRecord`, `Order`, `Booking`, `Wishlist`, `ServiceFeedback`, `ServiceReminder`, `Invoice`, `ServiceGallery`

### Services
`garage_service.py` — bulk-replaced all `user_id` → `customer_id` (75 occurrences).

### Seed Scripts
- `seed_garage.py`: SQL changed from `SELECT id FROM users` to `SELECT id FROM customers`; all INSERTs use `customer_id`.
- `seed_byd.py`: Changed `user_id=user.id` to `customer_id=str(user.customer_id)`.
- `seed_all.py`: Added `Customer` creation, `user.customer_id` linking, and `customer_lookup` dict.

## Verification

```bash
# Check for orphaned records
docker compose exec -T mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "SELECT count(*) FROM service_records WHERE customer_id NOT IN (SELECT id FROM customers);"
# Expected: 0
```

## Key Lessons

1. **Attribute naming alignment:** Python ORM attribute must match DB column name. If the DB column is `customer_id`, use `customer_id` as the attribute — no `Column()` aliasing needed.
2. **Auth resolution:** JWT gives User ID → resolve to Customer ID via `User.customer_id`.
3. **Seed data:** Create `Customer` before dependent entities. Use `customer_lookup` dict for clean ID resolution.
4. **Test coverage:** Verify scoping with multi-customer tests: create 2 customers, seed data for both, login as customer 1, confirm only their records appear.