# FK Integrity Validation — Post-Seed Reference

## Context
Session: GloryEV Customer App — comprehensive seed validation across 22 tables.

## Problem
After seeding, row counts alone don't guarantee relationship integrity. Orphaned records (FK pointing to non-existent parents) silently break API queries and cause 500 errors.

## Approach
Write async validation script that checks every FK relationship. Run inside the container via `docker exec` for direct DB access.

### Validation Script Pattern
```python
"""Seed data FK integrity validation."""
import asyncio
from sqlalchemy import text
from app.database import async_session_factory

checks = [
    # Required FK: LEFT JOIN + IS NULL
    ("orders.customer_id → customers",
     "SELECT count(*) FROM orders o LEFT JOIN customers c ON o.customer_id = c.id WHERE c.id IS NULL"),

    # Nullable FK: WHERE NOT NULL AND NOT EXISTS
    ("vehicle_units.customer_id → customers (nullable OK)",
     "SELECT count(*) FROM vehicle_units vu WHERE vu.customer_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM customers c WHERE c.id = vu.customer_id)"),

    # Bidirectional check
    ("users.customer_id → customers (back-pointer)",
     "SELECT count(*) FROM users u LEFT JOIN customers c ON c.id = u.customer_id WHERE c.id IS NULL AND u.customer_id IS NOT NULL"),
]

async def main():
    all_ok = True
    for label, query in checks:
        async with async_session_factory() as session:
            result = await session.execute(text(query))
            orphaned = result.scalar()
        if orphaned:
            print(f"  FAIL: {label}: {orphaned} orphan(s)")
            all_ok = False
        else:
            print(f"  PASS: {label}")
    print(f"Result: {'ALL PASS' if all_ok else 'SOME FAILED'}")

if __name__ == "__main__":
    asyncio.run(main())
```

### Complete Check Template (GloryEV schema)
24 checks covering all tables:
- `customers.user_id → users` (note: customers has no user_id — one-way: users.customer_id → customers)
- `orders.customer_id`, `order_items.order_id`, `order_items.configuration_id`, `payments.order_id`
- `vehicle_units.vehicle_id`, `vehicle_units.customer_id`, `vehicle_units.order_id`
- `configurations.vehicle_id`, `vehicle_images.vehicle_id`
- `service_bookings.customer_id`, `service_bookings.service_type_id`
- `service_records.vehicle_unit_id` (nullable), `invoices.vehicle_unit_id` (nullable)
- `memberships.customer_id`, `membership_rewards.membership_id`, `membership_rewards.user_id`
- `care_cases.customer_id`, `care_enquiries.customer_id`
- `bookings.customer_id`, `wishlists.customer_id`, `wishlists.vehicle_id`
- `service_feedback.vehicle_unit_id` (nullable), `service_reminders.vehicle_unit_id` (nullable)
- `orders.vehicle_unit_id` (nullable)
- `users.customer_id → customers` (back-pointer)

### Container Deployment
```bash
# Deploy validation script to container
docker cp /path/to/validate_fk.py mvp_output-api-1:/app/seed/scripts/validate_fk.py
# Run inside container
docker exec mvp_output-api-1 python /app/seed/scripts/validate_fk.py
```

### Key Constraints
- **Run inside container** — connects to PostgreSQL via Docker network. Host cannot reach container DB port directly.
- **Script is async** — uses `asyncio.run(main())` to run async DB queries synchronously.
- **Result: zero orphans** — any orphaned record is a seed bug, not a DB issue.
- **idempotent** — can run multiple times safely, no side effects.

### Lessons Learned
1. `Depends(None)` in FastAPI creates phantom `kw` query param → 422 error on ALL protected endpoints. Replace with `Depends(get_db)`.
2. Validation must happen AFTER seeding completes, BEFORE declaring success.
3. FK checks are more reliable than row counts — a table can have correct row count but broken relationships.
