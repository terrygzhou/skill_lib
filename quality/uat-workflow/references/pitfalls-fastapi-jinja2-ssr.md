# UAT Pitfalls — FastAPI + Jinja2 SSR (GloryEV)

## `[object Object]` Error Display Bug

**Symptom:** Form shows `[object Object]` as error text.

**Cause:** Pydantic v2 returns `detail` as `[{loc, msg}]`. JS `data.detail || 'msg'` stringifies to `[object Object]`.

**Fix pattern (use in ALL form handlers — signin, signup, OTP, inline forms):**
```js
if (Array.isArray(data.detail)) {
    message.textContent = data.detail.map(e => e.msg || e).join('; ');
} else {
    message.textContent = (typeof data.detail === 'string') ? data.detail : 'error';
}
```

## Parent `display:none` CSS Trap

**Symptom:** Button click sets child section `display:block` but it's invisible.

**Cause:** Child is nested inside parent div (e.g. `#orderSection`) that has `style="display:none"`. Parent hides it.

**Fix:** Show parent first: `parent.style.display = 'block';` then toggle child.

## Password `min_length=8` in Pydantic Schema

`LoginRequest` enforces `min_length=8`. Test password `pass123` (7 chars) is rejected before bcrypt. Use `password123` or `Pass123456!`.

## Playwright: Wait for JS Redirects

`setTimeout`-based redirects fire after `networkidle`. Use `page.wait_for_url()` with timeout, fallback to `asyncio.sleep(2)`.

## NodeList `.map()` — Use `Array.from()`

`document.querySelectorAll(s).map(...)` fails — use `Array.from(document.querySelectorAll(s)).map(...)`.
