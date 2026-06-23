# Customer Model Migration Pattern

## Context

Session: Customer entity creation — separate `Customer` from `User`. All business entities (Orders, Bookings, Wishlist, Notifications, Membership, Users) must link to `Customer` instead of `User`.

## Schema Change Summary

### New Table: `customers`
```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone VARCHAR(20) UNIQUE,
    email VARCHAR(255) UNIQUE,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    date_of_birth DATE,
    sex VARCHAR(10),
    address TEXT,
    full_name TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Tables Modified (FK change: `user_id` → `customer_id`)
- `users` — added `customer_id UUID REFERENCES customers(id)`
- `orders` — changed `user_id` → `customer_id`
- `bookings` — changed `user_id` → `customer_id`
- `wishlists` — changed `user_id` → `customer_id`
- `memberships` — changed `user_id` → `customer_id`
- `service_bookings` — changed `user_id` → `customer_id`
- `service_records` — changed `user_id` → `customer_id`
- `service_feedback` — changed `user_id` → `customer_id`
- `service_reminders` — changed `user_id` → `customer_id`
- `invoices` — changed `user_id` → `customer_id`

### Data Migration: Splitting `full_name`

**Working SQL** — uses `SPLIT_PART` and `POSITION` with correct `IN` syntax:
```sql
UPDATE customers
SET first_name = CASE
    WHEN POSITION(' ' IN full_name) > 0
    THEN SPLIT_PART(full_name, ' ', 1)
    ELSE full_name
END,
last_name = CASE
    WHEN POSITION(' ' IN full_name) > 0
    THEN SUBSTRING(full_name FROM POSITION(' ' IN full_name) + 1)
    ELSE NULL
END;
```

**Failed SQL (original)** — had `POSITION(' ', full_name)` (function syntax) instead of `POSITION(' ' IN full_name)` (keyword syntax).

## FK Constraint Cleanup

After migrating `user_id` → `customer_id`, old FK constraints must be explicitly dropped:
```sql
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_user_id_fkey;
ALTER TABLE bookings DROP CONSTRAINT IF EXISTS bookings_user_id_fkey;
ALTER TABLE wishlists DROP CONSTRAINT IF EXISTS wishlists_user_id_fkey;
ALTER TABLE memberships DROP CONSTRAINT IF EXISTS memberships_user_id_fkey;
ALTER TABLE invoices DROP CONSTRAINT IF EXISTS invoices_user_id_fkey;
ALTER TABLE service_bookings DROP CONSTRAINT IF EXISTS service_bookings_user_id_fkey;
ALTER TABLE service_records DROP CONSTRAINT IF EXISTS service_records_user_id_fkey;
ALTER TABLE service_feedback DROP CONSTRAINT IF EXISTS service_feedback_user_id_fkey;
ALTER TABLE service_reminders DROP CONSTRAINT IF EXISTS service_reminders_user_id_fkey;
```

## Migration Execution

1. Delete stale migration from container: `docker compose exec api sh -c "rm /app/alembic/versions/006_add_memberships.py"`
2. Copy new migration: `docker cp alembic/versions/006_add_customer_model.py mvp_output-api-1:/app/alembic/versions/`
3. Execute: `docker compose exec api alembic upgrade head`
4. Verify tables: `docker compose exec postgres psql -U gloryev -d gloryev_uat -c "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"`
5. Verify data: `docker compose exec postgres psql -U gloryev -d gloryev_uat -c "SELECT count(*) FROM customers"`
6. Drop stale FK constraints (see FK Constraint Cleanup above)

## Key Gotchas
- **Stale migration conflict:** Old `006_add_memberships.py` had to be deleted from container first
- **Unique index duplication:** `unique=True` on `phone` and `email` already creates indexes — no need for `op.create_index`
- **Docker COPY cache:** `docker compose build --no-cache` didn't pick up the new migration file, required `docker cp`

## Model Relationships

```
Customer (1) ──< (N) Order
Customer (1) ──< (N) Booking
Customer (1) ──< (N) Wishlist
Customer (1) ──< (N) Notification
Customer (1) ── (1) Membership
Customer (1) ──< (N) User
```
