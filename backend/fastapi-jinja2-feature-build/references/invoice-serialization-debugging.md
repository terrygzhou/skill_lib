# Invoice Serialization Debugging — 2026-06-18

## Problem

`GET /api/v1/garage/invoices/` returned 500 with:
```
PydanticSerializationError: Unable to serialize unknown type: <class 'app.models.invoice.Invoice'>
```

## Root Causes (3 layers)

### 1. Schema-Model Field Mismatch
- **Schema had:** `user_id: uuid.UUID`
- **Model has:** `customer_id: Mapped[uuid.UUID]`
- **Fix:** `user_id` → `customer_id` in `schemas/invoice.py`

### 2. Enum Type Mismatch
- **Schema had:** `status: InvoiceStatus` (Pydantic enum type)
- **DB stores:** lowercase strings (`"pending"`, `"paid"`, `"overdue"`)
- **Fix:** `status: str` — let Pydantic handle the string, don't force enum validation

### 3. Router Returning Raw ORM Objects
- `get_invoice()` returned `return invoice` (raw ORM object)
- `list_invoices_by_record()` returned `result.scalars().all()` (raw ORM objects)
- `mark_invoice_paid()` returned `await garage_service.mark_invoice_paid()` (raw ORM object)
- `generate_invoice()` returned `await garage_service.create_invoice()` (raw ORM object)
- **Fix:** All handlers now use `return InvoiceResponse.model_validate(invoice)`

### 4. Service `list_invoices` Returning ORM Objects in Dict
- Service returned `{"items": [Invoice, Invoice, ...]}` — Pydantic can't serialize ORM objects in dict values
- **Fix:** Serialize to dict in service layer

## Files Modified

1. `schemas/invoice.py` — `user_id` → `customer_id`, `InvoiceStatus` → `str`
2. `routers/service_invoices.py` — Added `import uuid`, `.model_validate()` on all endpoints, dual `""`+`"/"` on list
3. `services/garage_service.py` — Serialized `list_invoices` items to dicts

## Verification

```bash
# Test with auth token
curl -s -H "Authorization: Bearer <token>" http://localhost:8010/api/v1/garage/invoices/
# Returns: 200 with proper JSON items
```

## Pattern for Future

Whenever you see `PydanticSerializationError: Unable to serialize unknown type`:
1. Check if the endpoint handler returns raw ORM objects → add `.model_validate()` or `.model_dump()`
2. Check schema field names against model field names (`customer_id` vs `user_id`)
3. Check enum types — use `str` in schema unless you want strict enum validation
4. Check if ORM objects are nested in dict values → serialize to dicts in service layer
