---
name: membership-enum-casing-bug
description: Enum casing mismatch and reward_type hardcoding bugs found during membership feature build.
---

# Membership Feature — Enum Casing & Service Bugs

## Session: June 06, 2026

### Bug 1: `reward_type` hardcoded in service

**File:** `app/services/membership_service.py` — `redeem_points`

**Problem:** Service always created rewards with `RewardType.VOUCHER`, ignoring the user's selection from the frontend form.

**Root cause:** Function signature was `redeem_points(user_id, points, reward_name, db)` — missing `reward_type` parameter.

**Fix:**
```python
# Before
async def redeem_points(user_id: str, points: int, reward_name: str, db: AsyncSession):
    ...
    reward = MembershipReward(
        ...
        reward_type=RewardType.VOUCHER,  # hardcoded
    )

# After
async def redeem_points(user_id: str, points: int, reward_name: str, reward_type: RewardType, db: AsyncSession):
    ...
    reward = MembershipReward(
        ...
        reward_type=reward_type,  # from user input
    )
```

### Bug 2: Router didn't pass `reward_type`

**File:** `app/routers/membership.py` — `POST /points/redeem`

**Problem:** Router accepted `RewardCreate` body with `reward_type` but didn't pass it to the service.

**Fix:**
```python
# Before
membership, reward_obj = await membership_service.redeem_points(
    user_id, reward.points_cost, reward.reward_name, db
)

# After
membership, reward_obj = await membership_service.redeem_points(
    user_id, reward.points_cost, reward.reward_name, reward.reward_type, db
)
```

### Bug 3: `next_tier_at` type annotation mismatch

**File:** `app/routers/membership.py`

**Problem:** `next_tier_at` was annotated as `uuid.UUID | None` but holds an `int` (points threshold).

**Fix:** Changed to `int | None`.

### Bug 4: `while/else` double-update in `add_points`

**File:** `app/services/membership_service.py`

**Problem:** Python `while/else` executes `else` when the loop condition becomes false — whether the body ran or not. This meant `next_tier_at` was recalculated in both the loop body AND the `else` block.

**Impact:** Not a functional bug (idempotent recalculation), but wasteful and confusing.

### Bug 5: `refreshAccessToken` undefined

**File:** `app/templates/membership.html` (inline script)

**Problem:** Inline JS calls `refreshAccessToken()` on 401, but the function is defined in `main.js`. If `main.js` fails to load or is blocked, `refreshAccessToken` is `undefined` → uncaught exception → blank page.

**Fix:** Inline a lightweight refresh stub in the feature's script block, or ensure `main.js` loads first.

### Verification

```bash
# Test redeem with sufficient points
curl -X POST http://localhost:8010/api/v1/membership/points/redeem \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"reward_type": "discount", "reward_name": "Test", "points_cost": 50}'
```

### API Error Response

When points are insufficient:
```json
{"detail": "Insufficient points"}
```
Returns HTTP 400.

### Key Takeaway

Always verify that:
1. Frontend enum values match backend enum `.value` exactly (case-sensitive)
2. Service methods accept all user-input parameters
3. Router passes all parameters to service
4. Inline scripts don't depend on external JS files for critical functions
