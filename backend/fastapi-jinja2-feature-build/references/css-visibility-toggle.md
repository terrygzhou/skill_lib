# CSS Visibility Toggle — Conditional Rendering Debug Story

## The Problem

Membership page showed only the heading — all content sections were invisible. JS ran successfully (`initMembership` called `classList.remove('hidden')`), but elements stayed `display: none`.

## Root Cause Chain

1. **HTML had no `hidden` class** — sections were hidden by a CSS rule (`.membership-status-card { display: none; }`)
2. **JS removed a class that didn't exist** — `classList.remove('hidden')` was a no-op
3. **Added `.hidden { display: none !important; }` and `:not(.hidden) { display: block; }`** — but the base `display: none` rule had equal/higher specificity and won the cascade
4. **ID selector battle** — `#progress-card { display: none; }` (specificity 1,0,0) beat `#progress-card:not(.hidden) { display: block; }` (specificity 1,0,1) only when `!important` was used

## Final Fix

Three parts working together:

**1. HTML — add `hidden` class to all toggleable sections:**
```html
<div id="membership-card" class="membership-status-card hidden">
<div id="progress-card" class="progress-card hidden">
<div class="rules-section hidden">
<div class="benefits-section hidden">
<div class="rewards-section hidden">
<div class="redeem-section hidden">
```

**2. CSS — two rules, both `!important`:**
```css
.hidden { display: none !important; }

/* Show elements when .hidden is removed */
.membership-status-card:not(.hidden),
#progress-card:not(.hidden),
.rules-section:not(.hidden),
.benefits-section:not(.hidden),
.rewards-section:not(.hidden),
.redeem-section:not(.hidden) {
    display: block !important;
}
```

**3. Remove the base `display: none` rule** for these selectors — it fights with the `:not(.hidden)` rule:
```css
/* BEFORE (conflicting): */
.membership-status-card, #progress-card, .rules-section { display: none; }

/* AFTER: */
/* Base display: none removed. Visibility controlled purely by .hidden class. */
```

**4. JS — simple class toggling:**
```js
// User IS a member — show benefits, hide registration
document.getElementById('registration-section').classList.add('hidden');
document.getElementById('membership-card').classList.remove('hidden');
document.getElementById('progress-card').classList.remove('hidden');
document.querySelector('.rules-section').classList.remove('hidden');
document.querySelector('.benefits-section').classList.remove('hidden');
document.querySelector('.rewards-section').classList.remove('hidden');
document.querySelector('.redeem-section').classList.remove('hidden');
```

## Key Takeaway

When using class-based visibility toggling in SSR templates:
- **Always put the `hidden` class on elements in the HTML**
- **Remove base `display: none` rules** for those elements — they create specificity battles
- Use `!important` on both `.hidden` and `:not(.hidden)` to guarantee the winner
- Verify with `getComputedStyle(element).display` in the console to debug

## Related
- `get_membership` vs `get_or_create_membership` for conditional UI
- See the `membership.html` template and `style.css` in the GloryEV project for a working example.