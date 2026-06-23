# Seed Script Patterns

## TRUNCATE + FK Cascade Handling

### Problem

`TRUNCATE table_name CASCADE` fails when:
- A table has a FK from another table that's **not** in the TRUNCATE list
- PostgreSQL requires ALL related tables to be in the same TRUNCATE statement

### Solution

```python
# In seed_all.py
trunc_tables = [
    "vehicle_units", "vehicle_images", "configurations",
    "orders", "order_items", "bookings",
    "payments", "service_records", "invoices",
    "service_bookings", "feedbacks", "support_cases", "case_messages",
    "enquiries", "wishlists",
    "hiring_plans", "hirings",
    "membership_rewards", "memberships",
    "customer_faqs", "customer_cases",
    # DO NOT include 'customers' — has FK from 'users' that can't be CASCADE'd
]

# TRUNCATE all related tables at once
await session.execute(text(
    f"TRUNCATE {', '.join(trunc_tables)} CASCADE RESTART IDENTITY"
))

# Handle customers separately — FK from users prevents CASCADE
await session.execute(text("DELETE FROM customers WHERE id NOT IN ("
    "SELECT customer_id FROM users WHERE customer_id IS NOT NULL)"))

# Clear SQLAlchemy unit-of-work cache
session.expunge_all()
```

### Key Rules

1. **`customers` must be handled with DELETE** — The `customers` table has FK from `users` that cannot be CASCADE'd in TRUNCATE. Use explicit DELETE with exclusion clause.
2. **`session.expunge_all()` after TRUNCATE** — SQLAlchemy's unit-of-work cache holds stale object references after TRUNCATE. Without `expunge_all()`, subsequent queries may return cached data or raise `ObjectNotLoadedError`.
3. **Verify table names exist** — Before TRUNCATE, verify all table names exist in the database. Non-existent tables cause `TRUNCATE` to fail silently or error out.
4. **Use `RESTART IDENTITY`** — Reset auto-increment sequences after TRUNCATE to ensure ID continuity.

## Verifying DB Tables

```python
async def list_tables(session):
    result = await session.execute(text("""
        SELECT tablename FROM pg_catalog.pg_tables 
        WHERE schemaname = 'public' ORDER BY tablename
    """))
    return [row[0] for row in result.fetchall()]
```

## Checking for Missing Parent Image URLs

When a 1:many relationship exists (e.g., `Vehicle` → `VehicleImage`), the parent's `image_url` must be explicitly set:

```python
# In seed script
for idx, vdata in enumerate(vehicle_data):
    img_path = IMAGE_MAP[idx]  # e.g., "/static/vehicles/byd-sealion-8.jpg"
    v = Vehicle(id=uuid.uuid4(), ..., image_url=img_path)  # ← CRITICAL
```

**Pitfall:** Creating `VehicleImage` records with valid paths does NOT automatically set `Vehicle.image_url`. The template/API reads `v.image_url` directly — if NULL, images won't render.

### Verification Query

```sql
SELECT count(*) FROM vehicles WHERE image_url IS NULL;
-- Should return 0
```
