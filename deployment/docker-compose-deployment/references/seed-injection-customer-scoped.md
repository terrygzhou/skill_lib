# Customer-Scoped Seed Injection

## Context
Session: June 9, 2026 — GloryEV Customer App. All business entities must be scoped to a `Customer` (not `User`).

## Seed Workflow

### Prerequisites
- Users must be linked to Customers via `User.customer_id`.
- All business entities (bookings, records, invoices, etc.) must use `customer_id` as the FK column.
- Seed scripts must create `Customer` records first, then link `User.customer_id`, then seed dependent entities.

### Seed Script Pattern
```python
# 1. Create customers
customer = Customer(...)
db.add(customer)
await db.flush()  # assigns customer.id

# 2. Link users to customers
user.customer_id = customer.id
db.add(user)
await db.flush()

# 3. Build lookup dict for dependent entities
customer_lookup = {user.id: customer.id}

# 4. Seed dependent entities using customer_id
booking = ServiceBooking(customer_id=customer.id, ...)
```

### Verification
```bash
# Check for orphaned records
docker compose exec -T mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "SELECT count(*) FROM service_records WHERE customer_id NOT IN (SELECT id FROM customers);"
# Expected: 0
```

### Common Errors
- `IntegrityError`: Missing `customer_id` on `User` → fix by linking `user.customer_id = customer.id`
- `UndefinedColumnError`: Seed script uses wrong column names → verify against actual DB schema
- `ValueError: Invalid UUID format`: Route shadowing — ensure literal routes (`/me`) are defined before parameterized routes (`/{customer_id}`)

### Orphan Verification
After seeding, run:
```sql
-- Check all tables for orphaned records
SELECT 'service_records' AS table_name, count(*) FROM service_records WHERE customer_id NOT IN (SELECT id FROM customers)
UNION ALL
SELECT 'service_bookings', count(*) FROM service_bookings WHERE customer_id NOT IN (SELECT id FROM customers)
UNION ALL
SELECT 'service_feedback', count(*) FROM service_feedback WHERE customer_id NOT IN (SELECT id FROM customers)
UNION ALL
SELECT 'invoices', count(*) FROM invoices WHERE customer_id NOT IN (SELECT id FROM customers)
```
All counts should be `0`.