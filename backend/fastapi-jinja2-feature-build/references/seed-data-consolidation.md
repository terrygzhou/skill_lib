# Seed Data Consolidation

**Pattern:** Replace fragmented seed scripts (JSON files, multiple Python scripts) with a single idempotent `seed_all.py`.

---

## Why Consolidate

Fragmented seeds cause:
- **Inconsistent state** — running different scripts in different orders produces different results
- **Missing data** — new models (e.g., Hiring) get no seed data until someone remembers
- **Stale code** — old scripts reference deleted models, fail silently
- **Container path issues** — `docker exec` fails when working directory differs

---

## `seed_all.py` Structure

```python
# Imports — always from app package (not relative)
from app.database import async_session_factory, init_db
from sqlalchemy import text

# Fixed IDs — deterministic UUIDs for reproducible seeding
TERRY_USER_ID = uuid.UUID("...")
TERRY_CUST_ID = uuid.UUID("...")

async def clear_seed_data(session):
    """TRUNCATE all tables, respecting FK order."""
    # ... TRUNCATE statements ...

async def ensure_hiring_tables(session):
    """Create custom tables via SQLAlchemy that aren't covered by Base.metadata."""
    # Create enums first
    # Create tables with raw SQL

async def seed():
    # 1. Create enums (PG must have them before create_all)
    # 2. Create all tables via init_db()
    # 3. Clear existing data
    # 4. Seed all data in FK order
    # 5. Print summary counts
```

---

## Critical Patterns

### 1. Enum Pre-Creation

PostgreSQL custom enums **must exist** before `Base.metadata.create_all()`:

```python
# BEFORE init_db():
for type_name, values in [('hiringstatus', [...]), ...]:
    await session.execute(text(f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = '{type_name}') THEN
                CREATE TYPE {type_name} AS ENUM ({','.join(f"'{v}'" for v in values)});
            END IF;
        END$$;
    """))
await session.commit()

# THEN create tables:
from app.database import init_db
await init_db()
```

**Failure mode:** `init_db()` fails with `type "hiringstatus" does not exist` if enums aren't created first.

### 2. Using `init_db()` Instead of `engine.run_sync()`

```python
# WRONG — AsyncEngine doesn't have run_sync on session.bind
await engine.run_sync(lambda conn: Base.metadata.create_all(conn))

# CORRECT — use the provided init_db()
from app.database import init_db
await init_db()
```

`app/database.py` provides `init_db()`:
```python
async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

### 3. bcrypt Password Hashing

```python
import bcrypt
pw_hash = bcrypt.hashpw(b"password123", bcrypt.gensalt()).decode()
user = User(password_hash=pw_hash, ...)
```

### 4. Deterministic UUIDs

Use fixed UUIDs for key test users so tests and seed data reference the same IDs:

```python
TERRY_USER_ID = uuid.UUID("162c2eba-4cac-4c48-ade4-1c728d98c09d")
TERRY_CUST_ID = uuid.UUID("ddd9ac24-13e7-42f5-877c-44554bb6eb35")
```

### 5. FK Order Matters

Insert in this order:
1. Users → Customers
2. Vehicles → Configurations → VehicleUnits
3. Service Types → Service Bookings → Service Records
4. Hiring Plans → Hirings
5. Orders → Payments (linked to orders)
6. Bookings
7. Invoices (linked to service records)
8. Feedback (linked to invoices)
9. Membership → Membership Rewards
10. Support Cases → Case Messages

### 6. Idempotent Design

The script should be safe to re-run:
```python
user_result = await session.execute(text("SELECT count(*) FROM users"))
if user_result.scalar_one() > 0:
    await clear_seed_data(session)
```

---

## Container Execution

```bash
# From host machine
docker exec mvp_output-api-1 python seed/scripts/seed_all.py

# If inside container already (not recommended)
python seed/scripts/seed_all.py
```

**Common failure:** `ModuleNotFoundError: No module named 'app'` — the script must run from `/app/` inside the container where `PYTHONPATH=/app`..

### TRUNCATE + FK Cascade Pitfalls

When `seed_all.py` uses TRUNCATE for cleanup:

1. **Only list tables that actually exist** — A stale table name in the TRUNCATE list causes the entire seed to abort. Verify against actual PostgreSQL tables:
   ```sql
   SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public';
   ```

2. **`session.expunge_all()` after TRUNCATE** — TRUNCATE removes rows from the DB but SQLAlchemy's unit-of-work still holds stale identity maps. Without `expunge_all()`, subsequent `session.add()` calls may see old detached objects and raise duplicate key errors.

3. **Explicit `DELETE` for FK-blocked tables** — Some tables (e.g., `customers`) are protected by `ON DELETE RESTRICT` FK constraints and cannot be TRUNCATEd. Use explicit `DELETE FROM <table>` instead, and run `session.expunge_all()` afterward.

4. **Copy to container, then run** — Always use `docker cp seed/scripts/seed_all.py mvp_output-api-1:/tmp/seed_all.py` then `docker exec ... python /tmp/seed_all.py`. The in-container copy (`/app/seed/scripts/seed_all.py`) may be stale from the last `docker compose build`.

---

## Verification

After seeding, verify counts:
```sql
SELECT 'users' as tbl, count(*) FROM users
UNION ALL SELECT 'vehicles', count(*) FROM vehicles
...
```

Expected counts (from `seed_all.py` summary output):
```
Users             4    Customers          4
Vehicles         12    Vehicle Images    60
Configurations   36    Vehicle Units     16
Service Types     8    Bookings           4
Orders            5    Payments           5
Hiring Plans      4    Hirings            4
```

---

## When to Add New Seed Data

1. Add to the relevant section in `seed_all.py`
2. Add to the summary output at the end
3. Update `design/seed_data_reference.md`
4. Re-run and verify counts
