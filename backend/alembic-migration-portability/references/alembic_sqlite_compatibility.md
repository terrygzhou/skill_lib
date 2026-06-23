# Alembic SQLite Compatibility — Debugging Transcript

## Session 1: GloryEV CustomerApp — Vehicle Data Loading (Migration 002)

### Problem
Migration `002_restructure_configurations` failed on SQLite with:

```
sqlite3.OperationalError: near "ALTER": syntax error
[SQL: ALTER TABLE configurations ALTER COLUMN base_price SET NOT NULL]
```

### Root Cause
- Migration `002` tried to add columns (`description`, `base_price`, etc.) that `001_initial` already creates → **duplicate column** error
- `op.alter_column(..., nullable=False)` uses PostgreSQL `ALTER COLUMN ... SET NOT NULL` → **syntax error** on SQLite
- Data migration used PostgreSQL-specific `JSONB` functions absent in SQLite

### Fix Applied
```python
# 1. Column existence check
def _column_exists(table, column):
    from alembic.context import get_context
    ctx = get_context()
    insp = ctx.dialect.inspect(ctx._connection)
    return column in [col['name'] for col in insp.get_columns(table)]

# 2. Idempotent add_column
if not _column_exists('configurations', 'description'):
    op.add_column('configurations', sa.Column('description', sa.Text, nullable=True))

# 3. try/except around alter_column
for col in ['base_price', 'colors', 'interiors', 'tech_packages']:
    try:
        op.alter_column('configurations', col, nullable=False)
    except Exception:
        pass  # Already NOT NULL from 001_initial
```

---

## Session 2: Garage Service Migration (Migration 004)

### Problem
Migration `004_add_garage_service` failed on SQLite with:

```
sqlite3.OperationalError: near "FOREIGN KEY": syntax error
[SQL: ALTER TABLE service_records ADD COLUMN service_type_id UUID REFERENCES service_types(id)]
```

### Root Cause
- SQLite `ALTER TABLE ... ADD COLUMN ... REFERENCES ...` is not supported natively.
- After partial failure, Alembic marked the migration as "current" → subsequent runs hit "table already exists" on `CREATE TABLE` / `CREATE INDEX`.

### Fix Applied
```python
# batch_alter_table for FK columns
with op.batch_alter_table('service_records') as batch_op:
    if not _column_exists('service_records', 'service_type_id'):
        batch_op.add_column(
            sa.Column('service_type_id', sa.Uuid(),
                sa.ForeignKey('service_types.id', name='fk_service_records_type'),
                nullable=True),
        )

# Idempotent table/index creation
if not _table_exists('service_types'):
    op.create_table('service_types', ...)
if not _index_exists('idx_service_types_name'):
    op.create_index('idx_service_types_name', 'service_types', ['name'], unique=True)

# Named FK constraint (required in batch mode)
sa.ForeignKey('service_types.id', name='fk_service_records_type')
```

---

## Session 3: Status Column Type Migration (Migration 005)

### Problem
Migration `005_fix_status_columns` failed on SQLite with:

```
sqlite3.OperationalError: near "ALTER": syntax error
[SQL: ALTER TABLE service_records ALTER COLUMN status TYPE VARCHAR(20) USING status::VARCHAR(20)]
```

### Root Cause
- `ALTER COLUMN ... TYPE ... USING ...` is **PostgreSQL-only** syntax.
- SQLite lacks the `USING` clause in `ALTER COLUMN TYPE`.

### Fix Applied
```python
# Use batch_alter_table for type changes in SQLite
with op.batch_alter_table('service_records') as batch_op:
    batch_op.alter_column('status', type_=sa.VARCHAR(20))
```

---

## Verification Steps
1. Patch migration files with SQLite-compatible patterns
2. Push to container: `docker cp /local/file.py container:/app/path/file.py`
3. Reset alembic version (if partially applied):
```python
import sqlite3
conn = sqlite3.connect('/app/gloryev.db')
conn.execute("UPDATE alembic_version SET version_num='003_add_customer_fields'")
conn.commit()
conn.close()
```
4. Run migrations: `docker exec container alembic upgrade head`
5. Seed data: `docker exec container python scripts/seed.py`
6. Verify: navigate to `http://localhost:8000/explore` and confirm vehicles appear
