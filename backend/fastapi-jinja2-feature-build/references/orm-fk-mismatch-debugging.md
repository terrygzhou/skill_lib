# ORM FK Mismatch Debugging — Membership "Network Error"

## Date
2026-06-09

## Symptom
- Frontend: "Network error. Please try again." on membership enrollment
- Backend: `POST /api/v1/membership/join` returns HTTP 500
- Container logs: `AttributeError: type object 'Membership' has no attribute 'user_id'`

## Root Cause
The `Membership` model uses `customer_id` as its FK to `customers.id`, but service/router code referenced `Membership.user_id` which does not exist on the model. The `MembershipReward` child entity uses `user_id` (FK to `users.id`), creating a mixed FK convention within the same feature domain.

## Model Definitions
- `Membership.customer_id` → `ForeignKey("customers.id")` — scoping column
- `MembershipReward.user_id` → `ForeignKey("users.id")` — scoping column
- `MembershipReward.membership_id` → `ForeignKey("memberships.id")` — parent FK

## Fix Applied (3 files)

### 1. `membership_service.py` — Resolve user → customer bridge
```python
@staticmethod
async def resolve_customer_id(user_id: str, db: AsyncSession) -> uuid.UUID:
    """Resolve user_id → customer_id via User.customer_id FK."""
    stmt = select(User).where(User.id == uuid.UUID(user_id))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if not user or not user.customer_id:
        raise HTTPException(status_code=404, detail="Customer profile not linked to this user")
    return user.customer_id
```

Updated methods:
- `get_or_create_membership()` — query by `customer_id` instead of `user_id`
- `get_membership()` — query by `customer_id` instead of `user_id`
- `redeem_points()` — pass `user_id=uuid.UUID(user_id)` to `MembershipReward` (not `membership.user_id`)

### 2. `schemas/membership.py` — Schema alignment
```python
class MembershipResponse(MembershipBase):
    id: uuid.UUID
    customer_id: uuid.UUID  # was: user_id: uuid.UUID
```

### 3. `routers/membership.py` — Response alignment
```python
return {
    "membership_id": membership.id,
    "customer_id": membership.customer_id,  # was: "user_id": membership.user_id
    "tier": membership.tier.value,
    ...
}
```

## Verification
- API: `POST /api/v1/membership/join` → 200 with `membership_id`, `customer_id`, `tier`
- UI: Membership enrollment form submits successfully
- Tested with 2 users (Terry, Julia) — both enrolled successfully

## Key Lesson
When a feature domain has parent entities using `customer_id` and child entities using `user_id`, the service layer must explicitly bridge between them. Never assume all models in a feature use the same FK convention — inspect each model's column definitions individually.
