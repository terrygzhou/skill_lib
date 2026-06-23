# Order Checkout Triple-Failure Cascade

## Context

GloryEV MVP customer app. Vehicle configurator → "Place Order" → checkout API → persistent bug.

## User Report

"Order failed: Unknown error" on the frontend when clicking "Place Order" from the vehicle configurator.

## Debugging Path

### Error 1: `NameError: name 'uuid' is not defined`

**Symptom:** `POST /api/v1/orders/checkout` returns 500. Container logs show `NameError`.

**Root cause:** `order_service.py` imports `from uuid import uuid4, UUID` (class import) but uses `uuid.UUID(...)` (module-style reference). The `uuid` module name is not in scope.

**Fix:** Replace all `uuid.UUID(...)` with `UUID(...)` — 6 instances in the file.

```python
# Before
from uuid import uuid4, UUID
...
order_id = uuid.UUID(order.id)  # NameError: 'uuid' not defined

# After
order_id = UUID(order.id)  # OK — UUID imported directly
```

### Error 2: `TypeError: 'user_id' is an invalid keyword argument for Order`

**Symptom:** Same 500 endpoint. Container logs show `TypeError`.

**Root cause:** `Order` model uses `customer_id` as FK column (`customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"))`). Service code passes `user_id=UUID(user_id)` — column doesn't exist.

**Fix:** Resolve `user_id` → `customer_id` via User model lookup before creating Order.

```python
# Resolution pattern
from app.models.user import User
user = await db.get(User, UUID(user_id))
if not user or not user.customer_id:
    raise HTTPException(status_code=400, detail="No customer profile")
customer_id = user.customer_id

# Create order with correct FK
order = Order(customer_id=customer_id, ...)
```

### Error 3: `ValidationError: user_id Field required`

**Symptom:** Same 500 endpoint. Container logs show `ValidationError`.

**Root cause:** `OrderResponse` Pydantic schema declares `user_id: uuid.UUID`. Model now has `customer_id`. `model_validate()` can't serialize because the schema expects a field that doesn't exist.

**Fix:** Change schema field from `user_id` to `customer_id`.

```python
# Before
class OrderResponse(BaseModel):
    user_id: uuid.UUID  # wrong

# After
class OrderResponse(BaseModel):
    customer_id: uuid.UUID  # matches model
```

## Key Lessons

1. **Three layers, one root cause:** Wrong FK column name → cascades through import resolution, model constructor, and serialization schema. Fix all three together.

2. **`uuid.UUID()` vs `UUID()` mismatch is common:** When codegen or LLM-generated code mixes import styles, the error is `NameError` not a semantic bug. Always check import style before debugging UUID operations.

3. **Double UUID conversion:** `uuid.UUID(uuid.UUID(x))` is a common codegen artifact. The inner call converts a string to UUID, the outer call tries to convert a UUID object again. Fix: `UUID(x)` once.

4. **Frontend "Unknown error" → check backend logs:** When JS shows a generic error message, always check container logs first. The actual error is almost always a Python exception, not a frontend bug.

## Files Changed

| File | Change |
|------|--------|
| `app/services/order_service.py` | Fixed 6x `uuid.UUID()` → `UUID()`; added `user_id` → `customer_id` resolution; fixed Order constructor |
| `app/schemas/order.py` | Changed `OrderResponse.user_id` → `customer_id` |

## Verification

After all three fixes: `POST /api/v1/orders/checkout` returns 200 OK with deposit confirmation JSON. Frontend shows success state.

## Related

- See `[references/orm-fk-mismatch-debugging.md](references/orm-fk-mismatch-debugging.md)` for the same pattern on `Membership`.
- See `[references/customer-scoped-data-pattern.md](references/customer-scoped-data-pattern.md)` for the `user_id` → `customer_id` resolution pattern.
