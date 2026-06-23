## SPA Component Interaction Pattern

**Discovered:** UAT testing of vehicle configurator (2026-06)
**Context:** GloryEV CustomerApp — JS configurator (`Configurator` class) rendered on `/vehicle/{id}` pages

### The Problem
`browser_click` on SPA-rendered buttons (multi-step forms, configurators, dynamic components) frequently does nothing. The accessibility tree ref maps to a DOM element, but the click event doesn't propagate to the component's event handler.

### Reliable Approach: dispatchEvent via browser_console
```js
// Generic: click any button with a known selector
document.querySelector('[data-next-step]').dispatchEvent(new MouseEvent('click', {bubbles: true}));

// Multi-step advancement (advance 7 steps)
const cfg = document.getElementById('configurator-section')._configurator;
for (let i = 0; i < 7; i++) {
  const btn = document.querySelector('[data-next-step]');
  if (btn) btn.dispatchEvent(new MouseEvent('click', {bubbles: true}));
}

// Direct method call (when button is miswired)
cfg.proceedToOrder();
```

### Inspecting Component State
```js
// Current step (0-indexed: 0=TRIM, 1=COLOR, ..., 7=REVIEW)
cfg.currentStep

// Form values
cfg.contact   // { email, phone, name, ... }
cfg.shipping  // { line1, city, state, postcode, country, ... }

// Selections
cfg.selection  // { color, wheels, interior, techPackage, ... }
```

### Common Bugs Found
1. **Same data attribute for "Next" and "Place Order"** — Both buttons use `data-next-step=""` → "Place Order" advances to non-existent step 9 instead of submitting. Fix: wire submit button to `proceedToOrder()` directly.
2. **DOM inputs don't update component state** — `browser_type` fills `<input>` elements but `cfg.shipping` stays empty. Component needs `oninput` listeners or manual state sync. Workaround during UAT: `cfg.shipping.line1 = '123 Electric Drive'` etc.
3. **`configureVehicle()` hides section** — First call toggles visibility. Check via: `document.getElementById('configurator-section').style.display`

### UAT Strategy for SPA Flows
1. Open browser → navigate to detail page → call `configureVehicle()`
2. Advance steps with dispatchEvent loops
3. Fill form fields with `browser_type`
4. **Sync DOM→state manually** in console for shipping/contact fields
5. Call `proceedToOrder()` directly
6. Monitor console for API response (success → redirect, error → alert)
7. Verify order appears in `/orders` page

### Automated Configure & Order (Playwright)
For screenshot capture of the 8-step wizard, use the automated flow pattern from `references/playwright-automated-screenshots.md`. The key sequence:
1. Login → navigate to vehicle detail → `configureVehicle()`
2. For each step: `evaluate()` to select option → click "Next" → `screenshot()`
3. Contact step: discover inputs via `query_selector_all('input')`, fill by type attribute
4. Review step: search buttons for "Order" text to find Place Order
5. After placement: check `main.textContent` for "confirmation"/"success" keywords

```python
# Minimal 8-step wizard pattern
for step_name in ['trim', 'color', 'wheel', 'interior', 'tech']:
    await pg.evaluate(f"""const opts=document.querySelectorAll('[class*="{step_name}"]');
        if(opts.length>0) opts[1].click();""")
    await pg.locator('button').filter(has_text='Next').first.click()
    await snap(pg, f'step_{step_name}')
# Contact: fill inputs by type
# Shipping: select option
# Review: search for "Order" button
```

### Authenticated SPA State
The configurator uses `authFetch()` internally. Verify token exists:
```js
localStorage.getItem('access_token')
```
If expired: `cfg` may redirect to `/signin`. Re-login via normal flow.