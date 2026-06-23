---
name: frontend-styling-consistency
description: Align UI styling across pages — shared CSS classes, design tokens, and visual consistency
category: software-development
triggers:
  - apply same UI styling on X page as other pages
  - align page designs
  - unify frontend styling
  - template styling consistency
---

# Frontend Styling Consistency

## Trigger

- User asks to "apply the same UI styling on [Page A] as other pages e.g., [Page B], [Page C]"
- Multiple pages need visual parity (orders, bookings, garage, etc.)
- Shared component styling (cards, forms, badges)

## Resolution Pattern

### 1. Audit Current Styling

Read all relevant templates and `style.css`:

```bash
# Read templates
cat app/templates/orders.html
cat app/templates/bookings.html
cat app/templates/garage.html

# Read CSS
cat app/static/css/style.css
```

### 2. Identify Shared Classes

Ensure pages use the same CSS classes for equivalent components:

| Component | Shared Class | Purpose |
|-----------|--------------|---------|
| Cards | `.order-card` | List item cards |
| Forms | `.booking-form` | Form containers |
| Badges | `.badge` | Status indicators |
| Buttons | `.btn`, `.btn-primary`, `.btn-outline` | Action buttons |
| Page wrapper | `.orders`, `.bookings`, `.garage-page` | Page containers |

### 3. Centralize Styles in CSS

All page-specific styles should live in `style.css`, not inline:

```css
/* Page wrappers — consistent padding */
.orders, .bookings, .garage-page {
    padding: 32px 16px;
}

/* Shared card styling */
.order-card, .booking-card {
    background: var(--bg-card);
    padding: 16px 20px;
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    margin-bottom: 16px;
}

/* Shared form styling */
.booking-form {
    background: var(--bg-card);
    padding: 24px;
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    margin-bottom: 32px;
}
```

### 4. Verify Visual Consistency

After updating CSS, verify all pages render with matching:
- Padding/margins
- Card layouts
- Button styles
- Badge colors
- Heading hierarchy
- Form input styling

## Pitfalls

### 1. Inline Styles Override CSS

Templates with inline styles will override `style.css`. **Fix**: Remove inline styles and move them to the central stylesheet.

### 2. Duplicate Class Names

Different pages may use different class names for the same component (e.g., `garage-page` vs `orders` vs `bookings`). **Fix**: Use a shared base class or ensure all wrapper classes share identical CSS rules.

### 3. Missing CSS Rules

New pages may lack styling for shared components. **Fix**: Ensure `.order-card`, `.booking-card`, `.badge`, `.btn` etc. are defined in `style.css` and referenced in templates.

### 4. Tab Navigation Styling

Pages with tabs (like Garage) need consistent tab styling that matches the app's design language. **Fix**: Style `.garage-tabs`, `.garage-tab`, `.garage-panel` to match the overall UI.

### 4. Browser-based computed style comparison (RECOMMENDED)

When templates use inline `<style>` blocks or design tokens, file-level comparison misses resolved values. Use the browser to get ACTUAL computed styles:

```javascript
// In browser_console, compare two pages
`h1: ${getComputedStyle(document.querySelector('.page h1')).marginBottom}, 
 card: ${getComputedStyle(document.querySelector('.card')).boxShadow}`
```

**Workflow:**
1. Navigate to the baseline page (e.g., `/garage`), extract computed values for target elements
2. Navigate to the target page (e.g., `/care`), extract same properties
3. Compare: any property that differs is a mismatch to fix
4. Fix in template/CSS, deploy, re-verify computed values match

**Properties to compare:**
- Structural: `marginBottom`, `padding`, `gap`, `borderBottom`
- Visual: `backgroundColor`, `color`, `boxShadow`, `borderRadius`
- Typography: `fontSize`, `fontWeight`, `fontFamily`

**Advantage over file diffing:** Resolves CSS custom properties (`var(--shadow)`), inherits cascade correctly, catches inline-style overrides that file-level grep misses.

### 5. CSS-to-HTML class mismatch debugging

**Symptom:** Page renders without styles despite CSS file existing. Styles don't apply because HTML uses class names that don't match any CSS selectors.

**Diagnosis pattern:**
1. Extract all class names from the rendered HTML (via curl or browser devtools)
2. Extract all class selectors from the CSS file
3. Compute the set difference — classes used in HTML but missing from CSS
4. For each missing class, add the corresponding CSS rule to style.css

**Rule:** When a page looks unstyled, the first thing to check is whether the HTML classes have corresponding CSS selectors. A mismatch means the template was refactored but the CSS wasn't updated.

### 6. Page-specific inline CSS redefines global classes (CSS inheritance pitfall)

**Symptom:** Page renders with styles, but inline `<style>` redefines a base class (e.g., `.badge`, `.btn-sm`) that already exists in `style.css`. This creates a maintenance burden — every future change to the global class must be repeated in each page.

**Fix:** Page-specific inline styles should ONLY define page-specific selectors. For shared classes (`.badge`, `.btn`, `.btn-sm`), inherit from global CSS and only add page-specific *variants* (e.g., `.badge.open`, `.badge.resolved`).

**Checklist:**
- Page inline `<style>` defines `.badge` as base class? → Remove base, keep only `.badge.<variant>`
- Page inline `<style>` defines `.btn-sm` with custom padding/font-size? → Use `.btn.btn-sm` (adds flex/gap only) and inherits global sizing
- Page uses non-standard button class (`.btn-secondary`)? → Align to global: `.btn-primary` or `.btn-outline`
- Page cards use `border: 1px solid` instead of `box-shadow: var(--shadow)`? → Align to global shadow convention

### 7. CSS served from stale Docker image

When `style.css` is updated on the host but the page still renders unstyled, the container is serving an older version. **Fix:** `docker compose build <service>` then `docker compose up -d <service>`. See `docker-compose-deployment` skill for the full workflow. Verify with `wc -c` comparison between host and container file sizes.

### 7. Image thumbnail vs cover in vehicle cards

**Symptom:** Vehicle images on home/browse pages look cropped, empty, or invisible.

**Root cause:** `object-fit: cover` crops image content to fill the container, which can hide the subject entirely for wide aspect-ratio images (e.g., car side profiles). Use `object-fit: contain` for thumbnails where the full subject must be visible.

**Correct pattern for vehicle thumbnail cards:**
```css
.vehicle-img {
    height: 200px;           /* fixed height container */
    background: var(--bg-secondary);
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 12px;          /* breathing room around image */
}
.vehicle-img img {
    width: 100%;
    height: 100%;
    object-fit: contain;     /* preserve full aspect ratio */
    border-radius: var(--radius-sm);
}
```

**When to use which:**
- `object-fit: contain` — thumbnails, gallery previews, product cards (subject visibility > fill)
- `object-fit: cover` — hero banners, full-width backgrounds (fill > subject visibility)
- `object-fit: fill` — never use (distorts aspect ratio)

**Debugging invisible images:**
1. Check `img.naturalWidth` — if `0`, the image hasn't loaded or path is wrong
2. Check `img.complete` — if `false`, network still loading
3. Check `getComputedStyle(img).height` — if `0px`, container is collapsed
4. Check `getComputedStyle(img).objectFit` — verify it matches intent

### 8. Dynamic image grid in home page

**Symptom:** Home page shows gradient placeholders instead of actual vehicle images.

**Root cause:** Template uses static CSS gradient as fallback instead of rendering `<img>` tags from API data.

**Fix:** JS template literal must render `<img>` elements with `src` from `v.images[0].image_url`:
```javascript
const grid = document.getElementById('featured-vehicles');
grid.innerHTML = data.vehicles.map(v => {
    const imgSrc = v.images && v.images.length > 0 ? v.images[0].image_url : null;
    return `<a href="/vehicle/${v.id}" class="vehicle-card">
        <div class="vehicle-img"${imgSrc ? '' : ' style="background: linear-gradient(135deg, #2E7D32, #4CAF50)"'}>
            ${imgSrc ? `<img src="${imgSrc}" alt="${v.brand} ${v.model}" loading="lazy">` : ''}
        </div>
        <h3>${v.brand} ${v.model}</h3>
        ...
    </a>`;
}).join('');
```

**Requirements:**
- API `VehicleList` schema must include `images: list[VehicleImageSimple]`
- Service `list_vehicles()` must use `selectinload(Vehicle.images)` to avoid N+1
- Static image paths (`/static/vehicles/...`) must resolve to 200 from the serving host

### 9. Auth-aware header UI (greeting + dashboard + sign out)

**Trigger:** User requests conditional header behavior — greeting text for authenticated users, different nav items for guest vs authenticated state.

**Pattern:**
1. **HTML structure** — `base.html` navbar contains three auth state containers:
   - `<span id="greeting">` — inline greeting text (hidden by default)
   - `<span class="auth-guest">` — guest links (Sign In)
   - `<span class="auth-user">` — authenticated links (Dashboard + Sign Out)

2. **JS IIFE in `base.html`** — On load:
   - Check `localStorage.getItem('access_token')`
   - If token exists: fetch `/api/v1/auth/me`, extract `full_name`, show greeting + auth-user, hide guest
   - If no token: show guest, hide auth-user + greeting
   - Sign Out handler: remove tokens from localStorage, toggle state, redirect to `/`

3. **Schema requirement** — `UserProfile` must include `full_name: str | None = None` so the greeting can display a human-readable name. Seed data must populate `full_name` on User creation.

4. **CSS** — `.greeting` gets `display: none` by default, `white-space: nowrap`, light text color. `.auth-user` gets `inline-flex` with gap when active. Sign-out link turns red on hover.

**Pitfalls:**
- Name fetch 401: If token is stale, `fetch('/api/v1/auth/me')` fails. The `.catch()` handler should fall back to `showAuthState(false)`.
- localStorage stale on logout: Clear ALL token keys (`access_token`, `refresh_token`, `user_name`) on sign out.
- User model missing `full_name`: If `UserProfile` schema doesn't include it, extend the schema and backfill existing DB records via direct SQL.

**See:** `references/auth-header-ui.md` for complete IIFE template.

## Related Skills

- `alembic-migration-portability` — backend DB migrations
- `design-transfer` — cloning external designs

## Support Files

- `references/computed-style-comparison.md` — Browser-based computed style audit workflow with getComputedStyle()
- `references/inline-css-inheritance.md` — Anti-pattern: page-specific inline CSS should not redefine global base classes