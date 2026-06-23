# Stripe Checkout → Local Payment Page Redirect Fix

## Problem

After completing the vehicle configurator checkout, the user was redirected to `https://checkout.stripe.com/pay/test_order_...` instead of the local `/payment/{payment_id}` dummy payment page.

## Root Cause

The **source code was correct** — `order_service.py` line 207 returns:
```python
stripe_url = f"/payment/{payment.id}"
```

But the **running container** had an **older image** with:
```python
stripe_url = f"https://checkout.stripe.com/pay/test_order_{order.id}"
```

The source was committed (`f48e7d6`) but the container was never rebuilt, so it ran stale code.

## Fix

```bash
docker compose up -d --build api
```

This rebuilds the API image from the latest source and recreates the container.

## Verification

```bash
# Confirm container code matches source
docker compose exec api grep -n 'stripe_url' app/services/order_service.py
# Expected output:
# 207:        stripe_url = f"/payment/{payment.id}"

# Confirm payment page loads
curl -s http://localhost:8010/payment/<payment_id> | head -5
```

## Lesson

**Code changes ≠ container changes.** Docker containers run from images. Modifying source files on disk does not affect running containers. Always rebuild with `--build` after code changes. Verify the container's code matches your source before assuming the fix is deployed.

## Related

- `docker-compose-deployment` skill: Standard deployment workflow + pitfall section
- FastAPI trailing-slash redirect (307) — also a deployment gotcha
- See `gloryev-deployment-audit.md` for the full deployment audit
