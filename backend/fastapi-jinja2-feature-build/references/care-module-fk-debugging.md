# Care Module: ForeignKey Debugging Session

## Problem

After creating `CareCase` and `CareEnquiry` models, the API container crash-looped on startup.

**Error:** `NoForeignKeysError: Could not determine join condition between Customer and CareCase — there are no foreign keys linking these tables.`

## Root Cause

Both `CareCase.customer_id` and `CareEnquiry.customer_id` were defined as plain `Uuid` columns **without** `ForeignKey("customers.id")` annotations. SQLAlchemy's `relationship()` on the `Customer` model (`care_cases`, `care_enquiries`) couldn't auto-discover the join.

## Fix

Patched both models to add `ForeignKey`:

```python
# models/care_case.py
customer_id: Mapped[uuid.UUID] = mapped_column(
    Uuid, ForeignKey("customers.id"), nullable=False, index=True
)

# models/care_enquiry.py  
customer_id: Mapped[uuid.UUID] = mapped_column(
    Uuid, ForeignKey("customers.id"), nullable=False, index=True
)
```

## Deployment

```bash
# Copy fixed files to container
docker cp app/models/care_case.py mvp_output-api-1:/app/app/models/care_case.py
docker cp app/models/care_enquiry.py mvp_output-api-1:/app/app/models/care_enquiry.py
docker cp app/dependencies.py mvp_output-api-1:/app/app/dependencies.py

# Drop and recreate tables (FK constraints didn't exist before)
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "
  DROP TABLE IF EXISTS customer_case_messages CASCADE;
  DROP TABLE IF EXISTS customer_cases CASCADE;
  DROP TABLE IF EXISTS customer_enquiries CASCADE;
  DROP TABLE IF EXISTS care_faqs CASCADE;
"

# Restart API
docker compose restart api
```

## Seed Script Bug

`seed_all.py` was creating `Wishlist(user_id=..., ...)` but the `Wishlist` model expects `customer_id`. Same bug pattern as the FK issue — seed data must use `customer_id` for all customer-scoped entities.

**Fix:** Updated `seed_all.py` to build a `customer_lookup` dict and use `customer_id` for `Wishlist`, `CareCase`, `CareEnquiry`, and `CareFAQ`.

## Key Lessons

1. **Every relationship column needs `ForeignKey`** — without it, `NoForeignKeysError` at mapper init.
2. **Seed scripts must use `customer_id`** — not `user_id`, for all customer-scoped entities.
3. **`docker cp` + restart** is the fastest deployment path for model fixes.
4. **Table recreation needed** — dropping and recreating tables ensures FK constraints are properly created in the DB.
