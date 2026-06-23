# Mode B: Spec-vs-Code Gap Analysis (UAT-first)

When the user asks to "check against specs and identify code gaps" or "validate gaps", this is a **live UAT-driven gap analysis** against a running application. Skip the plan.md/tasks.md prerequisite checks.

## Execution Steps

### 0. Pre-Check (DO NOT SKIP)

**Before any UAT, run these checks in order:**

1. **Verify router mounting** — Read `mvp_output/app/main.py` and grep for `include_router`. Every router file in `routers/` must have a corresponding `include_router(...)` call. An unmounted router means ALL its endpoints return 404, even though the code exists. This is the #1 cause of "feature doesn't work" despite code being present. Also check the admin app `admin/main.py` for admin-specific routers.

2. **Login and extract Bearer token** — Do a login POST, extract `access_token`. All protected endpoints return 401 without auth, masking real 404/500 errors. Never interpret a 401 as "endpoint doesn't exist" — it means you forgot the auth header.

3. **Bulk test all endpoints** — Run a quick sweep across all endpoints using a loop:
   ```bash
   for ep in "endpoints/..."; do
     curl -s -o /dev/null -w "%{http_code}" "$base_url/$ep" -H "Authorization: Bearer $token"
   done
   ```
   Test both with and without trailing slashes — FastAPI's `redirect_slashes` can cause 307→500 chains. A 307 is not a passing result; it means the route definition has a trailing slash mismatch.

### 1. Load the spec
- Read `specs/NNN-<feature>/spec.md` — extract all Functional Requirements (FR-###) and their acceptance criteria.

### 2. Read the implementation
- **Router**: `mvp_output/app/routers/<feature>.py` — enumerate all endpoints, their query params and response models.
- **Service**: `mvp_output/app/services/<feature>_service.py` — trace data flow, filter logic, and any TODO/stub code.
- **Models**: `mvp_output/app/models/<feature>.py` — check column names, relationships, nullable fields.
- **Templates**: `mvp_output/app/templates/<feature>.html` — read ALL of it, especially the `<script>` block at the bottom.

### 3. UAT the running application (MANDATORY)
- `browser_navigate` to the page, then `browser_vision` with `annotate=true`.
- Test every filter, dropdown, button, link the spec mentions.
- `curl` every API endpoint the spec lists to check 200 vs 500/404.
- Check `browser_console` for JS errors — silent failures (no console.error but page stuck on "Loading...") are the most common.
- **CRITICAL PATTERN — JS field name mismatch:** Compare every `v.xxx` field access in template JS against the actual API JSON response. Field name mismatches (`v.retail_price` vs `v.price`) are the #1 cause of pages stuck on "Loading...". Read the template `<script>` block, then `curl` the API and diff field names.

### 4. Check for empty DOM containers
- `browser_console` with expression `Array.from(document.querySelectorAll('#container-id')).map(el => ({id: el.id, text: el.textContent.substring(0,100)}))` to detect wireframe containers that JS never populates.

### 5. Produce a 3-tier gap report
- **PASS** ✅ — spec requirement verified working end-to-end
- **FAIL** ❌ — code exists but broken (500 errors, JS crashes, wrong data, field name mismatch)
- **MISSING** ⚠️ — no frontend UI, no backend endpoint, or both

### 6. Register backlog items
- Create `backlog.md` under the feature spec dir if it doesn't exist.
- Use IDs `NNN-B{next}` (e.g. `002-B3`).
- Prioritize: frontend-only quick wins first, then backend-needed items.
- Cross-register in `build/backlog.md` under the correct feature section.
- Update the summary table counts in `build/backlog.md`.

## Common Failure Patterns

| Pattern | Symptom | Root Cause | Fix |
|---------|---------|------------|-----|
| JS field name mismatch | Page stuck on "Loading..." forever | Template JS reads `v.retail_price` but API returns `v.price` | `curl` the API, diff field names against template |
| Missing image placeholder | Blank/white card on browse grid | `image_url=NULL` in DB; no fallback in template | Add placeholder background or car silhouette |
| Empty state not handled | "Checking availability..." displayed indefinitely | DB table is empty; JS never replaces loading text | Add empty-state fallback text in JS |
| Filter missing from UI | API supports filter but no dropdown in template | Template never added the filter `<select>` | Add dropdown, wire to form submission |
| Route mismatch | Browse links to `/vehicles/{id}` but route is `/vehicle/{id}` | `browse.html` href doesn't match `main.py` route | Align href pattern with route definition |
| Router not mounted | All endpoints for a feature return 404 | Router file exists but `include_router()` missing in `main.py` | Add import + `app.include_router(...)` in main.py |
| Trailing slash 307→500 | GET `/cart` → 307, GET `/cart/` → 500 | Router prefix has trailing slash but route doesn't (or vice versa) | Align prefix and route trailing slashes, or disable `redirect_slashes` |
| Method mismatch (405) | GET `/gallery/` returns 405 Method Not Allowed | Router only has POST handler, no GET | Add missing GET endpoint or verify method matches spec |
| Cross-app endpoint mismatch | Endpoint works on admin (8020) but not customer (8010) | Endpoint only registered in `admin/main.py`, not `app/main.py` | Add router registration to both apps or clarify scope |
