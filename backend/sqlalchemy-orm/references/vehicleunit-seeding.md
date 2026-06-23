## Session: VehicleUnit Seeding + Enum Fix (2026-06-10)

### Problem Statement
Need to seed `VehicleUnit` records with proper FK links to existing orders, customers, and vehicles.

### Root Causes Discovered
1. **FK ordering**: `order.vehicle_unit_id = unit.id` set before unit was flushed → FK violation
2. **Enum type mismatch**: Raw SQL created `status VARCHAR(20)` → ORM expected typed enum `vehicleunitstatus`
3. **Missing model files**: Container didn't have `vehicle_unit.py` or dependent model updates
4. **VIN length overflow**: Seed VINs were 22 chars (`BYD{12 hex}{7 digits}`) but column is `VARCHAR(17)`

### Resolution Steps

#### 1. Fix Enum Type (raw SQL)
```sql
DROP TABLE IF EXISTS vehicle_units CASCADE;
DROP TYPE IF EXISTS vehicleunitstatus;
CREATE TYPE vehicleunitstatus AS ENUM (
    'allocated', 'in_production', 'in_transit', 'delivered', 'returned', 'used'
);
CREATE TABLE vehicle_units (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id UUID NOT NULL REFERENCES vehicles(id),
    customer_id UUID REFERENCES customers(id),
    order_id UUID REFERENCES orders(id),
    vin VARCHAR(17) NOT NULL UNIQUE,
    registration_number VARCHAR(50) UNIQUE,
    status vehicleunitstatus NOT NULL DEFAULT 'allocated',
    purchase_price NUMERIC(12,2),
    delivered_at DATE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

#### 2. Fix VIN Generation (seed script)
```python
# BAD — 22 chars: BYD + 12 hex + 7 digits
vin=f"{vin_prefix}{str(uuid.uuid4().int)[:7]}"

# GOOD — 17 chars: BYD + 8 hex + 6 hex
vin=f"BYD{config.vehicle_id.hex[:8]}{uuid.uuid4().hex[:6].upper()}"

# GOOD — BYO units (12 chars, padded to 17)
vin=f"{vin_base}{uuid.uuid4().hex[:6].upper()}"
```

#### 3. Fix Flush Ordering (seed script)
```python
# Create units first — no order linkage yet
for order, config, user in zip(...):
    unit = VehicleUnit(...)
    session.add(unit)
    delivered_units.append(unit)
await session.flush()  # Persist units to DB

# THEN link orders to units (FK safe)
for order, unit in zip(orders, delivered_units):
    order.vehicle_unit_id = unit.id
await session.flush()
```

#### 4. asyncpg Workaround
`DO $$ BEGIN IF EXISTS ... END IF; $$` blocks fail with asyncpg. Use:
```sql
DROP TYPE IF EXISTS vehicleunitstatus;  -- Safe idempotent alternative
```

### Container Hot-Patch Checklist
- [ ] New model file (`vehicle_unit.py`)
- [ ] Dependent model files with relationships (`order.py`, `customer.py`, `vehicle.py`)
- [ ] Updated seed scripts (`seed_all.py`)
- [ ] Migration/fix scripts (if needed)
- [ ] Verify imports work in container

### Post-Seed Validation
```python
# Run after seed script succeeds
async def validate():
    async with async_session_factory() as session:
        for table in ['vehicle_units', 'customers', 'orders']:
            result = await session.execute(text(f'SELECT count(*) FROM {table}'))
            print(f'{table}: {result.scalar()}')
```

### Key Constraints
- `VIN` column: `VARCHAR(17)` — real VINs are 17 chars, seed data must match
- `registration_number`: `VARCHAR(50)` — keep under 50 chars
- `case_number`: `VARCHAR(20)` — seed formats ≤19 chars for safety
- `status` enum: Must use typed PostgreSQL enum, not VARCHAR, for ORM compatibility