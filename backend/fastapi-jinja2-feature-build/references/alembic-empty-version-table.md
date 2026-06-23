# Alembic: Empty Version Table with Existing Schema

## Problem
DB has all tables (created by SQLAlchemy `metadata.create_all()`), but `alembic_version` table is empty or missing. Running `alembic upgrade head` replays `001_initial` and fails with `DuplicateObjectError: type "userrole" already exists`.

## Session: GloryEV CustomerApp (2026-06-06)
```
# Check current version — returns nothing
alembic current

# Stamp to last known migration
alembic stamp 002_restructure_configurations

# Now upgrade runs the new migration (003_add_customer_fields)
alembic upgrade head
# INFO  [alembic.runtime.migration] Running upgrade 002_restructure_configurations -> 003_add_customer_fields
```

## Root Cause
- `metadata.create_all()` creates tables at startup, bypassing Alembic
- `alembic_version` table may not exist or be empty
- Alembic assumes it needs to run from the beginning

## Fix
1. Identify the last migration that matches the current DB schema
2. `alembic stamp <revision_id>` to tell Alembic the DB is already at that state
3. `alembic upgrade head` to run only the new migrations

## Prevention
- Always maintain Alembic migrations in sync with SQLAlchemy models
- Use `alembic current` before upgrading to check the version
- Prefer Alembic over `metadata.create_all()` for production deployments