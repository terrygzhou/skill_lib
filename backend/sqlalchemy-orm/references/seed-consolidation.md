# Seed Script Consolidation

## The Problem
Projects accumulate scattered seed scripts over time — `seed.py`, `seed_hiring.py`, `seed_byd.py`, `add_plate_num.py`, etc. Each creates a subset of data. Running them in the wrong order causes FK errors. Running them twice causes duplicates. Maintenance is a nightmare.

## The Solution: One Master Seed Script

**Principles:**
1. **Single entry point** — `seed/scripts/seed_all.py` does everything
2. **Idempotent** — checks for existing data before creating
3. **Destructive reset** — `TRUNCATE TABLE ... CASCADE` for clean slates
4. **Deterministic IDs** — fixed UUIDs for key test users (Terry Zhou, Julia Zhou)
5. **Idempotent table creation** — `IF NOT EXISTS` guards

## Pattern

```python
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

# ── Fixed IDs for deterministic seeding ──
TERRY_USER_ID = uuid.UUID("162c2eba-4cac-4c48-ade4-1c728d98c09d")
TERRY_CUST_ID = uuid.UUID("ddd9ac24-13e7-42f5-877c-44554bb6eb35")

async def seed(session: AsyncSession):
    # 1. Ensure tables exist (via ensure_* helpers)
    await ensure_hiring_tables(session)
    
    # 2. TRUNCATE in dependency order (leaf → root)
    for table in ['payments', 'hirings', 'hiring_plans', ...]:
        await session.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
    
    # 3. Seed in FK dependency order
    await session.execute(text("INSERT INTO users ..."))
    await session.flush()
    
    # 4. Create all entities
    for vehicle in vehicles:
        v = Vehicle(id=vehicle["id"], ...)
        session.add(v)
    await session.flush()
    
    # 5. Link dependent entities
    for order in orders:
        o = Order(id=order["id"], vehicle_id=vehicles[0].id, ...)
        session.add(o)
    
    await session.commit()
```

## Model Column Discovery (Avoid UndefinedColumnError Cascades)

When creating tables via raw SQL DDL for ORM-backed tables, you MUST match every column the SQLAlchemy model expects. Missing even one column causes `UndefinedColumnError` — and you won't discover the next missing column until you fix the first one.

**Right approach — inspect the model first:**
```python
from app.models.hiring import Hiring
for col in Hiring.__table__.columns:
    print(f'{col.name}: {col.type}, nullable={col.nullable}')
```

**Output:**
```
id: CHAR(32), nullable=False
hiring_number: VARCHAR(20), nullable=False
customer_id: CHAR(32), nullable=False
status: VARCHAR(12), nullable=False
membership_tier: VARCHAR(20), nullable=False
...
```

Copy the output directly into your DDL. This one step prevents hours of iterative debugging.

**Wrong approach:** Guess at DDL, iterate through errors. Each iteration takes a Docker rebuild cycle (30-60s). We hit 13 consecutive `UndefinedColumnError` failures doing it wrong before switching to model inspection.

## Cleanup After Consolidation

After consolidating:
1. Remove all individual seed scripts
2. Remove helper/migration scripts that were absorbed into the master
3. Remove JSON data files that are redundant with the Python seed
4. Keep only operational scripts (`db_admin.py`, `generate_placeholders.py`)

## Session Source
- GloryEV seed consolidation, 2026-06-12
- Consolidated 22+ scripts → 1 `seed_all.py`
- Removed `seed/data/` JSON files (redundant)
