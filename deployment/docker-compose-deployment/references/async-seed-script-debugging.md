# Async Seed Script Debugging

When running async seed scripts (e.g., `seed_all.py`) inside a Docker container, expect a cascade of constraint violations, timeouts, and session management issues. Each fix reveals the next blocker. This reference documents the debugging pattern discovered across multiple seed debugging sessions.

## Debugging Cascade Pattern

```
Run 1: FK violation (TRUNCATE missing new tables)
  → Fix: Add tables to TRUNCATE list
Run 2: NOT NULL violation (case_number not set before flush)
  → Fix: Assign case_number before session.add()
Run 3: Unique constraint violation (deterministic ID collides)
  → Fix: Embed customer hex suffix for uniqueness
Run 4: StringDataRightTruncationError (ID exceeds varchar(20))
  → Fix: Shorten hex suffix to fit column width
Run 5: Timeout/Connection lost (single transaction too large)
  → Fix: Commit periodically or break into chunks
```

## Specific Pitfalls

### 1. `session.flush()` in async context

**Symptom:** `RuntimeError: Task was destroyed but not awaited` or silent failure when `session.flush()` is called without `await`.

**Fix:** In async SQLAlchemy sessions, **always** use `await session.flush()`.

```python
# WRONG — sync call in async context
session.flush()

# CORRECT
await session.flush()
```

### 2. NOT NULL constraint — assign before `session.add()`

**Symptom:** `IntegrityError: null value in column "case_number" violates not-null constraint`

**Root cause:** Attempting to `session.add()` an object where a NOT NULL column is unset, then assigning it after `flush()`. The INSERT fires before assignment.

**Fix:** Generate the value **before** constructing the ORM object:

```python
# Generate case_number BEFORE session.add()
case_number = f"GC-{now.year}-{len(cases) + 1:05d}-{cid.hex[:4]}"
case = CareCase(case_number=case_number, customer_id=cid, ...)
session.add(case)
```

### 3. Unique constraint — deterministic IDs collide on re-run

**Symptom:** `IntegrityError: duplicate key value violates unique constraint`

**Root cause:** If TRUNCATE partially fails or doesn't catch all tables, leftover records collide with newly generated IDs.

**Fix:** Embed a customer-unique suffix (e.g., `cid.hex[:4]`) in the generated ID. This ensures uniqueness even across re-runs where old records survived TRUNCATE.

```python
# Unique across customers and re-runs
case_number = f"GC-{now.year}-{seq:05d}-{cid.hex[:4]}"
```

### 4. StringDataRightTruncationError — model vs DB column width

**Symptom:** `psycopg2.errors.StringDataRightTruncation: value too long for type character varying(20)`

**Root cause:** ORM model says `String(32)` but the actual DB column is `varchar(20)`. Changing `String(n)` in the ORM model **does not** ALTER the existing DB column — that requires an Alembic migration.

**Fix:** Either:
- Shorten the generated ID to fit the existing column
- Run `ALTER TABLE ... ALTER COLUMN ... TYPE varchar(32)`
- Create an Alembic migration

### 5. TRUNCATE list must include all FK-dependent tables

**Symptom:** `IntegrityError` on re-run when inserting child records

**Root cause:** New tables (e.g., `customer_cases`, `customer_enquiries`) are not in the seed script's TRUNCATE list. Old child records survive with stale FKs.

**Fix:** Maintain a complete TRUNCATE list ordered by dependency:
```python
tables_to_clear = [
    "customer_enquiries",   # children first
    "customer_cases",
    "vehicles",
    "customers",
    "users",
]
```

### 6. Async seed script timeout — single transaction too large

**Symptom:** `docker exec <container> python3 seed_all.py` hangs indefinitely (times out after 60-180s). No output, no errors, just silent hang.

**Root cause:** The seed script uses ONE `async with async_session_factory() as session:` block for ALL operations (truncate + 200+ inserts across 15+ tables). The single transaction holds the connection open for too long. When the transaction is committed, it must process all changes at once, which causes the connection to time out or hang.

**Diagnosis:**
- Script runs fine for small seeds (10-20 records) but hangs for large seeds (100+)
- Adding `print()` statements shows the script progresses but never returns
- The container's healthcheck still passes (the hang is in the seed script, not the app)

**Fix — commit periodically:**
```python
# BAD: One transaction for everything
async def seed():
    async with async_session_factory() as session:
        # ... 200+ inserts ...
        await session.commit()  # Single huge transaction

# GOOD: Commit in chunks
async def seed():
    async with async_session_factory() as session:
        # Users
        session.add(user)
        await session.commit()
    
    async with async_session_factory() as session:
        # Vehicles
        session.add(vehicle)
        await session.commit()
```

**Fix — use autoflush=False:**
```python
async def seed():
    async with async_session_factory(expire_on_commit=False, autoflush=False) as session:
        # Insert records
        session.add(user)
        # Flush and commit periodically
        await session.flush()
        await session.commit()
```

**Rule:** For large seed scripts, commit after each logical group of records (e.g., after users, after customers, after vehicles). This keeps individual transactions small and avoids connection timeouts.

## Deployment Pattern

```bash
# Hot-deploy seed script into running container
docker cp path/to/seed_all.py mvp_output-api-1:/app/seed/scripts/seed_all.py

# Run seed inside container (use docker exec without -it)
docker exec mvp_output-api-1 python -m seed.scripts.seed_all

# If timeout, run with timeout and check progress
timeout 60 docker exec mvp_output-api-1 python -m seed.scripts.seed_all

# Verify counts
docker exec -T mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "SELECT table_name, count(*) FROM (VALUES ('users', (SELECT count(*) FROM users)), ('customers', (SELECT count(*) FROM customers)), ('vehicles', (SELECT count(*) FROM vehicles))) AS t(table_name, cnt) GROUP BY table_name;"
```

## Rule

When debugging async seed scripts, expect each fix to surface the next constraint violation. Do not assume one fix resolves all issues. Always re-run the script after each patch and check for new errors.

## When to Skip Script

If the seed script times out and cannot be fixed quickly, use direct SQL:
```bash
# Quick verification without running seed
docker exec -T mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "SELECT count(*) FROM users;"
```
If the DB already has sufficient data for testing (from previous seeds), there may be no need to re-run the seed at all.