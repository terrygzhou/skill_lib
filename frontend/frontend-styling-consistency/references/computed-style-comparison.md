# Computed Style Comparison (Browser-Based CSS Audit)

## Why browser-based, not file-based?

File-level CSS comparison misses:
- CSS custom property resolution (`var(--shadow)` → actual value)
- Cascade inheritance (global `.card` inherited by `.faq-card`)
- Inline `<style>` overrides that shadow global rules
- Dynamic styles applied by JS

Browser `getComputedStyle()` returns the FINAL resolved value — what the user actually sees.

## Workflow

### Step 1: Baseline page (e.g., `/garage`)

```javascript
// browser_console on baseline page
`h1: ${getComputedStyle(document.querySelector('.garage-page h1')).marginBottom}
 card: ${getComputedStyle(document.querySelector('.booking-form')).boxShadow}
 tab: ${getComputedStyle(document.querySelector('.garage-tab.active')).backgroundColor}
 btn: ${getComputedStyle(document.querySelector('.btn-primary')).padding}`
```

### Step 2: Target page (e.g., `/care`)

```javascript
// browser_console on target page
`h1: ${getComputedStyle(document.querySelector('.care-page h1')).marginBottom}
 card: ${getComputedStyle(document.querySelector('.faq-card')).boxShadow}
 tab: ${getComputedStyle(document.querySelector('.care-tab.active')).backgroundColor}
 btn: ${getComputedStyle(document.querySelector('.btn.btn-primary')).padding}`
```

### Step 3: Compare & fix

Properties that differ → patch template/CSS → deploy → re-verify.

### Step 4: Verification matrix

| Property | Baseline | Target | Match? |
|---|---|---|---|
| h1 marginBottom | 24px | 24px | ✅ |
| card boxShadow | rgba(0,0,0,0.08) 0 2 8 | ... | ✅/❌ |
| tab bg (active) | rgb(46,125,50) | ... | ✅/❌ |

## Properties worth comparing

**Structural:** `marginBottom`, `padding`, `gap`, `borderBottom`, `width`, `maxWidth`
**Visual:** `backgroundColor`, `color`, `boxShadow`, `borderRadius`, `background`
**Typography:** `fontSize`, `fontWeight`, `fontFamily`, `lineHeight`
**Layout:** `display`, `flexDirection`, `alignItems`, `justifyContent`

## Known pitfalls

- Element may not exist on baseline page → check `!!document.querySelector()` first
- Multiple matching elements → use `:first-of-type` or more specific selector
- Container serving stale CSS → verify with `docker cp` + restart or `docker compose build`
- Badge/base class duplicated in page inline style → remove local base, keep only variants