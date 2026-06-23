# Test Drive Booking Flow — UAT Coverage & Fix Notes

## Session: 2026-06-20

### Issues Found

**1. Missing `/book-test-drive` route**
- `vehicle_detail.html` links to `/book-test-drive` but no route existed → 404
- **Fix:** Created `book_test_drive.html` template + `@app.get("/book-test-drive")` in `main.py`

**2. Route shadowing: `/{booking_id}` before `/available-slots`**
- FastAPI matches routes in definition order
- `/{booking_id}` defined BEFORE `/available-slots` → "available-slots" captured as booking_id → 422 int parsing error
- **Fix:** Moved `@router.get("/available-slots")` to TOP of `bookings.py`, before `@router.get("/{booking_id})`
- **General rule:** Always define literal/static routes BEFORE parameterized ones

**3. Pydantic `str` field → `.tzinfo` AttributeError**
- Schema declares `booking_date: str` but endpoint code does `data.booking_date.tzinfo`
- `str` has no `.tzinfo` attribute → 500 crash
- **Fix:** Parse string to datetime first:
```python
try:
    booking_date = datetime.datetime.fromisoformat(data.booking_date)
except ValueError:
    raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
if booking_date.tzinfo is not None:
    booking_date = booking_date.replace(tzinfo=None)
```

**4. localStorage key mismatch**
- `signin.html` saves as `access_token` but `book_test_drive.html` checks `jwt_token`
- **Fix:** Unified to `access_token` across all templates

**5. Missing `/api/v1/dealerships` endpoint**
- Template fetches dealership list from `/api/v1/dealerships` → 404
- **Fix:** Created `dealerships.py` router with list endpoint

### Verification Results

- Available slots endpoint: 16 slots returned (09:00–16:30) ✅
- Booking creation: `GLR-{YYYYMMDDHHMMSS}-{6CHAR}` reference code ✅
- Slot removed from availability after booking: 16→15 slots ✅
- Template renders all vehicles + dealerships dropdown ✅

### UAT Test Cases (updated in verify.py)

20 spec-driven test cases covering:
- Auth: register, login, profile, token expiry
- Vehicles: browse, detail, search, filter
- Bookings: available-slots, create, list, update, cancel
- Orders: create, list, status update
- Dealerships: list by state/city
- Templates: index, browse, signin, register, profile, book-test-drive, hire, membership, support, service-record
- Performance: API latency, DB query count

### Key Files Modified

| File | Action |
|------|--------|
| `app/templates/book_test_drive.html` | Created |
| `app/api/v1/dealerships.py` | Created |
| `app/api/v1/bookings.py` | Fixed route order + date parsing |
| `app/main.py` | Added `/book-test-drive` route + dealerships router |
| `loop_engineering/graph/nodes/verify.py` | Rewrote with 20 UAT cases |
| `loop_engineering/specs/prd.md` | Added test drive spec (REQ-2.4) |
