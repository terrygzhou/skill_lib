# Customer ID Column Mismatch

## Problem

ORM models used `user_id` as the Python attribute name, but the DB columns are named `customer_id`. SQLAlchemy maps the attribute `user_id` to a column named `user_id`, which doesn't exist in the DB → queries return empty sets or `UndefinedColumnError`.

## Root Cause

Historical naming inconsistency. The original models were written with `user_id`, but migrations created tables with `customer_id` columns.

## Fix

**Option A: Rename the attribute** (preferred)
```python
# Model definition
customer_id: Mapped[uuid.UUID] = mapped_column(
    ForeignKey("customers.id"), nullable=False, index=True
)
```
Bulk-replace all `user_id` → `customer_id` in models, services, routers, and seed scripts.

**Option B: Column aliasing**
```python
# Map Python name to a different DB column
user_id: Mapped[uuid.UUID] = mapped_column(
    Column("customer_id", UUID(as_uuid=True)),
    ForeignKey("customers.id"), nullable=False, index=True
)
```

## Bulk Fix Commands

```python
from hermes_tools import read_file, patch

# Search for user_id references
from hermes_tools import search_files
search_files(pattern="user_id", path="app/services/garage_service.py")

# Bulk replace via execute_code
# Replace all 'user_id' with 'customer_id' in services, routers, seed scripts
```

## Verification

```bash
# Check DB for orphaned records
docker compose exec -T mvp_output-postgres-1 psql -U gloryev -d gloryev_uat \
  -c "SELECT count(*) FROM service_records WHERE customer_id NOT IN (SELECT id FROM customers);"
# Expected: 0 orphans
```

## Key Rule

Always verify ORM model column names match actual DB schema via `\d <table>`. A mismatch is a silent killer — queries return empty sets without throwing an error.