# Dashboard Membership Card Pattern

## Session: 2026-06-08

## Implementation

### Dashboard Card HTML (in `app/templates/dashboard.html`)
Added a membership card section that:
1. Shows current membership tier, points balance, and progress to next tier
2. Displays points needed for next tier
3. Includes "View all" link pointing to `/membership`
4. Fetches data dynamically via `fetch('/api/v1/membership/profile')`

### CSS (in `app/static/css/style.css`)
Added `.membership-card` styles:
- Card container with border, padding, rounded corners
- Points progress bar with gradient fill
- Typography for tier name, points balance, and progress percentage

### JavaScript `loadMembership()` function
```javascript
async function loadMembership() {
  const res = await fetch('/api/v1/membership/profile', {
    headers: {'Authorization': 'Bearer ' + localStorage.getItem('token')}
  });
  const data = await res.json();
  // Update DOM with tier, points, progress
}
```

## Deployment Pitfall
After patching `dashboard.html`, the membership card didn't appear in the browser because the container was running an old image. The sequence that fixed it:
1. `docker compose build --no-cache api` — rebuild image to pick up template changes
2. `docker compose up -d api` — recreate container with new image
3. Verify: `docker exec <container> grep -c 'membership-card' /app/app/templates/dashboard.html` → must return > 0
4. Verify: `docker exec <container> grep -c 'loadMembership' /app/app/templates/dashboard.html` → must return > 0
5. `curl -s http://localhost:8010/api/v1/health` → confirm API healthy
6. Browser verify: login → navigate to `/dashboard` → confirm membership card renders

## Rule
**Jinja2 template changes require `docker compose build --no-cache`** — the `COPY . .` layer is cached aggressively. A `docker compose restart` alone reuses the old image. Always verify the container has the updated file before testing in the browser.

## Related
- `app/routers/membership.py` — `/api/v1/membership/profile` endpoint
- `app/templates/membership.html` — full membership page with tiers, benefits, redemption
- `app/static/css/style.css` — `.membership-card` styles
