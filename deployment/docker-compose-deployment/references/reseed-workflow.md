# Re-seeding Updated Seed Data

## Session: 2026-06-08

## Context
After updating `seed_byd_vehicles.json` with new image naming, the DB needs to be re-seeded.

## Re-seed Workflow

```bash
# 1. Copy updated seed file to API container
docker compose -f docker-compose.yaml cp seed/data/seed_byd_vehicles.json api:/app/seed/data/seed_byd_vehicles.json

# 2. Build container with updated source (if source code also changed)
docker compose -f docker-compose.yaml build api

# 3. Restart container to pick up changes
docker compose -f docker-compose.yaml up api -d

# 4. Run the seed script inside the container
docker compose -f docker-compose.yaml exec api python3 /app/seed/scripts/seed_all.py

# 5. Verify
docker compose -f docker-compose.yaml exec api python3 -c "
import asyncio, sys
from app.database import engine
from app.models.vehicle import Vehicle
from sqlalchemy import select

async def verify():
    async with engine.begin() as conn:
        result = await conn.execute(select(Vehicle).limit(10))
        vehicles = result.scalars().all()
        for v in vehicles:
            print(f'{v.brand} {v.model}: image_url={v.image_url}')

asyncio.run(verify())
"
```

## Seed Script Pattern

The `seed_all.py` script must:
1. **TRUNCATE** all tables in reverse FK order (children first, parents last)
2. **CASCADE** to handle circular dependencies
3. **Load seed data** from `seed/data/*.json`
4. **Create entities** in FK dependency order
5. **Flush** parent IDs before creating child entities
6. **Commit** transaction

### Circular FK Handling
When tables have circular foreign keys, use `TRUNCATE ... CASCADE`:
```python
await db.execute(text("TRUNCATE TABLE service_records CASCADE"))
await db.execute(text("TRUNCATE TABLE service_bookings CASCADE"))
await db.execute(text("TRUNCATE TABLE orders CASCADE"))
await db.execute(text("TRUNCATE TABLE users CASCADE"))
```

### UUID Conversion
All UUID string IDs from JWT or seed data must be converted to `uuid.UUID` objects before SQLAlchemy queries:
```python
from uuid import UUID
user = await db.get(User, UUID(user_id))
```

### Decimal Arithmetic
`Numeric(p,s)` columns return `Decimal`. Cast to `float` before arithmetic:
```python
amount = float(record.cost) if record.cost else 50.0
```
