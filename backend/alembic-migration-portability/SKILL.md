---
name: alembic-migration-portability
description: Write Alembic migrations that work on both PostgreSQL and SQLite — column existence checks, ALTER COLUMN fallbacks, conditional data migrations
category: software-development
triggers:
  - Alembic migration fails on SQLite
  - duplicate column name error
  - ALTER COLUMN syntax error
  - PostgreSQL JSONB vs SQLite JSON
  - migration portability
---

# Alembic Migration Portability (PostgreSQL ↔ SQLite)

## Trigger

- `sqlite3.OperationalError: near "ALTER": syntax error`
- `sqlite3.OperationalError: duplicate column name: description`
- Migration works on PostgreSQL but fails on SQLite
- Need migrations that run on both PostgreSQL (production) and SQLite (development/testing)

## Root Cause

Alembic migrations are often written for PostgreSQL and fail on SQLite due to:

1. **Duplicate columns**: Migration adds columns that `001_initial` already creates
2. **`ALTER COLUMN ... SET NOT NULL`**: PostgreSQL syntax not supported by SQLite
3. **`JSONB` type**: PostgreSQL-specific; SQLite uses plain `JSON` (stored as text)
4. **`jsonb_build_array` / `jsonb_build_object`**: PostgreSQL JSON functions absent in SQLite

## Resolution Pattern

### 1. Existence check helpers

```python
def _table_exists(table_name: str) -> bool:
    """Check if a table exists in the database."""
    inspector = sa.inspect(op.get_bind())
    return inspector.has_table(table_name)

def _column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists in a table."""
    inspector = sa.inspect(op.get_bind())
    return column_name in [col['name'] for col in inspector.get_columns(table_name)]

def _index_exists(index_name: str) -> bool:
    """Check if an index exists."""
    inspector = sa.inspect(op.get_bind())
    return index_name in [idx['name'] for idx in inspector.get_indexes(inspector.get_table_names()[0])]
```

> **Note**: Use `op.get_bind()` instead of `get_context()` — it works in both PostgreSQL and SQLite and avoids context access issues.

### 2. Idempotent DDL

```python
# Tables
if not _table_exists('new_table'):
    op.create_table('new_table', ...)

# Columns
if not _column_exists('table', 'col'):
    op.add_column('table', sa.Column('col', sa.Text, nullable=True))

# Indices
if not _index_exists('idx_table_col'):
    op.create_index('idx_table_col', 'table', ['col'])
```

### 3. `try/except` around `alter_column`

```python
# SQLite may not support ALTER COLUMN SET NOT NULL
try:
    op.alter_column('table', 'col', nullable=False)
except Exception:
    pass  # Column is already NOT NULL from initial migration
```

### 4. `batch_alter_table` for SQLite FK columns

SQLite's `ALTER TABLE ... ADD COLUMN ... REFERENCES ...` fails. Use `batch_alter_table`:

```python
with op.batch_alter_table('table') as batch_op:
    batch_op.add_column(
        sa.Column('fk_col', sa.Uuid(),
            sa.ForeignKey('ref_table.id', name='fk_table_ref'),
            nullable=True),
    )
```

> **Critical**: In `batch_alter_table` mode, SQLite requires the `ForeignKey` to have an explicit `name=`. Without it, you get `ValueError: Constraint must have a name`.

### 5. Conditional data migration

```python
old_cols = ['color', 'interior', 'tech_package', 'price']
if any(_column_exists('table', c) for c in old_cols):
    op.execute("""
        UPDATE table
        SET new_json_col = jsonb_build_array(jsonb_build_object(...))
    """)
```

## Pitfalls

### 1. `ALTER TABLE ... ALTER COLUMN ... SET NOT NULL`

PostgreSQL syntax. SQLite 3.x supports it in recent versions, but older SQLite or certain configurations may fail. **Fix**: wrap in `try/except`.

### 2. `JSONB` vs `JSON`

PostgreSQL uses `JSONB`; SQLite stores JSON as `TEXT` via `sa.JSON`. **Fix**: use `sa.JSON` in models; guard `JSONB`-specific raw SQL.

### 3. Migration order assumes old schema

If `001_initial` already creates the target columns, `002` additions are redundant. **Fix**: always check column existence before adding.

### 4. `docker cp` as emergency fix

When `docker build --no-cache` doesn't pick up local file changes (Docker cache bug), use:
```bash
docker cp /local/path/to/file container_name:/container/path/to/file
```

### 5. `batch_alter_table` — Named FK Constraints Required

When adding a foreign key column inside `batch_alter_table`, the `sa.ForeignKey()` **must** have an explicit `name=` argument. Without it, Alembic raises `ValueError: Constraint must have a name`.

```python
# ❌ FAILS on SQLite
with op.batch_alter_table('table') as batch_op:
    batch_op.add_column(sa.Column('fk_col', sa.Uuid(), sa.ForeignKey('ref.id'), nullable=True))

# ✅ WORKS — explicit constraint name
with op.batch_alter_table('table') as batch_op:
    batch_op.add_column(
        sa.Column('fk_col', sa.Uuid(),
            sa.ForeignKey('ref.id', name='fk_table_ref'),
            nullable=True),
    )
```

### 6. `ALTER COLUMN ... TYPE ... USING ...`

This is **PostgreSQL-only** syntax. SQLite's `ALTER TABLE ... ALTER COLUMN ... TYPE ...` lacks the `USING` clause. When a migration does:

```sql
ALTER TABLE table ALTER COLUMN col TYPE VARCHAR(20) USING col::VARCHAR(20)
```

SQLite fails with `sqlite3.OperationalError: near "ALTER": syntax error`.

**Fix**: For type changes in SQLite, you need to recreate the table (batch_alter_table does this internally) or skip the type change for SQLite.

```python
# PostgreSQL: uses ALTER COLUMN TYPE
# SQLite: batch_alter_table recreates the table with the new type
with op.batch_alter_table('table') as batch_op:
    batch_op.alter_column('col', type_=sa.VARCHAR(20))
```

### 7. Alembic marks migration as "current" before execution

When a migration fails partway through, Alembic may have already marked the migration as applied in the `alembic_version` table. On re-run, DDL operations (CREATE TABLE, CREATE INDEX) fail with "already exists". **Fix**: make all DDL idempotent using `_table_exists` and `_index_exists` guards. To recover from a partial run, manually reset the version:

```bash
# Reset alembic version via Python (sqlite3 CLI may not be in container)
docker exec <container> python -c "
import sqlite3
conn = sqlite3.connect('/app/gloryev.db')
conn.execute(\"UPDATE alembic_version SET version_num='003_add_customer_fields'\")
conn.commit()
conn.close()
print('version reset')
"
```

### 8. `batch_alter_table` — Stale temp table from failed runs

When `batch_alter_table` fails partway through, the temp table `_alembic_tmp_<table_name>` is NOT automatically cleaned up. On re-run, SQLite raises `sqlite3.OperationalError: table _alembic_tmp_<table_name> already exists`.

**Fix:** Drop the temp table before calling `batch_alter_table`:

```python
def upgrade():
    # Clean up stale temp table from previous failed run
    op.execute("DROP TABLE IF EXISTS _alembic_tmp_service_records")
    with op.batch_alter_table('service_records') as batch_op:
        batch_op.alter_column('status', type_=sa.VARCHAR(20))
```

**Rule:** Always add `DROP TABLE IF EXISTS _alembic_tmp_<table>` at the top of the migration to ensure idempotency.

### 18. New files in subdirectories invisible to Docker build cache

When creating NEW model/schema files (e.g. `models/model_catalogue.py`, `schemas/vehicle_unit.py`), `docker compose build api` may not pick them up if the subdirectory layer was already cached. Even `docker compose build --no-cache api` can miss them because Docker's `COPY . .` caches by layer hash, not file inventory.

**Symptom:** `ImportError: cannot import name 'NewModel' from 'app.models'` inside container after build, despite the file existing locally and the `__init__.py` import being correct.

**Fix — force image removal before rebuild:**
```bash
# Remove the cached image entirely, then rebuild
docker rmi mvp_output-api 2>/dev/null; docker compose build api
```

**Alternative — `docker cp` each new file:**
```bash
docker compose exec api mkdir -p /app/app/models
docker cp app/models/model_catalogue.py mvp_output-api-1:/app/app/models/
docker cp app/schemas/vehicle_unit.py mvp_output-api-1:/app/app/schemas/
```

**Prevention:** When adding new files alongside `__init__.py` changes, always `docker rmi` the image before `docker compose build`. The `COPY . .` layer will then include the new files in the full context.

**Pitfall — `docker cp` requires the destination directory to exist.** If the container has no `/app/app/scripts/` or similar, `docker cp` fails with "Could not find the file". Run `docker compose exec api mkdir -p /path` first.

### 19. Model↔schema alignment after migration

After adding columns via direct SQL migration, the SQLAlchemy model and Pydantic schemas must match exactly:

- **`nullable` mismatch:** If the column was added `nullable=True` in SQL but the model declares `nullable=False`, SQLAlchemy will reject reads of NULL values. Always declare added columns as `nullable=True` in the model when migrating existing tables.
- **Missing columns:** Columns added directly to the DB but not reflected in the model cause silent data loss. Run `SELECT column_name FROM information_schema.columns WHERE table_name='...'` after migration and cross-check against the model.
- **`from_attributes=True`:** Pydantic schemas reading ORM objects need `model_config = {"from_attributes": True}` — otherwise new nullable fields return errors on serialization.

**Verification pattern:**
```bash
# Inside container, after migration
docker compose exec api python -c "
from app.models import VehicleUnit  # your model
from app.schemas import VehicleUnitResponse  # your schema
print('Models and schemas import OK')
"
```

### 20. `DROP TYPE` is PostgreSQL-only

The SQL command `DROP TYPE IF EXISTS <type_name>` is PostgreSQL-specific. On SQLite, it raises `sqlite3.OperationalError: near "TYPE": syntax error`.

**Fix:** Wrap in `try/except`:

```python
try:
    op.execute("DROP TYPE IF EXISTS servicestatus")
except Exception:
    pass  # SQLite has no TYPE keyword
```

**Rule:** `DROP TYPE` is a PostgreSQL command. Always guard it with `try/except` for cross-DB compatibility.

### 10. `op.create_enum` fails on SQLite

`op.create_enum('status', ['PENDING', 'COMPLETED', 'FAILED'])` creates a PostgreSQL `TYPE`. On SQLite, it raises `sqlite3.OperationalError: near "CREATE": syntax error`.

**Fix:** Replace `op.create_enum` + `sa.Enum` with `sa.Text` + `CheckConstraint` for cross-DB compatibility:

```python
def upgrade():
    op.create_table(
        'memberships',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('status', sa.Text(), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'EXPIRED', 'CANCELLED')",
            name='chk_memberships_status',
        ),
        # ... other columns
    )

def downgrade():
    op.drop_table('memberships')
```

**Rule:** Never use `op.create_enum` in cross-DB migrations. Use `sa.Text` + `CheckConstraint` instead. This works on both PostgreSQL and SQLite.

### 11. Stale migration file version conflict

When a migration file is renamed or replaced (e.g., `006_add_memberships.py` → `006_add_customer_model.py`), the old file may persist inside the container due to Docker's `COPY . .` cache. This causes Alembic to execute the wrong migration.

**Fix:** Explicitly remove the stale file from the container before copying the new one:

```bash
# 1. Remove stale migration from container
docker compose exec api sh -c "rm /app/alembic/versions/006_add_memberships.py"
# 2. Copy the new migration
docker cp alembic/versions/006_add_customer_model.py mvp_output-api-1:/app/alembic/versions/
# 3. Verify file is correct
docker compose exec api cat /app/alembic/versions/006_add_customer_model.py | head -5
```

**Rule:** When renaming or replacing a migration with the same revision prefix, the old file **must** be deleted from the container first. `docker compose build --no-cache` is often insufficient for single-file changes in `alembic/versions/`.

### 12. Unique index duplication

When `unique=True` is set on a SQLAlchemy column, Alembic automatically generates a `CREATE UNIQUE INDEX` statement. If you also call `op.create_index` for the same column, Alembic produces a **duplicate** index creation — one from the column definition and one from the explicit call.

**Symptom:** `DuplicateTableError: relation "ix_table_col" already exists` on migration execution.

**Fix:** Remove the redundant `op.create_index` call — `unique=True` already handles index creation.

```python
# ❌ DUPLICATE — unique=True creates index, then op.create_index creates it again
op.add_column('table', sa.Column('email', sa.Text(), nullable=True, unique=True))
op.create_index('ix_table_email', 'table', ['email'])

# ✅ CORRECT — unique=True is sufficient
op.add_column('table', sa.Column('email', sa.Text(), nullable=True, unique=True))
```

**Rule:** When adding a column with `unique=True`, do NOT add a separate `op.create_index`. The column definition already includes index creation.

### 13. Data migration: `SPLIT_PART` / `POSITION` SQL

When splitting a `full_name` into `first_name`/`last_name` in a migration, PostgreSQL's `SPLIT_PART` and `POSITION` have specific syntax requirements:

- **`POSITION(' ' IN col)`** — uses `IN` keyword. Common mistake: `POSITION(' ', col)` (PostgreSQL function call syntax).
- **`SPLIT_PART(col, ' ', 1)`** — splits on space, takes first part.
- For single-word names, fall back to using the full name as first_name and NULL for last_name.

```sql
UPDATE customers
SET first_name = CASE
    WHEN POSITION(' ' IN full_name) > 0
    THEN SPLIT_PART(full_name, ' ', 1)
    ELSE full_name
END,
last_name = CASE
    WHEN POSITION(' ' IN full_name) > 0
    THEN SUBSTRING(full_name FROM POSITION(' ' IN full_name) + 1)
    ELSE NULL
END;
```

**Rule:** Use `POSITION(' ' IN col)`, not `POSITION(' ', col)`. Always handle single-word names. When seed data lacks real names (e.g., first_name='Customer'), the `CASE` fallback uses the full string as `first_name` and `last_name` stays empty.

### 14. Stale FK constraint cleanup after column rename

When renaming a column from `user_id` to `customer_id`, the migration creates the new column and new FK constraint, but the **old `*_user_id_fkey` constraint persists** alongside it. This leaves duplicate FK constraints on every affected table.

**Fix — drop stale constraints explicitly:**
```sql
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_user_id_fkey;
ALTER TABLE bookings DROP CONSTRAINT IF EXISTS bookings_user_id_fkey;
ALTER TABLE wishlists DROP CONSTRAINT IF EXISTS wishlists_user_id_fkey;
ALTER TABLE memberships DROP CONSTRAINT IF EXISTS memberships_user_id_fkey;
ALTER TABLE invoices DROP CONSTRAINT IF EXISTS invoices_user_id_fkey;
ALTER TABLE service_bookings DROP CONSTRAINT IF EXISTS service_bookings_user_id_fkey;
ALTER TABLE service_records DROP CONSTRAINT IF EXISTS service_records_user_id_fkey;
ALTER TABLE service_feedback DROP CONSTRAINT IF EXISTS service_feedback_user_id_fkey;
ALTER TABLE service_reminders DROP CONSTRAINT IF EXISTS service_reminders_user_id_fkey;
```

**Rule:** After renaming a FK column in a migration, always drop the old constraint. Use `DROP CONSTRAINT IF EXISTS` for idempotency. Do NOT rely on the migration to clean it up automatically — `op.alter_column` renames the column but leaves the old FK constraint intact.

### 15. Customer → User 1:N relationship

When decoupling `Customer` from `User`, add `customer_id UUID REFERENCES customers(id)` to the `User` model. This allows multiple user accounts to reference a single customer identity.

**Model:**
```python
class User(Base):
    customer_id = Column(Uuid, ForeignKey("customers.id"), nullable=True)
    customers = relationship("Customer", back_populates="users")
```

**Rule:** `users.customer_id` should be **nullable** — a user can exist without a linked customer until the business relationship is established. The `Customer` model has `users = relationship("User", back_populates="customer")`.

### 16. Broken Alembic revision chain

**Symptom:** `alembic current` or `alembic upgrade head` fails with:
```
ERROR Could not determine revision id from filename 008_xyz.py
```
Or `alembic check` reports that migration files have no `revision` variable, or multiple files all declare `down_revision = None` (which is only valid for the very first migration).

**Root cause:** Migration files are missing or have incorrect `revision`/`down_revision` declarations. Common causes:
- Migration files generated by different sessions/tools with inconsistent revision IDs
- `001_add_vehicle_units.py` created independently with `down_revision = None` while `001_initial.py` already exists
- File `008` missing its `revision` variable entirely (e.g., uses `from alembic import op, migration` instead of standard imports)

**Diagnosis:**
```bash
# Check alembic version in DB
docker exec <container> python -c "
from app.database import async_session_factory
from sqlalchemy import text
import asyncio
async def check():
    async with async_session_factory() as s:
        r = await s.execute(text('SELECT * FROM alembic_version'))
        print(r.fetchone())
asyncio.run(check())
"

# Check revision chain in migration files
for f in alembic/versions/*.py; do
    rev=$(grep "^revision" "$f" | head -1)
    down=$(grep "^down_revision" "$f" | head -1)
    echo "$f: $rev → $down"
done
```

**Rule:** When the Alembic revision chain is broken and multiple migrations are inconsistent, **do not try to fix the chain piecemeal**. Use direct SQL migration instead (see next section).

### 17. Direct SQL migration when Alembic is broken

When Alembic is unusable (broken revision chain, missing variables, container state mismatch), create tables and columns directly via raw SQL through `async_session_factory`:

```python
"""migrate_vehicle_units.py — direct SQL fallback"""
import asyncio
from sqlalchemy import text
from app.database import async_session_factory

async def migrate():
    async with async_session_factory() as session:
        # Create table
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS vehicle_units (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                vehicle_id UUID NOT NULL REFERENCES vehicles(id),
                customer_id UUID REFERENCES customers(id),
                order_id UUID REFERENCES orders(id),
                vin VARCHAR(17) NOT NULL UNIQUE,
                registration_number VARCHAR(50) UNIQUE,
                status VARCHAR(20) NOT NULL DEFAULT 'allocated',
                purchase_price NUMERIC(12,2),
                delivered_at DATE,
                notes TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """))

        # Check-and-add columns (idempotent)
        result = await session.execute(text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name='orders' AND column_name='vehicle_unit_id'
        """))
        if not result.fetchone():
            await session.execute(text("""
                ALTER TABLE orders ADD COLUMN vehicle_unit_id UUID REFERENCES vehicle_units(id)
            """))

        await session.commit()
        print("Migration complete")

if __name__ == "__main__":
    asyncio.run(migrate())
```

**Deployment to container:**
```bash
# Copy migration script into container
docker cp seed/scripts/migrate_vehicle_units.py mvp_output-api-1:/app/seed/scripts/
# Run it
docker exec mvp_output-api-1 python /app/seed/scripts/migrate_vehicle_units.py
```

**Rule:** When Alembic is broken and blocking progress, use direct SQL migration as a temporary bridge. The script should be idempotent (`IF NOT EXISTS`, `IF NOT column_exists`). Later, when Alembic is repaired, run `alembic check` to verify schema alignment — but do not let a broken Alembic chain block the rest of development.

**Pitfall — heredoc `docker exec` execution:** `docker exec container python << 'EOF'` often fails silently (exit 0, no output). **Always use a script file** copied via `docker cp` instead of heredoc stdin. The container's Python will execute the file reliably.

**Pitfall — `docker exec python -c "..."` with complex scripts:** Multi-line Python via `-c` flag is error-prone with shell quoting. For anything beyond one-liners, write to a file and execute that file.

## Related Skills

- `sqlalchemy-relations` — FK relationship configuration
- `docker-compose-deployment` — container rebuild and file sync issues

## References

- `references/alembic_sqlite_compatibility.md` — session-specific debugging transcript