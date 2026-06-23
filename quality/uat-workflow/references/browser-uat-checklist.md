## Browser UAT Checklist

**Purpose:** Standardized page coverage for MVP UAT. Adapt paths to project.

### Test Accounts
- Source credentials from seed script: `grep -n "password" seed_all.py`
- Default: `terry.zhou@example.com` / `password123`
- Verify authenticated state with dynamic greeting: "Hello, [Name]"

### Standard Page Set
| # | Page | URL Pattern | What to Verify |
|---|------|------------|----------------|
| 1 | Homepage | `/` | Nav, hero, featured content |
| 2 | Browse/Explore | `/browse` | Vehicle list, filters, images |
| 3 | Vehicle Detail | `/vehicle/{id}` | Specs, gallery, configurator |
| 4 | Customer Care | `/care` | Cases, FAQs, enquiries |
| 5 | Orders | `/orders` | Loading, order cards, status |
| 6 | Profile | `/profile` or `/customers/me` | Editable fields, save |
| 7 | Service Records | `/garage/records` | Booking flow, detail |
| 8 | Garage | `/garage` | Vehicle units, lifecycle |
| 9 | Bookings | `/bookings` | Booking list, detail |

### Execution Pattern
```python
# 1. Navigate + login
browser_navigate(url="http://host:port/")
# Click login, enter credentials, verify greeting

# 2. Test each page
for page in pages:
    browser_navigate(url=f"http://host:port{page.path}")
    browser_snapshot(full=True)
    # Verify: page renders, data loads, no JS errors

# 3. Check console for errors
browser_console()
# Look for 404s, TypeError, undefined references
```

### SPA Component Testing (multi-step forms, configurators)
`browser_click` often doesn't fire JS event listeners on SPA-rendered buttons. Use `browser_console` to dispatch events:

```js
// dispatchEvent always works — even on dynamically rendered buttons
document.querySelector('[data-next-step]').dispatchEvent(new MouseEvent('click', {bubbles: true}));

// Advance through steps
const cfg = document.getElementById('configurator-section')._configurator;
for (let i = 0; i < N; i++) {
  const btn = document.querySelector('[data-next-step]');
  if (btn) btn.dispatchEvent(new MouseEvent('click', {bubbles: true}));
}

// Inspect component state
cfg.currentStep     // 0-indexed step number
cfg.shipping         // { line1, city, state, postcode, country }
cfg.contact          // { email, phone, name }

// Call submission directly when button is miswired
cfg.proceedToOrder()
```

⚠ **Common bug:** "Place Order" button may reuse `data-next-step=""` (same as "Next"), advancing to a non-existent step instead of submitting. Fix: inspect `btn.outerHTML`, call method directly.

⚠ **DOM→State sync:** `browser_type` fills `<input>` elements but may not update component state objects. After typing, verify with `cfg.shipping` and manually sync if empty:
```js
cfg.shipping.line1 = document.querySelector('#address-line1').value;
cfg.shipping.city = document.querySelector('#city').value;
```

See `references/spa-component-interaction.md` for full pattern. See `references/configurator-api-contract.md` for API expectations.

### Reporting Format
- Table: Page | Status (✅/❌) | Notes
- Record counts: Table | Count
- FK integrity: Checks run | Violations | Status
- No verbose paragraphs — user hates verbosity

### Pre-UAT Checks (DO NOT SKIP)

Before any browser testing, run these checks:

1. **Router mounting:** `grep "include_router" mvp_output/app/main.py` — verify every feature's router is registered. Unmounted routers = silent 404 on ALL endpoints.
2. **Auth token:** `curl -s -X POST http://localhost:8010/api/v1/auth/login -H 'Content-Type: application/json' -d '{"email":"test@example.com","password":"Pass123456789!"}'` → extract `access_token`. Use for all protected endpoints.
3. **Bulk endpoint sweep:** Test all endpoints at once to get a status matrix. A 307 means trailing slash mismatch; a 405 means method mismatch; a 401 means auth header missing.

### Common Failure Modes
- **Page hangs:** Check JS console for uncaught exceptions
- **Images broken:** Verify `/static/` paths match seed data
- **404 on detail:** UUID format mismatch or missing seed data
- **Auth redirect:** Token expired or wrong credentials
- **Filter not working:** API endpoint missing trailing slash
- **SPA button no-op:** Use dispatchEvent via browser_console
- **Configurator "Place Order" silent failure:** Button miswired to step-advancer; call `proceedToOrder()` directly
- **Router not mounted:** All endpoints for a feature return 404. `main.py` missing `include_router()` for that router.
- **307→500 chain:** `GET /cart` → 307 redirect → `GET /cart/` → 500. Trailing slash mismatch in router prefix vs route definition.
- **405 method mismatch:** `GET /gallery/` → 405. Route exists but only POST is defined. Check router for all method handlers.
- **JS field name mismatch:** Template reads `v.retail_price` but API returns `v.price`. Page stuck on "Loading..." forever. Fix by curling the API and comparing field names against template JS.

### Visual Verification
- Use `browser_vision` for layout confirmation
- Screenshot key pages as evidence
- Bust cache with `?t=N` param if needed
