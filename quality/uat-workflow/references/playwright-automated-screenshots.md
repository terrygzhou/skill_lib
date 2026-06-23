# Playwright Automated Screenshot Capture

## When to Use

User requests exhaustive mobile app screenshots for demo, UAT evidence, or documentation. Faster than manual browser-tool step-by-step.

## Prerequisites

```bash
pip install --break-system-packages playwright
playwright install chromium
```
Playwright fallback build for unsupported Linux distros works fine (ubuntu24.04-x64).

## Route Discovery (Step 0)

Before screenshotting, discover all routes:
```python
# Via browser_console or curl + JS:
[...document.querySelectorAll('a[href]')].map(a => ({text: a.textContent.trim().replace(/\s+/g,' ').slice(0,40), href: a.href}))
```

This reveals the complete app surface: paths, vehicle UUIDs, auth endpoints.

## Core Script Pattern

```python
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

OUT = Path("/output/dir")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://pop-os:8010"
idx = [0]

def sav(name):
    idx[0] += 1
    return OUT / f"{idx[0]:03d}_{name}.png"

async def snap(pg, name):
    p = sav(name)
    await pg.screenshot(path=p, full_page=True)
    return p

async def capture(pg, name, url, wait=2):
    await pg.goto(url, wait_until="networkidle")
    await asyncio.sleep(wait)
    return await snap(pg, name)

async def main():
    async with async_playwright() as pw:
        br = await pw.chromium.launch(headless=True)
        pg = await br.new_page()
        await pg.set_viewport_size({"width": 390, "height": 844})

        # ... navigate, click, capture ...
        await br.close()

asyncio.run(main())
```

## Mobile Viewport

Use iPhone 15 Pro dimensions: `{"width": 390, "height": 844}`. Set User-Agent header if needed.

## Output Directory

**Always write to `/tmp` first, then copy to final destination.**

GoogleDrive I/O (`~/GoogleDrive/workspace/...`) causes terminal hangs (30–120s timeouts) during Playwright runs. Affects `mkdir`, `rm`, `mv`, `glob`, `ls` on any GoogleDrive-mounted path.

```python
import shutil, glob
# Capture to /tmp
OUT = Path("/tmp/capture_run")
OUT.mkdir(exist_ok=True)

# After all captures done:
DEST = Path("/home/terry/GoogleDrive/workspace/EV_Group/demo")
if DEST.exists():
    shutil.rmtree(DEST)
DEST.mkdir(parents=True)
for f in glob.glob(str(OUT) + "/*.png"):
    shutil.copy2(f, DEST)
```

## Authentication Flow

Login mid-journey: unauthenticated screens → login → authenticated screens → sign out.

```python
async def do_login(pg):
    await pg.goto(f"{BASE}/signin", wait_until="networkidle")
    await asyncio.sleep(1)
    await pg.locator('input[type="email"]').fill("terry.zhou@example.com")
    await pg.locator('input[type="password"]').fill("password123")
    await asyncio.sleep(0.5)
    # get_by_role avoids ambiguity with nav "Sign In" links
    await pg.get_by_role('button', name='Sign In').click()
    await asyncio.sleep(4)
    greeting = await pg.locator('#greeting').inner_text()
    print(f"Greeting: {greeting}")
    return "Terry" in greeting
```

Verify auth via `#greeting` element or URL redirect (e.g., `/dashboard` or `/`).

## Button Interaction Patterns

### `jclick` helper (find-and-click by partial text)
```python
async def jclick(pg, text):
    return await pg.evaluate(
        f"""(t)=>{{const els=document.querySelectorAll('button,a,[role="button"]');for(const el of els){{if(el.textContent.includes(t)){{el.click();return true}}}}return false}}""",
        text
    )
```
Works for: "Configure & Order", "Book Test Drive", "Book Service", "Submit Feedback", "Set Reminder", "New Case", "New Enquiry", "Sign Out", "Verification Code"

### `get_by_role` (preferred, reliable)
```python
btn = pg.get_by_role("button", name="Order Now")
if await btn.count() > 0:
    await btn.click(timeout=3000)
    await asyncio.sleep(1)
```

### JS dispatch for overlay-hidden buttons
```python
await pg.evaluate("""
    (() => {
        const btns = document.querySelectorAll('button');
        for (const b of btns) {
            if (b.textContent.includes('Target Text')) {
                b.click(); return true;
            }
        }
        return false;
    })()
""")
```

### Select dropdowns (avoid `locator().nth()` — not awaitable)
```python
await pg.evaluate("""
    const selects = document.querySelectorAll('select');
    if (selects[1]) { selects[1].value = '50000'; selects[1].dispatchEvent(new Event('change')); }
""")
```

## Configure & Order Wizard Pattern

The vehicle configurator is an 8-step multi-step form: TRIM → COLOR → WHEELS → INTERIOR → TECH → CONTACT → SHIPPING → REVIEW → ORDER.

### Opening the Configurator
The "Configure & Order" button may not trigger navigation. Call the JS function directly:
```python
await pg.evaluate("configureVehicle()")
await asyncio.sleep(2)
```

### Multi-Step Flow (select → advance)
For each step: select an option, then click "Next":
```python
# Step N: Select option, then advance
await pg.evaluate("""
    const opts = document.querySelectorAll('[class*="option_type"]');
    if (opts.length > 0) opts[1].click();  # Second option
""")
await asyncio.sleep(1)
await pg.locator('button').filter(has_text='Next').first.click()
await asyncio.sleep(2)
```

### Contact Form: Field Discovery
When `locator.fill()` fails with `TimeoutError`, discover actual input types:
```python
inputs = await pg.query_selector_all('input')
for inp in inputs:
    type_ = await inp.get_attribute('type')
    if type_ == 'email': await inp.fill('terry.zhou@example.com')
    elif type_ == 'tel': await inp.fill('0412345678')
```

### Safe Form Filling (Critical Pattern)
Invisible elements cause 30s `TimeoutError` hangs. **Always check visibility before filling:**
```python
async def safe_fill(p, selector, value):
    try:
        el = await p.query_selector(selector)
        if el and await el.is_visible():
            await el.fill(value)
            return True
    except:
        pass
    return False

async def fill_by_placeholder(p, keyword, value):
    for i in await p.query_selector_all('input'):
        ph = (await i.get_attribute('placeholder')) or ''
        if keyword.lower() in ph.lower() and await i.is_visible():
            await i.fill(value)
            return True
    return False
```
See `references/playwright-script-deployment.md` for complete safe interaction patterns.

### "Place Order" Button Search
The final submit button may lack a unique label. Search all buttons:
```python
btns = await pg.query_selector_all('button')
for b in btns:
    txt = await b.text_content()
    if 'Order' in txt:
        await b.click()
        await asyncio.sleep(3)
        break
```

### Common Pitfalls

| Issue | Fix |
|-------|-----|
| `Locator` can't be awaited | Don't `await pg.locator("x")`; use `pg.locator("x")` directly or `await pg.query_selector_all()` |
| Button click times out (overlay/not visible) | Use JS evaluate click or `pg.get_by_role().first.click(timeout=3000)` |
| "Configure & Order" button invisible in snapshot | Use JS: `configureVehicle()` |
| Duplicate screenshots from multiple runs | Clean up by removing first-run files before second pass |
| File renaming hangs | Python `glob` approach hangs on some shells; use shell `mv` loop or Python with explicit paths |
| `browser_vision` returns "At most 0 images" quota error | Fallback to Playwright `pg.screenshot()` for bulk capture; `browser_vision` has per-session image limits |
| `python3 << 'EOF'` heredoc with `&` fails | Terminal rejects commands containing `&` as "foreground backgrounding" — use base64 encoding pattern |
| Complex inline Python via `python3 -c "..."` | Use heredoc `python3 << 'EOF'` without `&` characters in the script body |
| Invisible elements cause 30s TimeoutError | Check `element.is_visible()` before `fill()`; use `safe_fill()` helper |
| Script escaping hell (`&`, `\`, `$`, quotes) | Use base64 encoding: encode script, write to `/tmp`, decode+execute |

## Script Deployment Patterns

### Base64 Encoding (Recommended)

When scripts contain `&`, `$`, backticks, or complex multi-line strings, heredocs and inline `-c` fail. Use base64:

```python
# Encode
python3 -c "
import base64
script = open('/tmp/script.py').read()
b = base64.b64encode(script.encode()).decode()
print(b)
" > /tmp/script_b64.txt

# Decode and execute
python3 -c "
import base64
b = open('/tmp/script_b64.txt').read()
s = base64.b64decode(b).decode()
open('/tmp/script.py', 'w').write(s)
"
python3 /tmp/script.py
```

**Why this works**: Base64 contains only `[A-Za-z0-9+/=]` — no shell-special characters.

## Complete Coverage Checklist

For a typical EV customer app:
1. **Home** — landing + scrolled bottom
2. **Browse/Explore** — list view, filters (brand/price/drivetrain), scrolled
3. **Vehicle Details** — each model × 2 (overview + specs bottom)
4. **Configure & Order** — per vehicle
5. **Membership** — tiers/overviews
6. **Bookings** — test drive flow
7. **Orders** — order cards
8. **Garage** — overview, service booking, feedback, reminders
9. **Customer Care** — cases, FAQs, enquiries
10. **Auth** — sign in (password + verification code tabs), sign up flow
11. **Dashboard** — authenticated view (or redirect)
12. **Mobile Nav** — hamburger menu, bottom nav

## Video Recording (Alternative to Screenshots)

For demo walkthroughs, use Playwright's built-in video capture instead of individual screenshots:

```python
async with async_playwright() as pw:
    br = await pw.chromium.launch(headless=True)
    ctx = await br.new_context(
        viewport={'width': 1280, 'height': 900},
        record_video_dir=str(Path('/tmp/ev_video')),
        record_video_size={'width': 1280, 'height': 900}
    )
    pg = await ctx.new_page()
    # ... navigate through journey ...
    await pg.close()
    await ctx.close()
    await br.close()
    # Video is finalized at context close — find *.webm in record_video_dir
```

- **`launch_context` does NOT exist** — use `br = await pw.chromium.launch()` then `ctx = await br.new_context(...)`
- Video is a `.webm` file (VP8/VP9 codec)
- Video is only written/closed when the **page is closed** and then the **context is closed**
- Use `page.evaluate('window.scrollTo(0, y)')` to scroll — **`page.scroll_to()` does not exist** in Playwright async API
- After all captures: copy `.webm` from `/tmp` to final destination (same GoogleDrive I/O rule)

### SPA Routes Are NOT URL-Based

**Configure & Order** and **Test Drive** are triggered by client-side JS functions, NOT by navigating to `/vehicle/<id>/configure` or `/vehicle/<id>/test-drive` (those return 404):

```python
# WRONG: these routes do not exist
await pg.goto(f'{BASE}/vehicle/xxx/configure')  # 404!

# RIGHT: call the JS function from the vehicle detail page
await pg.evaluate('configureVehicle()')
await pg.evaluate('bookTestDrive()')
```

When crawling, discover routes by listing nav links:
```python
links = await pg.evaluate('''
    Array.from(document.querySelectorAll('nav a'))
        .map(a => ({text: a.textContent.trim(), href: a.href}))
''')
```

### Route Behavior Categories

| Route | Unauthenticated Behavior |
|-------|--------------------------|
| `/`, `/browse` | Public — full content |
| `/vehicle/<id>` | Public — full detail |
| `/membership`, `/bookings`, `/orders`, `/dashboard` | **Redirects to `/signin`** |
| `/garage`, `/care` | Public — shows page but action buttons require login |
| `/vehicle/<id>/configure` | **404** (JS-only, not a route) |
| `/vehicle/<id>/test-drive` | **404** (JS-only, not a route) |
| unknown paths | 404 — minimal error page |

### Video Journey Template (with user data)

For demo walkthroughs with specific customer data, use this pattern:

```python
# Data variables — NEVER inline in shell commands
EMAIL = 'terry.zhou@example.com'
PHONE = '0431717191'
ADDR = '20 Gabriella CT, Ringwood, VIC 3134'
NAME = 'Terry Zhou'
CARDNUM = '4444444444444444'  # No spaces
EXP = '12/28'
CVV = '111'

# Usage in form filling:
await p.locator('input[type="email"]').fill(EMAIL)
await p.locator('input[type="tel"]').fill(PHONE)

# For unknown form fields, use placeholder matching:
for i in await p.query_selector_all('input'):
    ph = (await i.get_attribute('placeholder')) or ''
    if 'name' in ph.lower(): await i.fill(NAME)
    if 'card' in ph.lower(): await i.fill(CARDNUM)
    if 'expir' in ph.lower(): await i.fill(EXP)
    if 'cvc' in ph.lower(): await i.fill(CVV)
```

See `references/playwright-script-deployment.md` for safe form interaction helpers and base64 deployment patterns.

### Common Pitfalls

| Issue | Fix |
|-------|-----|
| `launch_context()` | Use `pw.chromium.launch()` → `br.new_context()` |
| Video not written | Close **page** first, then **context**, then **browser** — order matters |
| `record_video_dir` not found | Clean dir before run; video appears after ctx.close() |
| `&` in heredoc script body | Terminal rejects `&` as backgrounding; use base64 encoding |
| `page.scroll_to()` | Use `page.evaluate('window.scrollTo(0, y)')` |
| Video duration too short | Add `asyncio.sleep()` between steps for smooth playback |
| Form TimeoutError | Check `is_visible()` before fill; use safe_fill helpers |

