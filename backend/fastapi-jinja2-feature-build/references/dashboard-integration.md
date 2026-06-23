---
name: dashboard-integration
description: Add feature cards to dashboard with live API count and link.
category: fastapi-jinja2-feature-build
---

# Dashboard Integration

## Pattern: Feature Card with Live API Count

Add a dashboard card that shows the user's count for a feature and links to the feature page.

### Dashboard HTML (`app/templates/dashboard.html`)

```html
<div class="dash-card">
    <h3>🚙 My <FeatureName></FeatureName></h3>
    <p id="<feature>-count">Loading...</p>
    <a href="/<feature>" class="btn-link">Link to feature</a>
</div>
```

### Dashboard JS (in template `{% block scripts %}`)

**Always use `fetchJSON` helper with Bearer token auth:**

```javascript
async function fetchJSON(url) {
    const res = await fetch(url, {
        headers: { 'Authorization': 'Bearer ' + localStorage.getItem('access_token') }
    });
    if (!res.ok) throw new Error(url + ' ' + res.status);
    return await res.json();
}
```

**Use `Promise.allSettled()` — one failing endpoint shouldn't break the whole dashboard:**

```javascript
async function loadDashboard() {
    try {
        const [ordersData, bookingsData, hiringsData] = await Promise.allSettled([
            fetchJSON('/api/v1/orders/'),
            fetchJSON('/api/v1/bookings/'),
            fetchJSON('/api/v1/hire/my-hirings/')
        ]);

        // Orders — returns plain array []
        const orders = ordersData.status === 'fulfilled' ? (ordersData.value || []) : [];
        document.getElementById('order-count').textContent = orders.length + ' order(s)';

        // Bookings — returns {items: [...], total: N}
        const bookings = bookingsData.status === 'fulfilled' ? (bookingsData.value?.items || []) : [];
        document.getElementById('booking-count').textContent = bookings.length + ' booking(s)';

        // Hirings — returns {items: [...], total: N}
        const hirings = hiringsData.status === 'fulfilled' ? (hiringsData.value?.items || []) : [];
        document.getElementById('hiring-count').textContent = hirings.length + ' hiring(s)';
    } catch (err) {
        console.error('Dashboard load error:', err);
    }
}
```

### API Response Shape Awareness

Different endpoints return different shapes — the dashboard JS must handle both:

| Endpoint | Response Shape | Extract pattern |
|---|---|---|
| `/api/v1/orders/` | `[]` (array) | `data \|\| []` |
| `/api/v1/bookings/` | `{items: [], total, page, page_size}` | `data?.items \|\| []` |
| `/api/v1/hire/my-hirings/` | `{items: [], total, page, page_size}` | `data?.items \|\| []` |
| `/api/v1/garage/records/` | `{items: [], total, page, page_size}` | `data?.items \|\| []` |
| `/api/v1/care/cases` | `[]` (array) | `data \|\| []` |

### Route Alias for Dashboard Widget

When the dashboard needs a different endpoint than the default listing, add a dedicated alias:

```python
@router.get("/my-<feature>s/", response_model=FeatureList)
async def list_my_features(
    customer_id: str = Depends(get_customer_id),
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List customer's features (alias for dashboard widget)."""
    result = await feature_service.list_customer_features(customer_id, db, status, page, page_size)
    return FeatureList(
        items=[FeatureResponse.model_validate(f) for f in result["items"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
    )
```

Place the `/my-*` route **before** `/{id}` path parameter routes to avoid FastAPI route shadowing.

### Membership Card Pattern

```html
<div class="dash-card membership-card">
    <h3>🏆 Membership</h3>
    <div class="membership-summary">
        <div class="membership-tier" id="membership-tier">—</div>
        <div class="membership-points" id="membership-points">Loading...</div>
        <div class="membership-progress-bar">
            <div class="membership-progress-fill" id="membership-progress" style="width: 0%"></div>
        </div>
        <div class="membership-next-tier" id="membership-next-tier">—</div>
    </div>
    <a href="/membership" class="btn-link">View details</a>
</div>
```

```javascript
async function loadMembership() {
    try {
        const data = await fetchJSON('/api/v1/membership/profile');
        document.getElementById('membership-tier').textContent = '🏅 ' + (data.tier || '—');
        document.getElementById('membership-points').textContent = (data.points_balance || 0) + ' pts';
        const pct = Math.min(100, Math.round(data.progress_to_next || 0));
        document.getElementById('membership-progress').style.width = pct + '%';
        const remaining = data.next_tier_at ? (data.next_tier_at - data.points_balance) : 0;
        document.getElementById('membership-next-tier').textContent =
            remaining > 0 ? remaining + ' pts to next tier' : 'Max tier reached';
    } catch (err) {
        document.getElementById('membership-tier').textContent = '—';
        document.getElementById('membership-points').textContent = '0 pts';
        document.getElementById('membership-next-tier').textContent = 'Not enrolled';
        document.getElementById('membership-progress').parentElement.style.display = 'none';
    }
}
```

### Order of Operations

1. Add route alias in `routers/<feature>.py` (before `/{id}` routes)
2. Update `app/templates/dashboard.html` card + JS fetch
3. Rebuild container and verify

### Pitfalls

- **Route shadowing**: `/my-hirings/` MUST be defined before `/{hiring_id}` or it hits the ID route with `hiring_id="my-hirings/"` → UUID parse error.
- **Promise.allSettled vs Promise.all**: `Promise.all` fails entirely if one fetch errors. Always use `Promise.allSettled` for dashboard widgets so other cards still render.
- **Response shape mismatch**: Don't assume all endpoints return `{items: []}`. Check each endpoint — some return plain arrays. The `?.items || []` pattern handles both safely.
- **Pagination truncation**: Endpoints with `page_size` or `limit` parameters will return fewer items than the user actually has. For dashboard counts, use a large enough value (`page_size=100`, `limit=100`) to get all records. A `page_size=1` will show "1 record" even if the user has 6 records.
- **Missing Bearer token**: If `fetchJSON` doesn't include the auth header, endpoints that check auth return 401. Always include `'Authorization': 'Bearer ' + localStorage.getItem('access_token')`.
- **"Loading..." stuck**: If a card shows "Loading..." indefinitely, check the network tab for the corresponding API call — 401/500 errors mean the fetch threw and the catch didn't update the DOM.
- **Container clock skew**: If JWT tokens appear expired (e.g., `exp` timestamp in the past relative to host time), check `docker exec mvp_output-api-1 date` — the container clock may have drifted. Rebuild the container (`docker compose up -d --build api`) to reset.
