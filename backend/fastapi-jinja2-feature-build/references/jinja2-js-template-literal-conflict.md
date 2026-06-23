# Jinja2 + JavaScript Template Literal Conflict

## Discovery (2026-06-14, Admin Dashboard E2E Testing)

Every admin list page (customers, vehicles, orders, etc.) rendered with empty table bodies and console error `"Unexpected string"`. Dashboard summary fetch threw `TypeError: Failed to fetch`.

## Root Cause

Jinja2 processes `${...}` as variable interpolation and escapes backticks in template literals. The templates used:

```js
// Template source (looks correct to JS developers)
const url = `{{ base_path }}/api/admin/customers?page=${p}&per_page=25`;
const res = await fetch(url, {
    headers: { 'Authorization': `Bearer ${token}` },
});
```

Jinja2 rendered this as:
```js
const url = '/admin/api/admin/customers?page='; // ${p} consumed
headers: { 'Authorization': 'Bearer ' },        // ${token} consumed
```

Additionally, backtick template literals were escaped to `\`` in the HTML output, producing `SyntaxError`.

## Fix Pattern

Rewrite ALL inline `<script>` blocks in Jinja2 templates to use:
1. `var` declarations (not `const`/`let` with `${}`)
2. String concatenation: `BASE_PATH + '/api/...' + p`
3. `data-href` attribute + delegated click listener for row navigation

```js
// ✅ Safe Jinja2 + JS
const BASE_PATH = '{{ base_path }}';
var url = BASE_PATH + '/api/admin/customers?page=' + p + '&per_page=25';
var res = await fetch(url, {
    headers: { 'Authorization': 'Bearer ' + token }
});
// Row click:
rows += '<tr data-href="' + BASE_PATH + '/detail/' + c.id + '">';
tbody.addEventListener('click', function(e) {
    var tr = e.target.closest('tr');
    if (tr && tr.dataset.href) window.location.href = tr.dataset.href;
});
```

## Affected Files (All Rewritten)
- `app/admin/templates/customers.html`
- `app/admin/templates/vehicles.html`
- `app/admin/templates/vehicle_units.html`
- `app/admin/templates/orders.html`
- `app/admin/templates/bookings.html`
- `app/admin/templates/payments.html`
- `app/admin/templates/care_cases.html`
- `app/admin/templates/service_records.html`
- `app/admin/templates/dashboard.html`

## Lesson

**Never use JS template literals (backtick + `${}`) in inline `<script>` blocks inside Jinja2 templates.** The Jinja2 renderer will consume or corrupt the syntax. Always use string concatenation with `+`.

## Verification

After fix, all 9 admin pages (dashboard + 8 list pages) load with correct data and zero console errors, confirmed via Playwright E2E testing.
