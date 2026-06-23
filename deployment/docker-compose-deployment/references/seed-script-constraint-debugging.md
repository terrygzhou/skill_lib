# Async Seed Script Debugging Patterns

## Session: 2026-06-09 — seed_all.py constraint cascade debugging

Iterative debugging of `seed_all.py` (async SQLAlchemy seed script) in a Docker container. Multiple constraint violations discovered in sequence — each fix exposed the next blocker.

## Constraint Cascade: NOT NULL → Unique → Length

### 1. NOT NULL violation on generated fields

**Symptom:** `IntegrityError: null value in column "case_number" violates not-null constraint`

**Root cause:** `session.add(case)` fires INSERT before `case_number` is assigned. With `session.flush()` called immediately after `add()`, the DB rejects the row.

**Fix:** Assign required fields **before** `session.add()`:

```python
# Generate case_number BEFORE session.add(case)
case_number = f"GC-{now.year}-{seq:05d}-{cid.hex[:4]}"
case = CareCase(customer_id=cid, case_number=case_number, ...)
session.add(case)
```

### 2. Unique constraint collision on re-runs

**Symptom:** `UniqueViolationError: duplicate key value violates unique constraint "ix_customer_cases_case_number"`

**Root cause:** TRUNCATE list was incomplete — some child tables weren't cleared, leaving stale records. Deterministic `case_number` format (`GC-2026-00001`) collided on re-run.

**Fix:** Embed customer-specific hex to guarantee uniqueness across re-runs:

```python
# Include customer ID hex in case_number for uniqueness
case_number = f"GC-{now.year}-{seq:05d}-{cid.hex[:4]}"
# e.g., "GC-2026-00001-1a3b" — 18 chars total
```

### 3. StringDataRightTruncationError — length overflow

**Symptom:** `psycopg2.errors.StringDataRightTruncation: value too long for type character varying(20)`

**Root cause:** `case_number` format exceeded DB column `varchar(20)`. ORM model `String(32)` was changed but DB column wasn't migrated (model changes don't auto-alter DB).

**Fix:** Shorten hex suffix to fit column:

```python
# 18 chars: "GC-2026-00001-1a3b" — fits varchar(20)
case_number = f"GC-{now.year}-{seq:05d}-{cid.hex[:4]}"
```

**Lesson:** When DB column size is fixed and can't be migrated, constrain generated IDs to fit. Check `\\d table` in psql for actual column types.

## Missing Tables in TRUNCATE List

**Symptom:** FK violations on re-run because stale records weren't cleared.

**Fix:** Ensure all new tables are in the TRUNCATE list, ordered from most dependent to least:

```python
tables_to_truncate = [
    "customer_enquiries",
    "customer_cases",
    # ... all other tables
    "customers",
    "users",
]
```

## Debugging `docker exec` in containers

**Symptom:** `docker exec -it mvp_output-postgres-1 psql ...` fails with `the input device is not a TTY`.

**Fix:** Drop `-it` flag for non-interactive execution:

```bash
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "\\d customer_cases"
```

## Await session.flush() in async context

**Symptom:** `RuntimeError: Task was destroyed but not awaited` or silent flush failures.

**Fix:** Always `await session.flush()` in async sessions:

```python
# Wrong — sync-style flush in async context
session.flush()

# Correct
await session.flush()
```

## Deploy → Fix → Deploy Loop

```bash
# Patch script on host
patch seed_all.py

# Copy into container
docker cp seed_all.py mvp_output-api-1:/app/seed/scripts/seed_all.py

# Run in container
docker exec mvp_output-api-1 python -m seed.scripts.seed_all

# Verify counts
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "SELECT 'customers' as tbl, count(*) FROM customers UNION ALL SELECT 'vehicles', count(*) FROM vehicles;"
```

## Takeaway

Each constraint violation reveals a different layer of the problem. Fix in order: NOT NULL first (field must exist before INSERT), then unique constraints (ensure generated values don't collide), then length (fit DB column type). Always check actual DB schema (`\\d table`) when lengths don't match expectations.
