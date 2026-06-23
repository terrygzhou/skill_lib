# Garage Service: SAEnum → VARCHAR Migration

## Context
Garage Service module uses 7 entities with status columns. Original DB migrations created PostgreSQL ENUM types. Models were updated to use `String(20)` for status fields.

## Problem
`DatatypeMismatchError: column "status" is of type servicestatus but expression is of type character varying`

## Resolution

### Step 1: Update Models
Changed `status` columns in `service_booking.py`, `service_record.py`, and `invoice.py` from `SAEnum(StatusEnum)` to `String(20)`.

### Step 2: Create Migration 005
```python
def upgrade():
    # Convert service_bookings.status
    op.execute("""
        ALTER TABLE service_bookings
        ALTER COLUMN status TYPE VARCHAR(20)
        USING status::VARCHAR(20)
    """)
    op.execute("DROP TYPE IF EXISTS servicebookingstatus")

    # Convert service_records.status
    op.execute("""
        ALTER TABLE service_records
        ALTER COLUMN status TYPE VARCHAR(20)
        USING status::VARCHAR(20)
    """)
    op.execute("DROP TYPE IF EXISTS servicestatus")

    # Convert invoices.status
    op.execute("""
        ALTER TABLE invoices
        ALTER COLUMN status TYPE VARCHAR(20)
        USING status::VARCHAR(20)
    """)
    op.execute("DROP TYPE IF EXISTS invoicestatus")
```

### Step 3: Apply Migration
```bash
docker exec mvp_output-api-1 alembic -c alembic/alembic.ini upgrade head
```

### Step 4: Update Seed Script
Seed script `seed_garage_demo.py` updated to use raw string status values (`"requested"`, `"completed"`, `"pending"`) instead of Enum members.

## Lessons
1. **Model ↔ Migration alignment:** `sa.String(N)` in migration ⇔ `String(N)` in model.
2. **ENUM to VARCHAR conversion:** `ALTER COLUMN ... TYPE VARCHAR(N) USING col::VARCHAR(N)` + `DROP TYPE`.
3. **Seed data:** Use raw string values for status fields after migration.

## Related
- `docker-compose-deployment` — container rebuild loop after model changes
- `sqlalchemy-relations` — multiple FK relationships in garage service models
