# Payment Page Debugging: Enriched Endpoint Pattern

**Session:** 2026-06-10 (payment page "Loading order details..." fix)

## Problem
Payment page showed "Loading order details..." forever instead of actual order/payment data.

## Debugging Path

### Step 1: Isolate API failures
Two separate endpoints were failing:
- `GET /api/v1/orders/{id}` → HTTP 403
- `GET /api/v1/payments/{id}` → HTTP 500 (MissingGreenlet)

### Step 2: Diagnose 403 (ownership check)
**Root cause:** `GET /orders/{id}` used `get_current_user_id` which returns User UUID from JWT. But `Order.customer_id` stores Customer UUID. Different UUIDs → comparison always fails → 403.

```python
# BROKEN
user_id: str = Depends(get_current_user_id)  # User UUID
if str(order.customer_id) != user_id:  # Customer UUID ≠ User UUID
    raise HTTPException(403)

# FIXED
customer_id: str = Depends(get_customer_id)  # Customer UUID
if str(order.customer_id) != customer_id:  # Customer UUID == Customer UUID
    pass  # OK
```

### Step 3: Diagnose 500 (MissingGreenlet)
**Root cause:** `order.items` was lazy-loaded. Pydantic `model_validate()` accessed the collection on a closed session → `MissingGreenletError`.

```python
# BROKEN — items not eager-loaded
order = await db.get(Order, UUID(order_id))
return OrderResponse.model_validate(order)  # accesses order.items → crash

# FIXED — selectinload
result = await db.execute(
    select(Order).where(Order.id == UUID(order_id))
    .options(selectinload(Order.items))
)
order = result.scalar_one_or_none()
```

### Step 4: Enriched endpoint pattern
Instead of two failing sequential calls, created a single enriched endpoint:

**Endpoint:** `GET /api/v1/payments/{payment_id}/order`

Returns flattened response with:
- Payment fields (id, amount, status, method)
- Order fields (id, status, total_price, deposit_amount)
- Vehicle info (brand, model, year, price)
- Selected options (from order item)
- Customer info (name, email)

**Key patterns applied:**
1. Ownership verification (`get_customer_id`)
2. Eager loading (`selectinload(Order.items)`)
3. Null-safe rendering (filter `null` values in selected_options)
4. Metadata filtering (exclude `base_price`, `options_total`, `total_price` from options display)

### Step 5: Frontend null-safety
The enriched endpoint returned `selected_options` with null entries (`tech_package: null`). The frontend crashed on `null.name`.

```js
// Fixed — filter nulls and handle string/object values
const picked = Object.entries(detail.selected_options)
    .filter(([k, v]) => k !== 'base_price' && k !== 'options_total' && k !== 'total_price' && v != null);
for (const [key, val] of picked) {
    const label = typeof val === 'object' && val.name ? val.name : val;
    html += `<span class="badge">${key}: ${label}</span>`;
}
```

## Files Changed
- `app/routers/orders.py` — `get_customer_id` for ownership check
- `app/services/order_service.py` — `selectinload(Order.items)` in `get_order()`
- `app/routers/payments.py` — New enriched `/order` endpoint
- `app/schemas/payment_order_detail.py` — PaymentOrderDetail schema
- `app/templates/payment.html` — Uses enriched endpoint, null-safe rendering

## Lessons
- `get_customer_id` vs `get_current_user_id` is the #1 cause of 403 errors
- Missing eager loads cause MissingGreenlet during Pydantic serialization
- Enriched endpoints eliminate sequential fetch cascades and token expiry issues
- Always handle null values in dictionary options from order items