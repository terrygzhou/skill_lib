# Frontend & Payment Patterns

## CSS: Background Image Pitfall

**Problem**: `background:` shorthand resets ALL background properties, including inline `background-image` set dynamically via `style="background-image: url(...)"`.

**Fix**: Use `background-color:` instead of `background:`:
```css
/* ❌ WRONG: resets background-image to none */
.element { background: var(--bg-color); }

/* ✅ RIGHT: preserves inline background-image */
.element { background-color: var(--bg-color); }
```

## Payment Model Extension Pattern

When extending payment support to a new entity type (e.g. hiring, subscriptions):

### Backend
1. **Model** — Add nullable FK to `Payment`:
   ```python
   hiring_id: Mapped[uuid.UUID | None] = mapped_column(
       ForeignKey("hirings.id"), nullable=True, index=True,
   )
   order_id: Mapped[uuid.UUID | None] = mapped_column(
       ForeignKey("orders.id"), nullable=True, index=True,  # Make nullable!
   )
   ```

2. **Schema** — Update `PaymentResponse`:
   ```python
   class PaymentResponse(BaseModel):
       order_id: uuid.UUID | None = None  # nullable
       hiring_id: uuid.UUID | None = None  # new field
   ```

3. **API** — Entity-specific detail endpoint:
   ```python
   @router.get("/hiring/{payment_id}")
   async def get_hiring_payment_detail(payment_id: str, ...):
       # Returns payment + hiring + vehicle context
   ```

4. **Migration** — Create script to add column:
   ```python
   ALTER TABLE payments ADD COLUMN hiring_id UUID REFERENCES hirings(id);
   ALTER TABLE payments ALTER COLUMN order_id DROP NOT NULL;
   ```

### Frontend
5. **Payment page** — Detect type via API fallback:
   ```js
   // Try hiring endpoint first
   const hiringRes = await authFetch('/api/v1/payments/hiring/' + paymentId, ...);
   if (hiringRes.ok) {
       isHiringPayment = true;
       // Show hiring summary with plan, period, etc.
   } else {
       // Fall back to order payment
   }
   ```

6. **Submit redirect** — Use localStorage for state transfer:
   ```js
   // On form submit
   localStorage.setItem('hiring_number', result.hiring_number);
   window.location.href = `/payment/${result.payment_id}`;

   // On payment page
   const hiringNumber = localStorage.getItem('hiring_number');
   localStorage.removeItem('hiring_number'); // Clean up
   ```

### Pitfalls
- **Pydantic validation**: `PaymentResponse` fails when `order_id` is required but payment has `hiring_id` only. Always make both nullable.
- **Payment page context**: The payment page must detect payment type dynamically. Don't hardcode — use API fallback pattern.
- **Hiring status update**: After payment completes, update hiring status from `pending` to `approved` in the same request.

## Frontend Redirect Pattern

When a form submission redirects to another page (e.g. application → payment → confirmation):

1. Submit handler stores state in `localStorage`
2. Redirects to target page via `window.location.href`
3. Target page reads state, clears from `localStorage`
4. After payment success, redirect to confirmation with query params

```js
// Submit handler
localStorage.setItem('hiring_number', result.hiring_number);
window.location.href = `/payment/${result.payment_id}`;

// Payment page (after success)
window.location.href = `/hire/confirmation?hiring_number=${hiringNumber}`;

// Confirmation page
const params = new URLSearchParams(window.location.search);
const hiringNumber = params.get('hiring_number');
```