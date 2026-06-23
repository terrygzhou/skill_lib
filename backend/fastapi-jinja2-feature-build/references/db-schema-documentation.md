# DB Schema Documentation Generation

**Session:** 2026-06-13 | **Project:** GloryEV_CustomerApp

## Problem
Need to generate comprehensive markdown documentation of all database tables, columns, types, constraints, enums, and indexes.

## Why `execute_code` Cannot Do This Directly
The `execute_code` sandbox cannot run `subprocess.run(["docker", ...])` — Docker commands return empty results from the sandbox. Must use a two-phase approach:

## Two-Phase Pattern

### Phase 1: Dump raw data to temp files via terminal
```bash
cd /path/to/project/mvp_output

# Columns (all tables, excluding alembic)
docker compose exec postgres psql -U gloryev -d gloryev_uat -t -F '|' -c "
SELECT table_name, column_name, data_type, is_nullable, column_default, 
       character_maximum_length, numeric_precision
FROM information_schema.columns
WHERE table_schema='public' AND table_name NOT LIKE 'alembic%'
ORDER BY table_name, ordinal_position
" > /tmp/db_cols.txt

# Constraints (PK + FK)
docker compose exec postgres psql -U gloryev -d gloryev_uat -t -F '|' -c "
SELECT tc.table_name, tc.constraint_type, kcu.column_name, 
       COALESCE(ccu.table_name,''), COALESCE(ccu.column_name,'')
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
LEFT JOIN information_schema.constraint_column_usage ccu ON tc.constraint_name = ccu.constraint_name
WHERE tc.table_schema = 'public' 
  AND (tc.constraint_type = 'PRIMARY KEY' OR tc.constraint_type = 'FOREIGN KEY')
  AND tc.table_name NOT LIKE 'alembic%'
ORDER BY tc.table_name, tc.constraint_type DESC, kcu.ordinal_position
" > /tmp/db_cons.txt

# Enums
docker compose exec postgres psql -U gloryev -d gloryev_uat -t -F '|' -c "
SELECT t.typname, e.enumlabel 
FROM pg_type t JOIN pg_enum e ON t.oid = e.enumtypid
JOIN pg_namespace n ON t.typnamespace = n.oid
WHERE n.nspname = 'public' ORDER BY t.typname, e.enumsortorder
" > /tmp/db_enums.txt

# Indexes (non-PK)
docker compose exec postgres psql -U gloryev -d gloryev_uat -t -F '|' -c "
SELECT tablename, indexname, indexdef 
FROM pg_indexes 
WHERE schemaname = 'public' AND tablename NOT LIKE 'alembic%' AND indexname NOT LIKE '%_pkey'
ORDER BY tablename, indexname
" > /tmp/db_idx.txt
```

### Phase 2: Parse and generate markdown
Write a Python script to the project directory, then run via terminal:

```python
#!/usr/bin/env python3
"""Parse temp files and generate markdown documentation."""

def parse_file(path):
    with open(path) as f:
        return f.read().strip()

# ... see generate_schema.py for full implementation ...
```

```bash
python3 design/db/generate_schema.py
# Output: design/db/db_tables.md
```

## Key Mapping for USER-DEFINED Types
PostgreSQL reports enum columns as `USER-DEFINED` in `information_schema.columns`. Must manually map to actual enum names:

```python
enum_map = {
    ('bookings', 'status'): 'bookingstatus',
    ('vehicle_units', 'status'): 'vehicleunitstatus',
    ('orders', 'status'): 'orderstatus',
    ('payments', 'status'): 'paymentstatus',
    ('payments', 'method'): 'paymentmethod',
    ('hirings', 'status'): 'hiringstatus',
    ('vehicles', 'drivetrain'): 'drivetrain',
    ('users', 'role'): 'userrole',
    ('hiring_plans', 'plan_type'): 'hiringplantype',
    ('vehicle_units', 'source_type'): 'vehicleunitsource',
    ('vehicle_units', 'floorplan_type'): 'floorplantype',
}
```

## Output Format
- **Enums section:** Each enum with its values as backtick-wrapped list
- **Tables section:** Per-table markdown tables showing column, type, nullable, default, PK, FK
- **Indexes section:** Per-table list of non-PK indexes with their definitions

## When to Re-run
After any schema migration (Alembic, direct SQL ALTER TABLE, new enum values).
