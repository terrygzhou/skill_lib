# SQLAlchemy UUID String Mismatch — Session Log

## Symptom
Frontend shows `"Order failed: Unknown error"` after clicking "Place Order".

## Root Cause
`AttributeError: 'str' object has no attribute 'hex'`

JWT tokens return `user_id` as a plain string (e.g., `"8214a402-f8f7-4c8d-9b70-fcdce68ec1c9"`). SQLAlchemy UUID columns expect `uuid.UUID` objects for both **query lookups** and **model instantiation**. Passing a raw string causes `sqlalchemy/sql/sqltypes.py` to call `.hex` on the string → crash.

## Two Failure Modes
1. **Query lookup** — `db.get(Model, id)` or `.where(Column == id)` crashes when `id` is a string.
2. **Model instantiation** — `Model(user_id=user_id, ...)` crashes on `db.commit()` when `user_id` is a string.

## Fix Applied (in `order_service.py`)
```python
from uuid import uuid4, UUID

# Fix 1: Query lookups
user = await db.get(User, UUID(user_id))
stmt = select(Order).where(Order.user_id == UUID(user_id))

# Fix 2: Model instantiation
order = Order(user_id=UUID(user_id), ...)
```

## Frontend Impact
When the backend crashes, it returns a 500 HTML error page. The frontend `fetch().json()` fails → empty `{}` → JS displays "Unknown error" fallback.

**Cascade:** `AttributeError` → 500 HTML → `res.json()` throws → `err = {}` → `err.detail || err.message || 'Unknown error'` → user sees "Order failed: Unknown error".

## Verification
- Post-fix logs: zero `AttributeError` after deployment time (07:07)
- Checkout endpoint returns 200 with order + payment data
- Order created with status `deposit_pending`
- Payment created with status `pending`

## Lesson
**Always convert JWT string IDs to `UUID()` before any SQLAlchemy interaction.** Both query and insert paths need the conversion. Fixing only one path leaves the other broken.
