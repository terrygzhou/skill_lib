# Seed Data Verification Patterns

## Schema Discovery (Always First)

Before querying any table, discover actual columns:

```bash
docker exec -i mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "\d tablename"
```

Never assume column names — `plan_name` ≠ `name`, `start_date` ≠ `date`, `is_active` may not exist.

## Enum Casting

All enum columns require `::text` cast for display:
```sql
SELECT status::text FROM vehicle_units;
SELECT plan_type::text FROM hiring_plans;
```

## Key Tables & Their Actual Columns

| Table | Key Columns | Notes |
|-------|-------------|-------|
| `vehicles` | id, brand, model, year, body_type, battery_kwh, range_km, drivetrain, price, image_url, is_active | No `status` column |
| `users` | id, email, password_hash, role::text, is_active, created_at | No `username` column. role is enum |
| `vehicle_units` | id, vehicle_id, vin, plate_num, status::text, source_type::text, model_name, colour_name | FK to vehicles(id) |
| `vehicle_images` | id, vehicle_id, image_url, caption, sort_order | 5-10 per vehicle |
| `hiring_plans` | id, name, plan_type::text, weekly_rate, min_days, max_days (nullable!), upfront_fee, deposit_amount, is_active | `max_days` is NULL for Long Term plan |
| `hirings` | id, customer_id, vehicle_unit_id, plan_id, start_date, end_date, status::text, total_payable_today | status is enum |
| `bookings` | id, customer_id, vehicle_id, dealership, date, time_slot, status::text | No `start_date` column |

## Quick Data Counts

```bash
# All key tables at once
docker exec -i mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "
SELECT 'vehicles' AS tbl, count(*) FROM vehicles
UNION ALL SELECT 'vehicle_units', count(*) FROM vehicle_units
UNION ALL SELECT 'vehicle_images', count(*) FROM vehicle_images
UNION ALL SELECT 'users', count(*) FROM users
UNION ALL SELECT 'customers', count(*) FROM customers
UNION ALL SELECT 'hiring_plans', count(*) FROM hiring_plans
UNION ALL SELECT 'hirings', count(*) FROM hirings
UNION ALL SELECT 'bookings', count(*) FROM bookings
UNION ALL SELECT 'orders', count(*) FROM orders
UNION ALL SELECT 'payments', count(*) FROM payments
ORDER BY tbl;"
```

## Expected Seed Data Counts (after seed_all.py)

| Table | Count |
|-------|-------|
| vehicles | 12 |
| vehicle_units | 16 |
| vehicle_images | 55 |
| users | 4 |
| customers | 4 |
| hiring_plans | 4 |
| hirings | 4 |
| bookings | 4 |
| orders | 3 |
| payments | 3 |

## Unit Status Distribution

| Status | Count | Meaning |
|--------|-------|---------|
| allocated | 2 | Pending production |
| in_production | 2 | Being built |
| in_transit | 1 | Shipping |
| delivered | 4 | Available for hire |
| returned | 3 | Returned from hire, available |
| used | 4 | BYO/used, not hireable |

## Authenticated API Testing Pattern

```bash
# Login first
TOKEN=$(curl -s http://localhost:8010/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"terry.zhou@example.com","password":"password123"}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

# Then test protected endpoints
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8010/api/v1/hire/vehicles/
```

## Known Data Issues to Check

1. **All vehicle images are same URL per vehicle** — API returns 5 entries with identical `image_url`. Frontend must deduplicate.
2. **Long Term plan max_days is NULL** — Causes "180-null days" in templates.
3. **Vehicle units have no `region` column** — Availability API returns empty `regions` array.
