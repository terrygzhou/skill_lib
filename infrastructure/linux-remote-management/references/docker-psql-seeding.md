# Docker Compose PostgreSQL Seeding

## Reliable Pattern: Raw SQL via psql

When seeding PostgreSQL containers in Docker Compose, pipe SQL directly via `docker exec` rather than running Python scripts inside the container.

**Why Python scripts fail:**
- `psycopg2` is often not installed (containers use `asyncpg` instead)
- `postgresql+asyncpg://` with sync `create_engine()` → `MissingGreenlet` error
- `AsyncEngine` with `engine.connect()` in plain `asyncio.run()` → `AwaitRequired` error
- asyncpg requires greenlet-based async context that plain Python scripts don't provide

**Working approach:**

```bash
# Generate SQL file (via execute_code or write_file)
# Then pipe directly:
docker exec -i <postgres-container> psql -U <user> -d <db> < /tmp/seed.sql
```

## Known Pitfalls

### Drivetrain Enum Missing Values
The PostgreSQL enum type for drivetrain may only contain `rwd` and `awd`. Adding `fwd` requires:
```sql
ALTER TYPE drivetrain ADD VALUE IF NOT EXISTS 'fwd' BEFORE 'rwd';
```
Run this BEFORE seeding data that includes `fwd` values.

### TRUNCATE CASCADE for Clean Reseeding
When re-seeding, use full cascade to avoid FK violations:
```sql
TRUNCATE TABLE order_items, orders, payments, bookings,
  service_records, wishlists, documents, configurations,
  vehicles, users RESTART IDENTITY CASCADE;
```

### Container Naming
Docker Compose auto-names containers as `<project>-<service>-1`. Use `docker ps` to confirm:
```bash
docker ps --format "{{.Names}}" | grep postgres
```

## Example SQL Generation (Python)
```python
from hermes_tools import write_file
from uuid import uuid4

VEHICLES = [
    ("BYD", "Model", 2026, "Body", 45.0, 350, "fwd", 88, "29990.00", "https://..."),
]

sql = "TRUNCATE TABLE ... RESTART IDENTITY CASCADE;\n\n"
for v in VEHICLES:
    vid = str(uuid4())
    sql += f"INSERT INTO vehicles (...) VALUES ('{vid}', ...);\n"

write_file("/tmp/seed.sql", sql)
```
