## Configurator API Contract

### Endpoint
`POST /api/v1/orders/checkout`

### Auth
Requires valid `access_token` (Bearer in `authFetch()`). If missing, attempts `refreshAccessToken()` → redirects to `/signin` on failure.

### Request Body
```json
{
  "configuration_id": "<uuid>",
  "quantity": 1,
  "contact_email": "user@example.com",
  "contact_phone": "+61...1",
  "shipping_address": {
    "line1": "123 Street",
    "line2": "",
    "city": "Melbourne",
    "state": "VIC",
    "postcode": "3000",
    "country": "Australia"
  },
  "selected_options": {
    "color_name": "Midnight Black",
    "wheels_name": "17\" Alloy",
    "interior_name": "Black Fabric",
    "tech_package_name": null
  }
}
```

### Response (200)
```json
{
  "stripe_session_url": "https://checkout.stripe.com/...",
  // OR (if Stripe not configured)
  "order_id": "<uuid>"
}
```

### Client Behavior
- If `stripe_session_url` present → `window.location.href = url` (redirect to Stripe)
- If no Stripe URL → `window.location.href = '/orders'` (redirect to orders page)
- On error (4xx/5xx) → `alert('Order failed: ...')` + re-enable button

### Common Failure Modes
| Status | Cause | Fix |
|--------|-------|-----|
| 401 | Token expired/invalid | Re-login |
| 422 | Missing required fields (contact/shipping) | Verify cfg.shipping has values |
| 500 | Backend logic error (FK constraint, payment service) | Check API logs |
| No redirect | `stripe_session_url` is null and no fallback | Verify payment service config |