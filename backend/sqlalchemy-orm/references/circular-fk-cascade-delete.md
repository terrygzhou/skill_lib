---
name: circular-fk-cascade-delete
description: PostgreSQL circular FK delete pattern — constraint drop/delete/restore
---

# Circular FK Cascade Delete Pattern

## Session: GloryEV — Removing Glory vehicles

### Problem

Deleting vehicles that have child records across multiple tables with **circular FK references**:
- `configurations.vehicle_id → vehicles`
- `service_bookings.vehicle_id → vehicles`
- `service_records.vehicle_id → vehicles`
- `invoices.service_record_id → service_records`
- `service_records.invoice_id → invoices` ← **circular reference**

### Solution: Constraint Drop → Delete → Restore

```sql
-- Step 1: Drop the circular constraint
ALTER TABLE invoices DROP CONSTRAINT invoices_service_record_id_fkey;

-- Step 2: Delete in dependency order (leaves → roots)
DELETE FROM service_galleries WHERE record_id IN (SELECT id FROM service_records);
DELETE FROM service_feedback WHERE record_id IN (SELECT id FROM service_records);
DELETE FROM service_reminders WHERE booking_id IN (SELECT id FROM service_bookings);
DELETE FROM service_records;
DELETE FROM invoices;
DELETE FROM service_bookings;
DELETE FROM configurations WHERE vehicle_id IN (SELECT id FROM vehicles WHERE brand = 'Glory');
DELETE FROM vehicles WHERE brand = 'Glory';

-- Step 3: Restore the constraint
ALTER TABLE invoices ADD CONSTRAINT invoices_service_record_id_fkey
  FOREIGN KEY (service_record_id) REFERENCES service_records(id);
```

### Execution via Docker

```bash
docker compose -f mvp_output/docker-compose.yml exec -T postgres psql -U gloryev -d gloryev_uat -c "
  ALTER TABLE invoices DROP CONSTRAINT invoices_service_record_id_fkey;
  DELETE FROM service_galleries WHERE record_id IN (SELECT id FROM service_records);
  DELETE FROM service_feedback WHERE record_id IN (SELECT id FROM service_records);
  DELETE FROM service_reminders WHERE booking_id IN (SELECT id FROM service_bookings);
  DELETE FROM service_records;
  DELETE FROM invoices;
  DELETE FROM service_bookings;
  DELETE FROM configurations WHERE vehicle_id IN (SELECT id FROM vehicles WHERE brand = 'Glory');
  DELETE FROM vehicles WHERE brand = 'Glory';
  ALTER TABLE invoices ADD CONSTRAINT invoices_service_record_id_fkey
    FOREIGN KEY (service_record_id) REFERENCES service_records(id);
"
```

### Verification

```sql
SELECT count(*) FROM vehicles WHERE brand = 'Glory';     -- should be 0
SELECT count(*) FROM configurations;                       -- only BYD configs remain
SELECT count(*) FROM service_bookings;                      -- 0 (Glory had no bookings)
```

### Key Takeaway

When `ON DELETE CASCADE` isn't enough due to circular FKs between child tables, use the **drop → delete → restore** pattern. Always delete in dependency order: galleries/feedback → records → invoices → bookings → configurations → vehicles.
