# DB Schema Discovery & Seed Data Patterns

**Project:** GloryEV_CustomerApp | **DB:** `gloryev_uat` on `mvp_output-postgres-1`

## Discovery Commands

Always run these in the PostgreSQL container before writing seed/migration scripts:

```bash
# Full table structure
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "\d table_name"

# Enum values (REQUIRED for INSERT/UPDATE — wrong values cause silent failures)
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "SELECT unnest(enum_range(NULL::enum_type_name))"

# Column details
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "
SELECT column_name, data_type, is_nullable FROM information_schema.columns
WHERE table_name = 'table_name' ORDER BY ordinal_position;"
```

## Known Enum Values

### `orderstatus`
`new`, `deposit_pending`, `deposit_paid`, `confirmed`, `in_production`, `transit`, `arrived`, `handover_scheduled`, `handover_completed`, `delivered`, `cancelled`

### `paymentmethod`
`stripe`, `bank_transfer`, `other`

### `paymentstatus`
`pending`, `completed`, `refunded`

### `bookingstatus`
`confirmed`, `cancelled`, `completed`

### `notification_type`
Check with `enum_range(NULL::notification_type)` — varies by version.

### `membership_tier`
`bronze`, `silver`, `gold` (verify current values)

## Common Schema Drift (Model vs Actual DB)

| Assumption | Reality |
|---|---|
| `order.status = 'completed'` | No such enum value — use `delivered` |
| `payment.method = 'credit_card'` | No such enum — use `stripe` |
| `service_records.created_at` | Column does NOT exist |
| `customer_cases.case_number` | Required NOT NULL — generate as `CASE-YYYY-NNN` |
| `customer_case_messages.sender_type` | Column is `role` (customer/agent) |
| `customer_case_messages.message` | Column is `body` |
| `notifications.body` | Column is `message` |
| `notifications.type` | Is enum `notification_type` — verify values |

## Seed Script Template

```python
"""Seed data script — idempotent, safe to re-run."""
import sys, uuid
sys.path.insert(0, '/app')
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.config import get_settings

settings = get_settings()
engine = create_async_engine(settings.database_url, echo=False)

def uid(suffix: str) -> str:
    """Deterministic UUID5 — safe for re-runs with ON CONFLICT."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"gloryev-{suffix}"))

CUST_ID = "customer-uuid-here"

async def main():
    async with engine.connect() as conn:
        o1 = uid("order-1")
        await conn.execute(text(f"""
            INSERT INTO orders (id, customer_id, status, total_price, ...)
            VALUES ('{o1}', '{CUST_ID}', 'delivered', 45990.00, ...)
            ON CONFLICT (id) DO NOTHING
        """))
        await conn.commit()
        print("✅ Seed data inserted")

import asyncio
asyncio.run(main())
```

## Running Seed Scripts

```bash
docker cp scripts/seed_xyz.py mvp_output-api-1:/app/scripts/seed_xyz.py
docker exec mvp_output-api-1 python3 /app/scripts/seed_xyz.py
```

## Debugging Enum Failures

When you see `invalid input value for enum <type>: "<value>"`:
1. Run `SELECT unnest(enum_range(NULL::<type>))` to see valid values
2. Replace with correct enum value
3. Re-run — `ON CONFLICT` makes it safe to retry

## Table-Specific Notes

### `vehicle_units`
- `plate_num`: VARCHAR(20), unique — Australian plates (GLR, VXJ, BYO format)
- `status`: VARCHAR — `delivered`, `used`, `returned` are hireable; `allocated` = sold
- `customer_id`: FK to `customers` — ownership link
- `vehicle_id`: FK to `vehicles` — which model

### `customer_cases`
- Requires `case_number` (NOT NULL) and `type` (NOT NULL)
- `messages` column is JSON array — seed with `'[]'`
- Case types: `technical`, `warranty`, `software`, `body_work`, `billing`

### `memberships`
- `tier`: enum — `bronze`, `silver`, `gold`
- `points_balance`: INTEGER
- Update: `UPDATE memberships SET tier = 'gold', points_balance = 2500 WHERE customer_id = '...'`
