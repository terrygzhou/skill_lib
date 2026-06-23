# Glory EV — Schema Drift & Checkout Fix

## Session: 2026-06-06

### Problem 1: Checkout redirects to Stripe instead of local payment page

**Symptom:** Clicking "Place Order" navigates to `https://checkout.stripe.com/pay/test_order_...` instead of the local `/payment/{id}` page.

**Root cause:** `order_service.py` in the running container had stale code returning `f"https://checkout.stripe.com/pay/test_order_{order.id}"`. The committed source had been updated to `f"/payment/{payment.id}"` but the container image wasn't rebuilt.

**Fix:**
```bash
docker compose up -d --build api
```
Verified with:
```bash
docker compose exec api grep -n 'stripe_url' app/services/order_service.py
# Expected: stripe_url = f"/payment/{payment.id}"
```

### Problem 2: `UndefinedColumnError` on checkout

**Error log:**
```
sqlalchemy.exc.ProgrammingError: (asyncpg.exceptions.UndefinedColumnError):
  column "stripe_session_id" of relation "payments" does not exist
```

**Root cause:** The `Payment` model defines `stripe_session_id` and `paid_at` columns, but the DB table lacked them. The alembic migration `001_initial.py` was also stale — missing multiple columns across `payments`, `orders`, `order_items`, and `configurations` tables.

**Fix applied:**
1. **Quick fix (DB):**
   ```sql
   ALTER TABLE payments ADD COLUMN stripe_session_id VARCHAR(255);
   ALTER TABLE payments ADD COLUMN paid_at TIMESTAMP WITH TIME ZONE;
   CREATE INDEX ix_payments_stripe_session_id ON payments(stripe_session_id);
   ```
2. **Durable fix (migration):** Updated `001_initial.py` to sync with actual DB schema:
   - `payments`: added `stripe_session_id`, `paid_at`, `refund_reason`, `refund_at`, `processing` status, indexes
   - `orders`: added `configuration_id` FK, `deposit_amount`, renamed `total_amount` → `total_price`, expanded `orderstatus` enum
   - `order_items`: added `selected_options` JSON column
   - `configurations`: restructured to JSON arrays for colors/wheels/interiors/tech_packages

**Commits:**
- `f48e7d6` — UAT-ready MVP (code change: Stripe → local payment URL)
- `1feeebe` — Sync alembic migration with actual DB schema

### Key Takeaways for Future Sessions

1. **Always rebuild containers after code changes** — stale images cause silent mismatches
2. **Always sync migrations with actual DB schema** — `UndefinedColumnError` is the most common ORM-vs-DB mismatch
3. **Compare model ↔ table ↔ migration** as a triad — all three must be consistent
4. **Verify inside the container** after rebuild to confirm the change took effect