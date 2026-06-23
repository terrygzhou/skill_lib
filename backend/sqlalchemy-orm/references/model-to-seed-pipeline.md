# Model → ERD → Seed Pipeline

## Context
When an ERD entity has no backing ORM model or DB table, the gap must be closed end-to-end: create the model, register it, add relationships, create the table, and seed data. This workflow ran during the `vehicle_images` discovery — the ERD referenced `vehicle_images` but no model, table, or seed existed.

## Checklist (complete all steps)

1. **Create the model** — `app/models/<name>.py` with `__tablename__`, columns, `Base` inheritance, and a `relationship()` back to parent
2. **Register in `__init__.py`** — Add `from app.models.<name> import <ModelClass>` and append to `__all__`
3. **Add parent relationship** — Add `relationship()` to the parent model (e.g., `Vehicle.images = relationship("VehicleImage", cascade="all, delete-orphan")`)
4. **Create DB table** — Either via Alembic migration or direct `CREATE TABLE IF NOT EXISTS` in psql
5. **Update seed script** — Add import, add to TRUNCATE list, add seed loop in `seed_all.py`
6. **Deploy to container** — `docker cp` all changed files (model, `__init__.py`, parent model, seed script)
7. **Re-run seed** — `docker exec <container> python -m seed.scripts.seed_all`
8. **Verify** — Check seed output counts match expectations, query DB with `SELECT count(*) FROM <table>`

## Common Errors
- `ModuleNotFoundError` — model file not in container or not imported in `__init__.py`
- `could not assemble any primary key columns` — missing or malformed `primary_key=True` on ID column
- `primary_key_index` warning — use `primary_key=True` not `primary_key_index=True` (SQLAlchemy 2.x)
- FK constraint failures on seed — ensure TRUNCATE order respects dependencies (children before parents)
