# GloryEV Seed Data Injection

## Quick Command

```bash
# From project root (/home/terry/workspace/projects/GloryEV_CustomerApp)
docker compose -f mvp_output/docker-compose.yml -f mvp_output/docker-compose.uat.yml exec -T api python3 /app/seed/scripts/seed_all.py
```

## Prerequisites

1. API container `mvp_output-api-1` must be running and healthy.
2. Database container `mvp_output-postgres-1` must be running.
3. Verify: `docker compose -f mvp_output/docker-compose.yml -f mvp_output/docker-compose.uat.yml ps`

## Expected Results After Successful Run

| Table | Count |
|-------|-------|
| users | 3 (terry, julia, jess) |
| customers | 3 |
| vehicles | 12 (all BYD) |
| vehicle_images | 60 (5/vehicle) |
| customer_cases | 9 |
| care_enquiries | 2 |
| service_types | 8 |
| vehicle_configurations | 36 |
| memberships | 1 (terry) |
| membership_rewards | 0 |
| orders | 0 |
| payments | 0 |
| bookings | 0 |
| service_feedback | 0 |
| service_reminders | 0 |
| service_galleries | 0 |
| invoices | 0 |
| notifications | 0 |
| wishlists | 0 |
| documents | 0 |

## Seed Script Location

- Host: `seed/scripts/seed_all.py`
- Container: `/app/seed/scripts/seed_all.py`
- Password: `password123` (hardcoded)

## Common Errors

### Timeout / Hang
- **Root cause:** `lazy="selectin"` in ORM models triggers recursive eager load cascades.
- **Fix:** Ensure no `lazy="selectin"` in `app/models/*.py`. Use `selectinload`/`joinedload` explicitly in services.

### IntegrityError on FK
- **Root cause:** Seed script tries to INSERT before parent tables are populated.
- **Fix:** Script deletes in reverse FK cascade order, then inserts parent → child.

### UndefinedColumnError
- **Root cause:** Seed script references columns not in actual DB schema.
- **Fix:** Run `\d <table>` in container psql to verify columns before INSERT.

## Alternative: Direct SQL Injection

```bash
docker compose -f mvp_output/docker-compose.yml -f mvp_output/docker-compose.uat.yml exec -T postgres psql -U gloryev -d gloryev_uat -f /seed.sql
```

Where `/seed.sql` is copied via `docker compose cp seed.sql postgres:/seed.sql`.
