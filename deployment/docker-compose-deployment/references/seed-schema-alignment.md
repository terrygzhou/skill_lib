# Seed Schema Alignment

## Problem

When writing seed scripts that INSERT data into PostgreSQL tables via `docker exec`, the script assumes columns that may NOT exist in the actual DB table. SQLAlchemy ORM models define fields, but those fields only materialize in the DB after migrations run. If migrations haven't added a column, the INSERT fails with `UndefinedColumnError`.

## Diagnostic Workflow

```bash
# 1. Run seed script — note the failing column
docker exec <api_container> python -c "from seed.scripts.seed_garage import seed; import asyncio; asyncio.run(seed())"
# Error: column "mileage" of relation "service_records" does not exist

# 2. Check actual DB schema
docker exec <db_container> psql -U <user> -d <db> -c "\d service_records"
# Reveals: id, user_id, vehicle_id, type, description, date, cost, status, notes, service_type_id, booking_id, invoice_id
# NOTABLE: no "mileage", no "created_at"

# 3. Check other tables with mismatches
docker exec <db_container> psql -U <user> -d <db> -c "\d service_feedback"
# Reveals: overall_rating, quality_rating, staff_rating, value_rating (NOT "rating")

# 4. Update seed script to match actual columns
```

## Column Mismatch Patterns Discovered

| Table | ORM Model Has | DB Actually Has | Resolution |
|---|---|---|---|
| `service_records` | `mileage`, `created_at` | `date`, `description`, `cost`, `status`, `notes` | Remove `mileage` and `created_at` from INSERT |
| `service_feedback` | `rating` (single) | `overall_rating`, `quality_rating`, `staff_rating`, `value_rating` | Use 4 separate rating columns (1-5 range, CHECK constraints) |
| `service_galleries` | — | `created_at` has `DEFAULT now()` | Omit from INSERT, let DB auto-populate |
| `service_bookings` | — | `created_at`, `updated_at` have defaults | Omit from INSERT |
| `service_reminders` | — | `created_at` has default | Omit from INSERT |
| `invoices` | — | `created_at` has default | Omit from INSERT |

## Fix Pattern

```python
# WRONG — assumes columns from ORM model
INSERT INTO service_records (id, user_id, vehicle_id, type, mileage, created_at)
VALUES ($1, $2, $3, $4, $5, $6)

# CORRECT — matches actual DB schema
INSERT INTO service_records (id, user_id, vehicle_id, type, description, date, cost, status)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
# created_at auto-populated by DEFAULT now()
```

## Verification

```bash
# After fix, run seed
docker exec <api_container> python -c "from seed.scripts.seed_garage import seed; import asyncio; asyncio.run(seed())"

# Verify counts
docker exec <db_container> psql -U <user> -d <db> -tAc "SELECT count(*) FROM service_records"
# Expected: count > previous count (new records added)
```

## Key Rule

**Never assume ORM model columns exist in the DB.** Always verify with `\d <table>` before writing INSERT statements. Use `DEFAULT` for timestamp columns — PostgreSQL auto-populates them, so omit them from INSERT to keep statements minimal and robust.
