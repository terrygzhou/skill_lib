---
name: hire-payment-flow
description: Hiring feature implementation with payment integration flow.
category: fastapi-jinja2-feature-build
---

# Hire Payment Flow

## Pattern: Application → Payment → Confirmation

### API Design
- `POST /api/v1/hire/` returns `{hiring_number, hiring_id, payment_id, total_payable_today}`
- Payment record created atomically with hiring in the same transaction
- Payment page at `/payment/{payment_id}` auto-detects hiring vs order payments
- After payment, redirect to home page (`/`)

### Frontend Flow (hire_detail.js)
```javascript
// Submit application
const resp = await fetch('/api/v1/hire/', { method: 'POST', body: JSON.stringify(payload) });
if (resp.ok) {
    const result = await resp.json();
    // Store for payment page
    localStorage.setItem('hiring_number', result.hiring_number);
    // Redirect to payment
    window.location.href = `/payment/${result.payment_id}`;
}
```

### Payment Page Auto-Detection (payment.html)
```javascript
let isHiringPayment = false;
const hiringRes = await authFetch('/api/v1/payments/hiring/' + paymentId, { headers: { Authorization: `Bearer ${token}` } });
if (hiringRes.ok) {
    isHiringPayment = true;
    // Render hiring summary
} else {
    // Fall back to order payment
    const res = await authFetch('/api/v1/payments/' + paymentId + '/order', { ... });
}

// Submit payment
const endpoint = isHiringPayment ? `/api/v1/payments/hiring/${paymentId}/complete` : `/api/v1/payments/${paymentId}/process`;
```

### Payment Completion
- Hiring payment: `POST /api/v1/payments/hiring/{id}/complete`
- Order payment: `POST /api/v1/payments/{id}/process`
- Both update payment status to `completed`
- Hiring payment also updates hiring status from `pending` → `approved`

### Database Design
```sql
ALTER TABLE payments ADD COLUMN hiring_id UUID REFERENCES hirings(id);
ALTER TABLE payments ALTER COLUMN order_id DROP NOT NULL;
```
- Payment supports EITHER `order_id` OR `hiring_id` (one non-null)
- Pydantic schema: `order_id: uuid.UUID | None = None`, `hiring_id: uuid.UUID | None = None`

### CSS Pitfall: background vs background-color
**NEVER use `background: var(--color)`** on elements that receive inline `background-image` via JavaScript.
- The shorthand `background` property **overrides** `background-image`.
- Use `background-color: var(--color)` to preserve inline images.
- Symptom: Images set via `element.style.backgroundImage` appear invisible even though `console.log` shows the URL.

### Hireable Vehicle Statuses
```python
hireable_statuses = [
    VehicleUnitStatus.DELIVERED.value,   # Demo/pool vehicles
    VehicleUnitStatus.USED.value,        # Demo units
    VehicleUnitStatus.RETURNED.value,    # Returned from hire
]
```
- **NOT** `ALLOCATED` — allocated = sold to customers, not available for hire
- Only `delivered`, `used`, `returned` units appear in hire listings