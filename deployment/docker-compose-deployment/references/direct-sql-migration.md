## Direct SQL Migration (Bypass Alembic)

**Trigger:** Alembic chain broken, state drift, or quick schema update needed.

### When to Use
- Alembic `revision` field missing or corrupted
- `alembic upgrade head` fails with state mismatch
- New enum types needed urgently
- Production DB where migration rollback is risky

### Script Pattern
```python
from sqlalchemy import text
from app.database import async_session_factory

async def migrate():
    async with async_session_factory() as session:
        # 1. Create enum type (idempotent)
        await session.execute(text("""
            DO $$ BEGIN
                CREATE TYPE vehicle_status_enum AS ENUM (
                    'ALLOCATED', 'IN_PRODUCTION', 'IN_TRANSIT',
                    'DELIVERED', 'RETURNED', 'USED'
                );
            EXCEPTION WHEN duplicate_object THEN NULL;
            END $$;
        """))
        
        # 2. Create table
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS vehicle_units (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                vin VARCHAR(17) NOT NULL,
                status vehicle_status_enum NOT NULL DEFAULT 'ALLOCATED',
                ...
            );
        """))
        
        await session.commit()
        print("Migration complete")

if __name__ == "__main__":
    import asyncio
    asyncio.run(migrate())
```

### Deploy
```bash
docker cp script.py container:/app/script.py
docker exec container python /app/script.py
```

### Verify
```bash
docker exec postgres psql -U user -d db -c "\d table_name"
```

### Pitfalls
- **Enum name mismatch:** ORM `sa.Enum('...')` must match exact DB type name
- **VARCHAR length:** VINs max 17 chars — seed data must truncate
- **FK ordering:** Reference tables must exist before dependent tables
- **Transaction safety:** Use `session.commit()` explicitly; wrap in try/except for rollback
