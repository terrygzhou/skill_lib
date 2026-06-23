# Admin Detail Pages — Pattern

## Problem Space
Admin detail pages (customer detail, vehicle unit detail) consistently fail due to three compounding issues:
1. Jinja2 consumes `${}` in inline `<script>` template literals
2. `db.get()` doesn't eager-load relationships in async context
3. Enum fields serialize as enum objects, not strings

## Template Pattern (string concatenation ONLY)

```html
{% extends "base.html" %}
{% block content %}
<div class="container-fluid">
    <a href="{{ base_path }}/list-page" class="btn btn-sm btn-secondary mb-3">&larr; Back</a>
    <h1>Title</h1>
    <div class="card"><div class="card-body" id="detail">Loading...</div></div>
</div>
{% endblock %}
{% block scripts %}
<script>
(function() {
    var BASE_PATH = '{{ base_path }}';
    var entityId = '{{ entity_id }}';
    var token = sessionStorage.getItem('admin_access_token');
    if (!token) {
        fetch(BASE_PATH + '/api/admin/auth/token')
            .then(function(r) { if (r.ok) return r.json(); })
            .then(function(d) { if (d) { token = d.access_token; sessionStorage.setItem('admin_access_token', token); }})
            .catch(function() {});
    }
    fetch(BASE_PATH + '/api/admin/entity/' + entityId, {
        headers: { 'Authorization': 'Bearer ' + token }
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        document.getElementById('detail').innerHTML =
            '<p><strong>Field1:</strong> ' + (data.field1 || 'N/A') + '</p>' +
            '<p><strong>Field2:</strong> ' + (data.field2 || 'N/A') + '</p>';
    })
    .catch(function(ex) {
        console.error('Detail error:', ex);
        document.getElementById('detail').innerHTML = '<p class="text-danger">Failed to load</p>';
    });
})();
</script>
{% endblock %}
```

**Rules:**
- NO template literals (`` `string ${var}` ``) — use `+` concatenation
- NO `const`/`let` — use `var`
- Use IIFE `(function(){ ... })()` to avoid global scope leaks
- Fetch token from `/auth/token` if `sessionStorage` is empty (direct URL access)
- Never redirect to `/login` in catch blocks

## Service Pattern (eager-load relationships)

```python
@staticmethod
async def get_entity(db: AsyncSession, entity_id: str) -> Dict[str, Any]:
    from fastapi import HTTPException
    from sqlalchemy.orm import selectinload
    result = await db.execute(
        select(EntityModel)
        .options(selectinload(EntityModel.related_model))
        .where(EntityModel.id == UUID(entity_id))
    )
    entity = result.scalar_one_or_none()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    d = EntityService._entity_to_dict(entity)
    return EntityDetailResponse(**d).model_dump()

@staticmethod
def _entity_to_dict(e) -> Dict[str, Any]:
    rname = ""
    if e.related_model:
        rname = e.related_model.name
    return {
        "id": str(e.id),
        "field1": e.field1,
        "related_name": rname,
        "status": e.status.value if hasattr(e.status, 'value') else str(e.status),
        "date_field": e.date_field  # None or date, NEVER ""
    }
```

**Rules:**
- Use `select().options(selectinload(...))` — NEVER `db.get()` for detail endpoints with relationships
- Convert enum to string with `.value if hasattr(..., 'value') else str(...)`
- Pass raw DB value (`None`) for nullable date fields — NEVER `""`

## Router Pattern

```python
@router.get("/{entity_id}")
async def get_entity(
    entity_id: str,
    _admin_id = Depends(get_current_admin_id),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await AdminEntityService.get_entity(db, entity_id)
```

## Main.py Route

```python
@app.get("/entity/{entity_id}", response_class=HTMLResponse)
async def page_entity_detail(entity_id: str, request: Request):
    await require_auth(request)
    ctx = get_template_context(request)
    ctx["entity_id"] = entity_id
    return template_response("entity_detail.html", ctx)
```

## Session Log: 2026-06-14
- `customer_detail.html` — Jinja2 `${}` consumption broke all fetch URLs. Rewrote to string concatenation.
- `vehicle_unit_detail.html` — Same `${}` issue + `db.get()` lazy-load error on `unit.vehicle` + enum serialization. Fixed all three.
