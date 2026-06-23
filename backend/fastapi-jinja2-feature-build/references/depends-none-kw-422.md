# Depends(None) → kw 422 Error

## Context
Session: GloryEV Customer App — debugging 422 errors on `/care/cases`, `/care/enquiries`, `/garage/bookings`.

## Symptom
All protected endpoints return `HTTP 422: Unprocessable Entity` with:
```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["query", "kw"],
      "msg": "Field required",
      "input": null
    }
  ]
}
```

Zero source code references to `kw` exist anywhere in the codebase.

## Investigation
1. `grep -rn 'kw' app/` — zero results
2. Verified container code matches host — no stale code
3. `curl` with valid JWT returns same 422
4. Tested multiple endpoints — all return same `kw` error
5. Traced dependency chain: protected endpoint → `get_customer_id` → `Depends(None)`

## Root Cause
In `app/dependencies.py`:
```python
async def get_customer_id(
    auth_data: dict = Depends(get_auth_data),
    db: AsyncSession = Depends(None),  # ← THE BUG
) -> str:
    ...
```

`Depends(None)` creates an **unresolvable dependency placeholder**. FastAPI's OpenAPI schema generator cannot resolve `None`, so it injects a phantom query parameter into the validation spec. The parameter name `kw` is an internal artifact of FastAPI's dependency resolution machinery.

## Fix
```python
from app.database import get_db

async def get_customer_id(
    auth_data: dict = Depends(get_auth_data),
    db: AsyncSession = Depends(get_db),  # ← RESOLVED
) -> str:
    ...
```

## Key Lesson
**`Depends(None)` ≠ "no dependency".** It is a broken dependency declaration that corrupts schema generation. If a dependency isn't ready, remove the parameter entirely — don't stub it with `None`.

## Impact
All protected endpoints using `get_customer_id` as a dependency were broken: `/care/cases`, `/care/enquiries`, `/garage/bookings`. Single-line fix resolved all of them.
