# Configurator: Empty Trims & Price Debug

## Problem
Configuration page showed price = $0.00 despite valid API data.

## Root Cause: Async/Await Race Condition

### The Bug
`Configurator.mount()` is declared `async` and `await`s `_fetchData()` internally. However, `configureVehicle()` called `cfg.mount(root)` **without `await`**, causing the JS engine to continue executing while the fetch was still in flight. At render time:
- `this.trims` was still `[]`
- `this.selection.trim` was `null`
- `_calcTotal()` returned `0`

### The Fix
Two changes:

1. **`vehicle_detail.html`** — Make `configureVehicle()` async and `await` the mount:
```js
async function configureVehicle() {
    // ...
    if (!section._configurator) {
        const cfg = new Configurator(vehicleId);
        await cfg.mount(root);  // ← await ensures data is loaded before continuing
        section._configurator = cfg;
    }
}
```

2. **`configurator.js`** — `await` the `_preloadContact()` call:
```js
async mount(container) {
    // ...
    await this._fetchData();
    this.loaded = true;
    this._selectDefaults();
    await this._preloadContact();  // ← await so render happens after contact load
    this._render();
}
```

### Pattern: async caller → must await
Any time you call an `async` method without `await`, the caller's next line runs **before** the async work completes. This is the #1 cause of `$0.00` price bars, blank data, and "select X first" alerts.

## Original Data Issue (resolved prior session)
The `configurations` table had 0 rows for BYD Atto 3. Seeded via `seed_atto3.sql` with 3 trims (Dynamic $43,990, Premium $48,990, Flagship $55,990).

## psql Seeding Pattern

### Required columns (no defaults)
- `id` → `gen_random_uuid()`
- `created_at` → `now()`
- UUID values need `::uuid` cast
- JSONB columns need `$$...$$` dollar-quoting (avoids `"17\" Alloy` escaping failure)

### Container workflow
```bash
docker compose cp seed_atto3.sql postgres:/seed_atto3.sql
docker compose exec -T postgres psql -U gloryev -d gloryev_uat -f /seed_atto3.sql
```

## Price Fallback: avoiding $0 flicker

### Problem
`_calcTotal()` returned `0` when `this.selection.trim` was `null` (during initial load or after re-render before `_selectDefaults()` runs).

### Fix
```js
_calcTotal() {
    const t = this._getTrim();
    if (!t) {
        // Fallback: use first available trim base_price
        const fallback = this.trims[0];
        if (fallback) return parseFloat(fallback.base_price) || 0;
        return 0;
    }
    let total = parseFloat(t.base_price) || 0;
    // ... add option deltas
    return total;
}
```

## Key Lessons
- Non-Glory vehicles (BYD, Tesla, etc.) are NOT auto-seeded by `seed.py`
- `_selectDefaults()` fails silently when `trims` is `[]` → trim stays `null` → alert fires
- Async rendering gaps should be handled with loading states
- `$$...$$` dollar-quoting is mandatory for JSONB with embedded double quotes
- **Every `async` method call must be `await`ed by its caller** — otherwise the caller races ahead with stale state
- **Event handler scoping:** `_attachEvents()` must query DOM elements from `this.container` (the configurator root), NOT from a generic `el` variable or `document`. When the configurator re-renders, `this.container` always points to the current DOM root. Querying from `document` or a stale reference causes listeners to attach to non-existent elements.
- **Price fallback:** When `trim` is `null`, fall back to `this.trims[0].base_price` instead of returning `0`. This prevents the `$0.00` price bar flicker during loading or step transitions.

### Event Scope Bug
**Symptom:** Next/Back buttons appear clickable but don't advance steps.
**Root cause:** `_attachEvents()` used `el.querySelectorAll('.nav-btn')` where `el` was not the configurator container. After `_render()`, the buttons exist inside `this.container` but the query target was wrong.
**Fix:** Query from `this.container` directly:
```js
_attachEvents() {
    const prevBtn = this.container.querySelector('.nav-prev');
    const nextBtn = this.container.querySelector('.nav-next');
    prevBtn?.addEventListener('click', () => this._prevStep());
    nextBtn?.addEventListener('click', () => this._nextStep());
}
```

## Files
- `mvp_output/seed_atto3.sql` — 3 trims seeded (Dynamic, Premium, Flagship)
- `mvp_output/app/templates/vehicle_detail.html` — `configureVehicle()` made async + await
- `mvp_output/app/static/js/configurator.js` — `mount()` now awaits `_preloadContact()`
