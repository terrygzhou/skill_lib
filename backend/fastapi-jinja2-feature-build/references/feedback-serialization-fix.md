# Feedback Feature: Serialization & Case Sensitivity Fixes

## Date
2026-06-12

## Symptoms
1. `GET /api/v1/garage/feedback/` → HTTP 500 Internal Server Error
2. Feedback tab shows "Error: API 500: Internal Server Error"
3. Service Record dropdown on feedback form was empty (no completed records)

## Container Logs
```
pydantic_core._pydantic_core.PydanticSerializationError: 
Unable to serialize unknown type: <class 'app.models.service_feedback.ServiceFeedback'>
```

## Root Causes

### 1. Schema field mismatch — `user_id` vs `customer_id`
`ServiceFeedbackResponse` schema declared `user_id: uuid.UUID` but the model has `customer_id: Mapped[uuid.UUID]`. With `model_config = {"from_attributes": True}`, Pydantic tries to read the `user_id` attribute from the ORM object and fails.

### 2. ORM objects in dict values
`list_feedback()` returned:
```python
return {"items": items, "total": total, ...}  # items = list of ORM objects
```
Pydantic cannot serialize ORM objects nested inside dictionaries, even with `from_attributes`. The serialization adapter only handles direct model returns, not dict values.

### 3. Status filter case sensitivity
Template JS called:
```js
await apiGet('/records/?status=COMPLETED');  // ❌ zero results
```
DB stored lowercase strings (`completed`, not `COMPLETED`), so the filter matched nothing.

## Fixes Applied

### schemas/service_feedback.py
```python
class ServiceFeedbackResponse(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID  # was: user_id: uuid.UUID
    vehicle_id: uuid.UUID
    service_record_id: uuid.UUID
    booking_id: uuid.UUID | None = None
    overall_rating: int
    quality_rating: int
    staff_rating: int
    value_rating: int
    comment: str | None = None
    is_public: bool
    created_at: datetime.datetime

    model_config = {"from_attributes": True}
```

### services/garage_service.py — list_feedback()
```python
async def list_feedback(customer_id: str, db: AsyncSession, ...) -> dict:
    count_query = select(func.count()).where(ServiceFeedback.customer_id == customer_id)
    total = (await db.execute(count_query)).scalar()

    query = (
        select(ServiceFeedback)
        .where(ServiceFeedback.customer_id == customer_id)
        .order_by(ServiceFeedback.created_at.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    result = await db.execute(query)
    items = result.scalars().all()

    items_dict = [
        {
            "id": str(i.id),
            "customer_id": str(i.customer_id),
            "vehicle_id": str(i.vehicle_id),
            "service_record_id": str(i.service_record_id),
            "booking_id": str(i.booking_id) if i.booking_id else None,
            "overall_rating": i.overall_rating,
            "quality_rating": i.quality_rating,
            "staff_rating": i.staff_rating,
            "value_rating": i.value_rating,
            "comment": i.comment,
            "is_public": i.is_public,
            "created_at": i.created_at,
        }
        for i in items
    ]

    return {"items": items_dict, "total": total, "page": page, "page_size": page_size}
```

### templates/garage.html — status filter
```js
// was: await apiGet('/records/?status=COMPLETED');
const data = await apiGet('/records/?status=completed');
```

## Verification
- `GET /api/v1/garage/feedback/` → 200, returns 3 feedback entries
- `GET /api/v1/garage/records/?status=completed` → 200, returns 4 records
- Feedback dropdown shows 4 completed service records:
  - OTA Update — 28 May 2026
  - Tire Rotation — 13 May 2026
  - Battery Health Check — 28 Apr 2026
  - Oil Change — 13 Apr 2026
- Submit feedback form works with star ratings and comment

## Commit
`3d3c05b` — `fix: serialize feedback records properly and fix schema field mismatch`
