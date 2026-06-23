---
name: sqlalchemy-orm
description: "SQLAlchemy ORM patterns — bidirectional relationships, FK disambiguation, UUID handling, async seeding, enum sync, schema visualization, and container hot-patching workflows."
category: software-development
---

# SQLAlchemy ORM

Comprehensive patterns for SQLAlchemy ORM workflows in async Python applications (FastAPI + PostgreSQL). Covers relationship configuration, FK resolution, UUID handling, async seeding, enum synchronization, ER diagram generation, and Docker container hot-patching.

## When to use

- Defining or debugging SQLAlchemy model relationships (bidirectional, M:N, circular FKs)
- Resolving `AmbiguousForeignKeysError`, `NoForeignKeysError`, or `InvalidRequestError`
- Converting string UUIDs for ORM queries
- Seeding databases with async SQLAlchemy sessions
- Synchronizing PostgreSQL enum types with ORM models
- Generating ER diagrams from SQLAlchemy models
- Hot-patching model files into running Docker containers

---

## 1. Relationships & Foreign Keys

### Bidirectional Relationships with Multiple FKs

When two models have **multiple foreign key columns** between them, SQLAlchemy cannot determine which FK to use for `relationship()`.

```python
# Source model — specify the FK column explicitly
invoice = relationship(
    "Invoice",
    foreign_keys=[invoice_id],
)

# Target model — specify FK and back_populates
service_record = relationship(
    "ServiceRecord",
    foreign_keys=[service_record_id],
    back_populates="invoice",
)
```

### Resolving AmbiguousForeignKeysError

**Root cause:** Multiple columns on a model reference the same target table.

**Fix:** Always specify `foreign_keys=[column_name]` in the relationship.

**Alternative — unidirectional relationship:** When `back_populates` + `remote_side` causes import-order issues:
```python
invoice = relationship("Invoice", foreign_keys=[invoice_id])  # one-way, no back_populates
```

### Mutual FK Disambiguation

When two tables have **two FK columns** connecting them:

**Strategy A (preferred) — Eliminate the redundant FK:** Remove the second FK declaration and keep only one directional FK. The other column becomes a plain `UUID` for app-level lookups.

**Strategy B — `primaryjoin` string disambiguation:**
```python
membership = relationship(
    "Membership", back_populates="customer",
    primaryjoin="memberships.customer_id = customers.id",
)
```

### NoForeignKeysError — Missing ForeignKey on relationship columns

**Symptom:** `NoForeignKeysError: Could not determine join condition...`

**Fix:** Add `ForeignKey` to the column:
```python
customer_id: Mapped[uuid.UUID] = mapped_column(
    Uuid, ForeignKey("customers.id"), nullable=False, index=True
)
```

**Rule:** Every column that participates in a `relationship()` MUST have a `ForeignKey` annotation.

### InvalidRequestError — Missing back_populates target

**Symptom:** `Mapper 'Mapper[Customer(customers)]' has no property 'service_bookings'`

**Fix:** Ensure BOTH sides declare the relationship:
```python
# Child
customer = relationship("Customer", back_populates="service_bookings")

# Parent — MUST include the reverse side
service_bookings = relationship("ServiceBooking", back_populates="customer")
```

### Cascade & Delete Patterns

**1:1 auto-enrollment with cascade delete:**
```python
membership = relationship(
    "Membership", back_populates="customer",
    cascade="all, delete-orphan",
)
```

**Circular FK cascade deletes:** Temporarily drop one constraint, delete in dependency order (leaf → root), restore:
```sql
ALTER TABLE invoices DROP CONSTRAINT invoices_service_record_id_fkey;
DELETE FROM service_records;
DELETE FROM invoices;
ALTER TABLE invoices ADD CONSTRAINT invoices_service_record_id_fkey
  FOREIGN KEY (service_record_id) REFERENCES service_records(id);
```

### Many-to-Many Association Tables

**Catalog model vs Physical unit distinction:**
- **Catalog model (type):** M:N makes sense — multiple customers can own the same model type
- **Physical unit (instance):** Use 1:N FK — each physical unit belongs to one owner

```python
class CustomerVehicle(Base):
    __tablename__ = "customer_vehicles"
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id"))
    vehicle_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("vehicles.id"))
    # ownership metadata: registration_number, purchase_date, status, etc.
```

### Physical Unit Entity (VehicleUnit pattern)

When tracking individual physical instances (VIN, plate) and their ownership lifecycle:
- `VehicleUnit` has `vehicle_id → vehicles.id` (catalog model) and `customer_id → customers.id` (nullable, set on delivery)
- Propagate `vehicle_unit_id` to all dependent models (Order, ServiceRecord, ServiceBooking, etc.)

### lazy="selectin" Cascade — Query Timeout

**NEVER** use `lazy="selectin"` on model-level `relationship()` when a model has 3+ relationships. Strip all `lazy="selectin"` from model files; control eager loading explicitly in the service layer via `.options(selectinload(...))`.

---

## 2. UUID Handling

### String → UUID Conversion

Any value arriving as a string (path params, JWT claims, request bodies, query params) must be converted to `uuid.UUID` before SQLAlchemy queries.

```python
from uuid import UUID

vehicle = await db.get(Vehicle, UUID(vehicle_id))
result = await db.execute(select(Order).where(Order.user_id == UUID(user_id)))
```

**Pitfall — double conversion:** Once a value is converted to `uuid.UUID`, reuse the variable. Calling `uuid.UUID()` on it again raises `AttributeError: 'UUID' object has no attribute 'replace'`.

### db.get() + model_validate() — MissingGreenlet

`db.get(Model, id)` returns lazy proxies. When `Pydantic.model_validate()` accesses child collections, it triggers lazy loads inside a non-greenlet context → `MissingGreenlet`.

**Fix:** Use `select().options(selectinload(...))` instead of `db.get()` when child collections need serialization.

```python
result = await db.execute(
    select(Order).where(Order.id == UUID(order_id)).options(selectinload(Order.items))
)
order = result.scalar_one_or_none()
return OrderResponse.model_validate(order)
```

### Full-layer user_id → customer_id Mismatch

After model FK renames, audit ALL four layers: service, router, schema, model. A mismatch in any single layer causes 500 errors or silent query failures.

---

## Enum Synchronization

### PostgreSQL Enum Types

When using SQLAlchemy `str, Enum` mapped to PostgreSQL, you **MUST create the PostgreSQL enum types explicitly**. SQLAlchemy's `SAEnum` maps Python values to DB types, but it does NOT auto-create the PostgreSQL `ENUM` type on first insert.

**Workflow:**
1. Create the PostgreSQL type before any INSERT — use `DO $$` for idempotent seeding:
```sql
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'hiringstatus') THEN
        CREATE TYPE hiringstatus AS ENUM ('pending', 'under_review', 'approved', 'paid', 'active', 'returned', 'completed', 'cancelled', 'declined');
    END IF;
END$$;
```
2. ORM model uses `SAEnum` with `values_callable`:
```python
class HiringStatus(str, Enum):
    PENDING = "pending"
    # ...
status: Mapped[HiringStatus] = mapped_column(
    SAEnum(HiringStatus, values_callable=lambda e: [v.value for v in e])
)
```
3. Table DDL references the type directly:
```sql
CREATE TABLE hirings (
    status hiringstatus NOT NULL DEFAULT 'pending',
    -- ...
);
```

**Symptom when missing:** `ProgrammingError: type "hiringstatus" does not exist`

**Rule:** Always create enum types via raw DDL BEFORE creating tables that reference them. The ORM will NOT do this for you. Use `DO $$ ... END$$` blocks with `IF NOT EXISTS` for idempotent seed scripts.

### PostgreSQL Enum Types

Raw SQL table creation must match ORM enum types exactly:
```sql
CREATE TYPE vehicleunitstatus AS ENUM ('allocated', 'in_production', 'delivered');
```

```python
class VehicleUnitStatus(str, Enum):
    ALLOCATED = "allocated"
    IN_PRODUCTION = "in_production"
    DELIVERED = "delivered"

status: Mapped[VehicleUnitStatus] = mapped_column(
    SAEnum(VehicleUnitStatus, values_callable=lambda e: [v.value for v in e])
)
```

### Enum .value Comparison

SAEnum columns store string values in PostgreSQL. Always use `.value` when comparing:
```python
# CORRECT
stmt = select(VehicleUnit).where(VehicleUnit.status.in_([VehicleUnitStatus.DELIVERED.value]))

# WRONG — silent no-match
stmt = select(VehicleUnit).where(VehicleUnit.status.in_([VehicleUnitStatus.DELIVERED]))
```

#### Pydantic Schema Type Mismatch — `date_from_datetime_inexact`

When a SQLAlchemy model uses `TIMESTAMPTZ` columns (`created_at`, `updated_at`), the ORM returns `datetime` objects. If your Pydantic schema declares `date`, validation fails:

```
PydanticValidationError: date_from_datetime_inexact
```

**Fix:** Use `datetime` in the Pydantic schema for `TIMESTAMPTZ` columns:
```python
from datetime import datetime  # NOT date

class HiringResponse(BaseModel):
    created_at: datetime
    updated_at: datetime
```

**Rule of thumb:** `TIMESTAMPTZ` → `datetime`, `DATE` → `date`, `TIME` → `time`.

---

## 4. Async Seeding

### Idempotent vs Destructive Seeds

**Standalone seed (idempotent):** Check if data exists before creating.
**Master seed (destructive):** `TRUNCATE TABLE ... CASCADE` + recreate.

### FK Dependency Ordering

Flush children before linking FK references:
```python
session.add(unit)
await session.flush()  # unit.id is now assigned
order.vehicle_unit_id = unit.id
```

### Post-seed Validation

1. Verify counts: `SELECT count(*) FROM <table>`
2. FK integrity: `LEFT JOIN ... WHERE fk IS NULL` for required FKs
3. Zero orphans before declaring success

### TRUNCATE List Maintenance

When TRUNCATE fails with `UndefinedTableError`, the table list contains names that don't match model `__tablename__` attributes.

**Fix workflow:**
1. List actual tables in the DB:
```bash
docker exec <container> python3 -c "
import asyncio
from app.database import async_session_factory
from sqlalchemy import text
async def c():
 async with async_session_factory() as s:
  r=await s.execute(text('SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = chr(112)||chr(117)||chr(98)||chr(108)||chr(105)||chr(99) ORDER BY tablename'))
  for row in r.fetchall(): print(row[0])
asyncio.run(c())
"
```
2. Cross-reference with `grep __tablename__ app/models/*.py`
3. Remove any table from the TRUNCATE list that doesn't appear in both

**Common mismatches:**
- Model uses `__tablename__ = "customer_case_messages"` but seed list has `"care_case_messages"`
- Model file exists but isn't imported in `__init__.py` → table never created → TRUNCATE fails

### Parent Table Not in TRUNCATE — Duplicate Key After Clear

When TRUNCATE CASCADE only clears dependent tables but parent rows persist, subsequent INSERT fails with `UniqueViolationError`.

**Fix — DELETE + expunge_all:**
```python
await clear_seed_data(session)  # TRUNCATE dependents
await session.execute(text("DELETE FROM customers"))
await session.commit()
session.expunge_all()  # Clear SQLAlchemy unit-of-work cache
```

`session.expunge_all()` alone is NOT enough if the parent table wasn't truncated. You need the explicit `DELETE` + `commit()` cycle.

### Null Parent Fields — UI Shows Gradient Instead of Data

When a parent field (e.g., `vehicles.image_url`) is `NULL` but child tables (`vehicle_images`) have data, templates activate fallback styling (gradient backgrounds, empty states) instead of showing real content.

**Debug:** Check parent field population:
```python
r = await s.execute(text("SELECT brand, model, image_url FROM vehicles"))
for row in r.fetchall():
    print(row[0], row[1], row[2])  # NULL → UI fallback active
```

**Fix:** Set the field during creation from a mapping:
```python
for idx, row in enumerate(vehicle_data):
    img_path = IMAGE_MAP[idx] if idx < len(IMAGE_MAP) else None
    v = Vehicle(..., image_url=img_path, ...)
```

### asyncpg Limitations

asyncpg cannot execute `DO $$` PL/pgSQL anonymous blocks. Use standalone DDL: `DROP TYPE IF EXISTS <type>`.

### Model Column Discovery (Avoid UndefinedColumnError Cascades)

When creating tables via raw SQL DDL, you MUST match every column the SQLAlchemy model expects. Missing even one column causes `UndefinedColumnError` — and you won't discover the next missing column until you fix the first one.

**Right approach — inspect the model first:**
```python
from app.models.hiring import Hiring
for col in Hiring.__table__.columns:
    print(f'{col.name}: {col.type}, nullable={col.nullable}')
```

This dumps the complete column signature. Copy the output directly into your DDL.

**Wrong approach — guess at DDL, iterate through errors:** Each iteration takes a rebuild cycle (30-60s). We hit 13 consecutive `UndefinedColumnError` failures doing it wrong before switching to model inspection.

**Rule:** Always run model column discovery BEFORE writing raw SQL CREATE TABLE statements for ORM-backed tables.

---

## 5. Schema Visualization (ERD Generation)

### Workflow

1. Scan model files: `search_files(pattern="__tablename__", path="app/models")`
2. Extract table names, columns, PKs, FKs, relationships
3. Generate Mermaid `erDiagram` syntax
4. Output as `design/erd.md` (Obsidian) + `design/erd.html` (browser)
5. Validate rendering

### ERD Syntax Rules

- Entity names: lowercase snake_case matching DB schema
- Column syntax: `type column_name [PK|UK]` — **NO `FK` suffix** (causes parse errors)
- FK relationships expressed via relationship lines: `EntityA }o--o{ EntityB : "label"`
- Group entities by domain with `%%` comments
- For 15+ tables, split into logical sections

### Column Type Mapping

| SQLAlchemy | Mermaid |
|------------|---------|
| Uuid | uuid |
| String(N) | string |
| Integer | int |
| Numeric(p,s) | numeric |
| Boolean | boolean |
| SAEnum | string |

---

## 6. Container Hot-Patching

### Model File Updates

When adding new models or relationships:
1. Copy ALL dependent files, not just the new model
2. Relationship patches require copying both the child model AND parent models with `back_populates`
3. Always import new models in `app/models/__init__.py` and add to `__all__`

### NoReferencedTableError

**Cause:** New model file exists but isn't imported in `__init__.py`. SQLAlchemy's `Base.metadata` only knows about imported models.

**Fix:** Add `from app.models.vehicle_unit import VehicleUnit` to `__init__.py`.

### Bulk Patching

Use `execute_code` with `ast.parse()` validation after bulk patches:
```python
content = open("app/models/order.py").read()
content = content.replace(old, new)
ast.parse(content)  # validate before writing
```

---

## 7. Pagination

### Deterministic Ordering (CRITICAL — Non-Deterministic Offset Bug)

**Symptom:** Pages 1, 2, 3 return overlapping items. Page 2 shares rows with Page 1. `total` count is correct but items shift.

**Root cause:** All rows share the same timestamp (e.g., bulk-seeded data). `ORDER BY created_at DESC` produces non-deterministic row ordering because the DB can return rows with equal sort values in any order. OFFSET then selects from a different physical ordering each call.

**Fix — Always add a deterministic secondary sort key:**
```python
# ❌ Wrong — non-deterministic when timestamps collide
query = select(Customer).order_by(Customer.created_at.desc())

# ✅ Correct — tiebreak on id for fully deterministic ordering
query = select(Customer).order_by(Customer.created_at.desc(), Customer.id.asc())
```

**Rule:** Every `ORDER BY` used with `OFFSET`/`LIMIT` MUST end with the primary key (`id ASC` or `id DESC`) as a tiebreaker. This is not optional — duplicate timestamps are extremely common in seeded/test data.

### Pagination with SQLAlchemy async — `with_only_columns()` Mutation Bug

**Symptom:** `total` count returns wrong number (often equals page size or 1). Pagination returns wrong total.

**Root cause:** `query.with_only_columns(func.count()).order_by(None)` MUTATES the original query object. If the query already has `.offset(N).limit(M)` applied, those constraints leak into the count query, producing `total = page_size` instead of actual total. Even calling `with_only_columns()` without prior offset/limit can cause issues on subsequent reuse of the query variable.

**Fix — Build independent count query via subquery:**
```python
from sqlalchemy import func, select

# ✅ Correct — subquery isolates count from the original query
count_stmt = select(func.count()).select_from(query.subquery())
total = await session.scalar(count_stmt)

# ✅ Items query — apply offset/limit to the ORIGINAL query
items_result = await session.execute(query.offset(offset).limit(limit))
items = items_result.scalars().all()
```

**Anti-patterns:**
```python
# ❌ Mutates query — offset/limit leak into count
count_query = query.with_only_columns(func.count()).order_by(None)

# ❌ Clones but can still inherit compiled-state issues
count_query = query.add_column(func.count()).order_by(None)
```

**Complete pagination helper:**
```python
async def paginate(session: AsyncSession, query, offset: int = 0, limit: int = 25):
    # Count via subquery — never mutates the original
    count_stmt = select(func.count()).select_from(query.subquery())
    total = await session.scalar(count_stmt) or 0

    # Items with offset/limit
    items_result = await session.execute(query.offset(offset).limit(limit))
    items = items_result.scalars().all()

    page = (offset // limit) + 1 if limit > 0 else 1
    pages = (total + limit - 1) // limit if limit > 0 else 0

    return {"items": items, "total": total, "page": page, "per_page": limit, "pages": pages}
```

## Related Skills

- `docker-compose-deployment` — Container management, docker cp, rebuild loops
- `fastapi-jinja2-feature-build` — Full-stack feature development
- `alembic-migration-portability` — Database migrations

## Linked References

- `references/enum-type-creation.md` — Idempotent enum creation with DO $$ blocks
- `references/seed-consolidation.md` — Master seed script pattern, model column discovery, cleanup workflow
- `references/circular-fk-cascade-delete.md` — Circular FK cascade delete workaround
- `references/vehicle-unit-ownership-pattern.md` — VehicleUnit ownership tracking pattern
- `references/no_foreign_keys_error.md` — Diagnosing NoForeignKeysError
- `references/model-to-seed-pipeline.md` — Model-to-seed data pipeline
- `references/fk-integrity-validation.md` — Post-seed FK integrity checks
- `references/vehicleunit-seeding.md` — VehicleUnit seeding patterns
- `references/mutual-fk-disambiguation.md` — Mutual FK disambiguation patterns
- `references/sqlalchemy_ambiguous_fk_fix.md` — Ambiguous FK fix patterns
- `references/back_populates_mismatch.md` — Resolving back_populates mismatches
