# Glory EV Seed: FK Cascade Deletion & Docker Staleness

## Context

Session: Seed data injection for GloryEV CustomerApp (`mvp_output` project).

## Problem 1: FK Cascade Deletion Order

**Symptom:** `IntegrityError: (sqlalchemy.exc.IntegrityError) ... users` when `seed.py` tries to delete existing users but child tables with FK constraints block the deletion.

**Root cause:** The seed script's deletion list only includes old models. Newer tables (`memberships`, `service_bookings`, `service_records`, `service_feedback`, `invoices`, `service_reminders`, `service_galleries`, `membership_rewards`) reference `users` or `vehicles` but are missing from the script.

**Diagnosis command:**
```sql
-- Find all tables with FK → users
SELECT conrelid::regclass AS table_name, conname
FROM pg_constraint
WHERE confrelid = 'users'::regclass AND contype = 'f';

-- Find all tables with FK → vehicles
SELECT conrelid::regclass AS table_name, conname
FROM pg_constraint
WHERE confrelid = 'vehicles'::regclass AND contype = 'f';
```

**Correct deletion order (most dependent → root):**
1. service_galleries (depends on service_records)
2. service_feedback (depends on service_records, service_bookings)
3. invoices (depends on service_records, vehicles, users)
4. service_reminders (depends on users)
5. membership_rewards (depends on memberships, users, orders)
6. payments (depends on orders)
7. order_items (depends on orders, configurations)
8. documents (depends on users, orders)
9. service_records (depends on service_bookings, vehicles, users)
10. bookings
11. service_bookings (depends on vehicles, users, service_types)
12. memberships (depends on users)
13. orders (depends on users, configurations)
14. wishlists (depends on users, vehicles)
15. configurations (depends on vehicles)
16. vehicles
17. users

**Rule:** Always regenerate the deletion list whenever the schema evolves. Hard-coded model lists rot quickly.

## Problem 2: Docker Image Staleness

**Symptom:** `python: can't open file '/app/seed/scripts/seed.py': [Errno 2] No such file or directory`

**Root cause:** The Docker image was built before seed scripts existed. `COPY . .` only captures files present at build time.

**Fixes:**
- Quick: `docker cp /host/path/seed/scripts/ <container>:/app/seed/scripts`
- Durable: `docker compose build <service>` to rebuild the image with new files.

## Problem 3: Trailing Slash Redirect (307)

**Symptom:** `curl http://localhost:8010/api/v1/vehicles` returns empty body (307 redirect, not followed).

**Fix:** Use trailing slash: `curl http://localhost:8010/api/v1/vehicles/`
Or use `curl -sL` to follow redirects.

## Problem 4: Circular FK (service_records ↔ invoices)

**Symptom:** Even with correct deletion order, `service_records` and `invoices` reference each other via mutual FKs, causing deadlock — no deletion order works.

**Root cause:** `service_records.invoice_id → invoices` AND `invoices.service_record_id → service_records`.

**Fix — drop constraint, delete, restore:**
```sql
ALTER TABLE service_records DROP CONSTRAINT service_records_invoice_id_fkey;
-- Delete in any order now
DELETE FROM service_records WHERE vehicle_id = '<id>';
DELETE FROM invoices WHERE vehicle_id = '<id>';
ALTER TABLE service_records ADD CONSTRAINT service_records_invoice_id_fkey
  FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE;
```

**Rule:** When two tables have mutual FKs, temporarily drop one constraint, perform deletes, then restore it. Always verify constraint restoration before proceeding.

## Seed Script Architecture

The comprehensive seed script (`seed_all.py`) seeds all 16 tables in dependency order:
1. Users (3 demo users)
2. Vehicles (12 Glory EV models)
3. Configurations (36 trims: 3 per vehicle)
4. Service Types (8 types)
5. Wishlists (6 items)
6. Memberships (3 tiers)
7. Bookings (2 test bookings)
8. Orders + Order Items (2 orders)
9. Payments (2 payments)
10. Service Bookings (3 service bookings)
11. Service Records (3 records)
12. Invoices (3 invoices)
13. Service Feedback (3 entries)
14. Service Reminders (2 reminders)
15. Membership Rewards (2 rewards)

## Verification

After seeding, verify data counts:
```sql
SELECT 'users' AS tbl, COUNT(*) AS cnt FROM users
UNION ALL SELECT 'vehicles', COUNT(*) FROM vehicles
...
```

Verify API endpoint returns data:
```bash
curl -sL http://localhost:8010/api/v1/vehicles/
```

## Key Rule

Seed scripts MUST dynamically discover FK dependencies rather than hard-coding model lists. When the schema evolves (new tables added), the old script's deletion order breaks with IntegrityError. The `pg_constraint` query is the authoritative source of truth for deletion order.
