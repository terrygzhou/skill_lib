# Customer Model Refactoring: User → Customer Scoping

## Background

The app originally used `User` as the central identity. The refactoring introduced `Customer` as the business identity, with `User` entities serving as login accounts that link to a single `Customer` (1:N relationship).

## Architecture

```
User (login account) 1 → N Customer (business identity)
Customer 1 → N {Orders, Bookings, ServiceRecords, Invoices, ...}
```

## Migration Steps Performed

1. **Model changes:** All business entity models updated to use `customer_id` instead of `user_id`.
2. **Service layer:** `garage_service.py` bulk-replaced 75 `user_id` → `customer_id`.
3. **Router layer:** Updated 6 routers to use `Depends(get_customer_id)` dependency.
4. **Auth dependency:** Created `get_customer_id` in `dependencies.py` to resolve `auth_data["sub"]` (User UUID) → `User.customer_id`.
5. **Seed scripts:** 
   - `seed_all.py`: Added `Customer` creation for each `User`, linked via `user.customer_id`.
   - `seed_garage.py`: Changed SQL from `SELECT id FROM users` to `SELECT id FROM customers`.
   - `seed_byd.py`: Changed `user_id=user.id` to `customer_id=str(user.customer_id)`.

## Verification

```bash
# Check for orphaned records in all business tables
docker compose exec -T mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "
    SELECT 'service_records' AS tbl, count(*) FROM service_records WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'service_bookings', count(*) FROM service_bookings WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'invoices', count(*) FROM invoices WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'service_feedback', count(*) FROM service_feedback WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'service_reminders', count(*) FROM service_reminders WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'orders', count(*) FROM orders WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'bookings', count(*) FROM bookings WHERE customer_id NOT IN (SELECT id FROM customers)
    UNION ALL
    SELECT 'wishlists', count(*) FROM wishlists WHERE customer_id NOT IN (SELECT id FROM customers);
  "
```

## Result

All tables returned **0 orphaned records** — every business entity is linked to a valid customer.

## Test Coverage

Created `tests/test_customer_scoped_data.py` with 8 tests:
- Test customer isolation (customer 1 sees only their records)
- Test customer 2 sees only their records
- Test unauthenticated requests return 401
- Test admin can see all records
- Test CRUD operations scoped to customer