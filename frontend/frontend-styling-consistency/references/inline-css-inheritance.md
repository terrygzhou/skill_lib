# Inline CSS Inheritance Anti-Pattern

## Rule

**Page-specific inline `<style>` blocks should NEVER redefine a base class that already exists in `style.css`.** They should ONLY add page-specific variants.

## Anti-Pattern (What NOT to do)

```css
/* ❌ BAD — redefines global .badge in care.html */
.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: capitalize;
}
.badge.new { background: #E3F2FD; color: #1565C0; }
.badge.open { background: #FFF3E0; color: #E65100; }
```

**Problem:** `.badge` already defined in `style.css`. Every future change to badge sizing/padding must be updated in TWO places.

## Pattern (What to do)

```css
/* ✅ GOOD — inherits .badge from style.css, only adds care-specific variants */
.badge.open, .badge.pending { background: #FFF3E0; color: #E65100; }
.badge.in_progress { background: #FFF8E1; color: #F57F17; }
.badge.resolved { background: #E8F5E9; color: #2E7D32; }
.badge.closed { background: #ECEFF1; color: #455A64; }
```

## Common violations to audit

| Page Inline Class | Global Exists? | Fix |
|---|---|---|
| `.badge` (base) | ✅ style.css | Remove base, keep only `.badge.<variant>` |
| `.btn-sm` (custom sizing) | ✅ style.css | Use `.btn.btn-sm` (add flex/gap only, inherit sizing) |
| `.btn-secondary` | ❌ non-standard | Replace with `.btn-outline` (garage convention) |
| `.card` with `border: 1px solid` | ✅ uses `box-shadow` | Switch to `box-shadow: var(--shadow)` |

## Discovery pattern

When reviewing a page for styling consistency:

1. `grep` inline `<style>` for class names
2. Cross-reference against `style.css` for base definitions
3. Any match = potential duplication → remove base from page, keep only variants

## Session origin

Discovered during care.html vs garage.html alignment (June 2026). `.badge`, `.btn-sm`, and card shadow conventions were all locally redefined in care.html, diverging from garage.html baseline.