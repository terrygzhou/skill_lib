# SQLite Timezone-Naive Datetime Pitfall

## Session: 2026-06-19 — Car Trade-In App

### Bug
`TypeError: can't compare offset-naive and offset-aware datetimes` on `accept_offer` endpoint when comparing `trade_in.offer_expires_at` against `datetime.now(timezone.utc)`.

### Root Cause
SQLAlchemy stores `DateTime(timezone=True)` columns as naive strings in SQLite:
- INSERT: `'2026-06-22 08:49:06.867913'` (no `+00:00` suffix)
- SELECT: Returns naive `datetime.datetime(2026, 6, 22, 8, 49, 6, 867913)` — `tzinfo is None`
- Comparison: `naive_dt < datetime.now(timezone.utc)` crashes

This works fine on PostgreSQL (which stores timezone-aware datetimes correctly), so the bug only surfaces when developing locally with SQLite.

### Fix Applied
```python
if trade_in.offer_expires_at:
    expires = trade_in.offer_expires_at
    if expires.tzinfo is not None:
        expires = expires.replace(tzinfo=None)
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    if expires < now_naive:
        raise HTTPException(status_code=400, detail="...")
```

### When to Watch
Any endpoint that compares stored datetimes against current time on SQLite-backed models:
- Offer expiration checks
- Scheduled appointment time comparisons
- Availability window checks
- Any `DateTime(timezone=True)` column used in inequality comparisons

### Verification
```python
# Confirm SQLite stores naive datetimes
from sqlalchemy import text
result = await db.execute(text("SELECT offer_expires_at FROM trade_in LIMIT 1"))
row = result.scalar()
print(row, type(row), row.tzinfo)  # 2026-06-22 08:49:06.867913 <class 'datetime.datetime'> None
```
