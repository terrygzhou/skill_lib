# Seed Data Consolidation Pattern

## Problem

Multiple scattered seed scripts (15+ files) across `seed/scripts/` and `scripts/` directories, each seeding different tables with no orchestration. Hard to reason about dependencies, idempotency, and table creation order.

## Solution: Single Master `seed_all.py`

### Key Design Decisions

1. **Use `init_db()` from `app.database`** — Don't try to call `engine.run_sync()` on an `AsyncEngine` (doesn't exist). Use the existing `init_db()` function which properly uses `engine.begin() + run_sync(Base.metadata.create_all)`.

2. **Create enums BEFORE `create_all`** — PostgreSQL enum types referenced in ORM models must exist before `metadata.create_all()` is called, or the CREATE TABLE will fail with `type does not exist`.

3. **Deterministic UUIDs** — Use fixed UUID constants at the module level. This makes the script reproducible and allows other scripts to reference the same entities.

4. **Idempotent execution** — Check table counts, clear if data exists. Use `ON CONFLICT DO NOTHING` for individual inserts where possible.

5. **One session per logical section** — Don't hold one massive session open for all 30+ tables. Use separate `async with async_session_factory()` blocks to keep transactions short.

### Structure

```python
# ── Fixed UUIDs for deterministic seeding ──────────────────────
TERRY_USER_ID = uuid.UUID("162c2eba-4cac-4c48-ade4-1c728d98c09d")
TERRY_CUST_ID = uuid.UUID("ddd9ac24-13e7-42f5-877c-44554bb6eb35")

# ── Table creation via SQLAlchemy models ──────────────────────
async def ensure_hiring_tables(session):
    """Create hiring tables/enums via raw SQL IF NOT EXISTS."""
    from app.models.hiring import HiringPlan, Hiring
    # ... raw SQL CREATE TABLE IF NOT EXISTS

async def clear_seed_data(session):
    """Delete all seed data in reverse FK order."""
    tables = [
        "case_messages", "inquiries", "support_cases",
        "wishlist_items", "service_feedback", "service_reminders", "invoices",
        "service_records", "service_bookings",
        "membership_rewards", "memberships",
        "payments", "order_items", "documents",
        "bookings", "orders",
        "hirings", "hiring_plans",
        "vehicle_units", "configurations", "vehicle_images",
        "vehicles", "customers", "users",
    ]
    for table in tables:
        await session.execute(text(f"DELETE FROM {table};"))
    await session.commit()

# ── Main seed function ──────────────────────────────────────
async def seed():
    # 1. Create enums (must exist before create_all)
    async with async_session_factory() as session:
        for type_name, values in [
            ('hiringplantype', ['trial', 'short', 'medium', 'long']),
            ('hiringstatus', ['pending', 'under_review', 'approved', 'paid', 'active', 'returned', 'completed', 'cancelled', 'declined']),
            ('pickuppreference', ['morning', 'afternoon']),
        ]:
            await session.execute(text(f"""
                DO $$ BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = '{type_name}') THEN
                        CREATE TYPE {type_name} AS ENUM ({','.join(f"'{v}'" for v in values)});
                    END IF;
                END$$;
            """))
        await session.commit()

    # 2. Create all tables from SQLAlchemy models
    from app.database import init_db
    await init_db()

    # 3. Clear or skip existing data
    async with async_session_factory() as session:
        user_count = await session.execute(text("SELECT count(*) FROM users"))
        if user_count.scalar_one() > 0:
            await clear_seed_data(session)
            await ensure_hiring_tables(session)
        else:
            await ensure_hiring_tables(session)

        # 4. Seed all data — one section per table group
        # ... INSERT with ON CONFLICT DO NOTHING ...

asyncio.run(seed())
```

### Anti-Patterns to Avoid

| Anti-pattern | Problem | Fix |
|---|---|---|
| `engine.run_sync(...)` on `AsyncEngine` | `AttributeError: 'AsyncEngine' object has no attribute 'run_sync'` | Use `engine.begin() as conn: await conn.run_sync(...)` or the project's `init_db()` |
| `session.run_sync(...)` | `AttributeError: 'AsyncSession' object has no attribute 'run_sync'` | Same fix |
| Creating enums after `create_all()` | `ProgrammingError: type does not exist` | Create enums first in a separate session |
| One session for all 30+ tables | Transaction timeout (60-180s) | Multiple session blocks |
| Hardcoded non-UUID strings in UUID columns | `InvalidTextRepresentationError` | Use valid UUID format or `gen_random_uuid()` |
| Shadowing module imports inside functions | `UnboundLocalError: local variable referenced before assignment` | Don't re-import inside function bodies |

### Execution

```bash
# Inside running container
docker exec mvp_output-api-1 python seed/scripts/seed_all.py
```

### Consolidation Checklist

When consolidating seed scripts:
1. List all existing seed scripts and their target tables
2. Query the DB for current record counts (baseline)
3. Extract INSERT data from each script → convert to Python dicts
4. Build unified `seed_all.py` with all table groups
5. Add `ensure_*_tables()` functions for new tables created outside Alembic
6. Add `clear_seed_data()` with correct FK deletion order
7. Test: `docker exec <container> python seed/scripts/seed_all.py`
8. Verify: count all tables match expected values
9. Delete obsolete scripts after verification

### Removing Obsolete Scripts

After verification, remove:
- `seed/scripts/` — all individual scripts except `seed_all.py`
- `scripts/` — DB-specific one-offs (`create_hiring_tables.py`, `add_hiring_payment.py`, `add_plate_num.py`, `seed_terry_data.py`, `seed_ownership.py`, `generate_vehicle_images.py`, `update_vehicle_images.py`)
- `seed/data/` — redundant JSON files (data is now in the master script)
