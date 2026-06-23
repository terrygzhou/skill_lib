# SQLAlchemy Async: TRUNCATE + Raw SQL Seeding

## Problem

You need to seed test data into a database that may already have partial/old data. ORM sessions get stale after TRUNCATE — object IDs become `None`.

## Anti-Pattern (fails)

```python
# ❌ FAILS: Create ORM objects → TRUNCATE → flush
vehicles = [Vehicle(brand=b, model=m, price=p) for b,m,p in data]
await db.execute(text("TRUNCATE TABLE vehicles RESTART IDENTITY CASCADE"))
for v in vehicles:
    db.add(v)  # v.id is now None → NOT NULL violation!
await db.commit()
```

## Correct Pattern: TRUNCATE CASCADE + raw SQL

```python
from sqlalchemy import text
from uuid import uuid4
from decimal import Decimal

# 1. Clear ALL related tables atomically (handles FK constraints)
await db.execute(text(
    "TRUNCATE TABLE order_items, orders, payments, bookings, "
    "service_records, wishlists, documents, configurations, "
    "vehicles, users RESTART IDENTITY CASCADE"
))
await db.commit()

# 2. Insert via raw SQL with explicit UUIDs
for brand, model, price in vehicles_data:
    vid = str(uuid4())
    await db.execute(text("""
        INSERT INTO vehicles (id, brand, model, price, is_active, created_at)
        VALUES (:id, :brand, :model, :price, true, NOW())
    """), {"id": vid, "brand": brand, "model": model, "price": Decimal(str(price))})

# 3. Insert related records referencing the UUIDs
for vid, configs in configurations_data.items():
    for config in configs:
        cid = str(uuid4())
        await db.execute(text("""
            INSERT INTO configurations (id, vehicle_id, colour, engine, battery_kwh, ...)
            VALUES (:id, :vehicle_id, :colour, :engine, :battery_kwh, ...)
        """), {"id": cid, "vehicle_id": vid, ...})

await db.commit()
```

## Key Rules

1. **Always use TRUNCATE ... CASCADE** — handles foreign key order atomically. Individual `Table.delete()` is fragile with circular deps.
2. **Always use raw SQL after TRUNCATE** — ORM session objects are stale. Generate UUIDs explicitly with `uuid4()`.
3. **Use `Decimal(str(price))`** — never `Decimal(price)` when price is already a float (precision loss).
4. **Run INSIDE the Docker container** — set `PYTHONPATH=/app` so project modules resolve.
5. **`session.flush()` ≠ `session.commit()`** — `flush()` only buffers changes. If you use `flush()` and the context exits without `commit()`, all data is rolled back. Always end with `await session.commit()`.

## Pitfall: flush() vs commit() in Async Sessions

AI-generated seed scripts commonly use `session.flush()` at the end, which is insufficient. `flush()` pushes SQL to the transaction buffer but does NOT commit. When the `async_session` context manager exits, it rolls back uncommitted transactions — your seed data disappears.

```python
# ❌ FAILS silently — data is flushed but rolled back on context exit
async with async_session_factory() as session:
    for obj in objects:
        session.add(obj)
    await session.flush()  # ← Buffered, NOT persisted
# ← Context exits → ROLLBACK → data gone!

# ✅ Correct — explicit commit
async with async_session_factory() as session:
    for obj in objects:
        session.add(obj)
    await session.commit()  # ← Persisted
```

**Symptom**: Seed script runs successfully with no errors, prints "seeded X records", but `SELECT count(*)` returns 0.

## Pitfall: Model-Migration Column Size Drift

Auto-generated Alembic migrations can create columns with sizes that don't match the SQLAlchemy model. Happens when migrations are generated from stale models or string lengths are inferred from defaults.

**Symptom**: `DataError: value too long for type character varying(N)` — e.g. `time_slot` defined as `String(50)` in model but migration created `VARCHAR(10)`, so `"10:00-11:00"` fails.

**Fix**:

```sql
SELECT column_name, character_maximum_length
FROM information_schema.columns
WHERE table_name = 'bookings'
ORDER BY ordinal_position;

ALTER TABLE bookings ALTER COLUMN time_slot TYPE VARCHAR(50);
```

**Prevention**: After generating code and migrations, verify column sizes before seeding:
`docker compose exec postgres psql -U user -d db -c "\d table_name"`

## Why ORM Sessions Go Stale

After `TRUNCATE ... RESTART IDENTITY CASCADE`:
- The database resets sequences
- The async session still holds references to objects created before truncation
- Those objects' primary keys are detached from the current transaction state
- Flush attempts fail with NOT NULL or constraint violations

The fix is simple: use `text()` raw SQL for all inserts after a TRUNCATE.
