# PostgreSQL Enum Creation Pattern

## The Problem
SQLAlchemy `SAEnum` does NOT auto-create PostgreSQL `ENUM` types. You must create them explicitly.

## Idempotent Enum Creation (Idempotent Seeding)

For seed scripts that may run multiple times, use `DO $$` blocks with `IF NOT EXISTS`:

```sql
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'hiringstatus') THEN
        CREATE TYPE hiringstatus AS ENUM ('pending', 'under_review', 'approved', 'paid', 'active', 'returned', 'completed', 'cancelled', 'declined');
    END IF;
END$$;
```

**Multiple enums in one block:**
```python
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
```

## ORM Model Declaration

```python
class HiringStatus(str, Enum):
    PENDING = "pending"
    # ...

status: Mapped[HiringStatus] = mapped_column(
    SAEnum(HiringStatus, values_callable=lambda e: [v.value for v in e])
)
```

## Table DDL References the Type

```sql
CREATE TABLE hirings (
    status hiringstatus NOT NULL DEFAULT 'pending',
    -- ...
);
```

## Symptoms When Missing

```
ProgrammingError: type "hiringstatus" does not exist
```

## Rule
Always create enum types via raw DDL BEFORE creating tables that reference them. The ORM will NOT do this for you. Use `DO $$ ... END$$` blocks with `IF NOT EXISTS` for idempotent seed scripts.

## Session Source
- GloryEV hiring feature, 2026-06-12
- Tables: `hirings`, `hiring_plans`
- DB: `gloryev_uat` (PostgreSQL)
