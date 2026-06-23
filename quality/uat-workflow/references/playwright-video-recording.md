# Playwright Video Recording

## When to Use

When the user asks to "record a video of X workflow" or "demo walkthrough". Produces MP4 files for documentation, demos, or UAT evidence.

## Core Pattern

```python
from playwright.sync_api import sync_playwright

ctx = p.chromium.launch_persistent_context(
    user_data_dir="/tmp/hermes-chrome-record",
    headless=True,
    slow_mo=400,  # human-like speed (300-500ms)
    viewport={"width": 1280, "height": 720},
    record_video_dir="/tmp",
    record_video_size={"width": 1280, "height": 720},
)
page = ctx.new_page()
# ... perform actions ...
ctx.close()
```

## Converting webm → mp4

Playwright records `.webm`. Convert with ffmpeg:

```bash
ffmpeg -y -i "/tmp/page@HASH.webm" -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p "/path/to/output.mp4"
```

Find the video file:
```python
videos = [f for f in os.listdir("/tmp") if f.endswith(".webm")]
video_src = os.path.join("/tmp", sorted(videos)[-1])  # most recent
```

## Login Flow

```python
page.goto(f"{BASE}/signin")
page.fill("#pw-email", EMAIL)
page.fill("#pw-password", PASSWORD)
page.click("#pw-login-btn")
# Login redirects to dashboard — wait for the redirect URL
page.wait_for_url("http://localhost:8010/**", timeout=15000)
```

**Pitfall:** `page.wait_for_url("/**/")` fails — Playwright needs a full URL pattern with scheme.

## Form Filling Patterns

### Dropdown selects
```python
page.select_option("#brand-filter", "BYD")
page.select_option("#type-filter", "SUV")
```
**Pitfall:** Filter `id` attributes come from the template (`hire.html`), NOT the label text. Check template for actual `id` values — e.g., body type filter is `#type-filter`, not `#body-filter`.

**CRITICAL:** For dynamically populated dropdowns (options added via JS after an API call, e.g., time slots loaded on date change), `select_option()` fails with `TimeoutError: did not find some options`. Use `page.evaluate()` to set value directly — see `references/playwright-dropdown-selection.md`.

### Plan card selection (JS-rendered)
```python
plan_cards = page.query_selector_all('.plan-card')
for card in plan_cards:
    if 'short' in card.text_content().lower():
        card.click()
        break
```

### Date inputs
```python
tomorrow = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
page.fill("#pickup_date", tomorrow)
```

### Payment form
```python
page.fill("#card-holder", "Terry Zhou")
page.fill("#card-number", "8888888888888888")  # no spaces — input formats
page.fill("#card-expiry", "12/27")
page.fill("#card-cvc", "111")
```

## Common Pitfalls

1. **`wait_for_url` needs full URL** — Use `"http://localhost:8010/**"` not `"/**/"`
2. **Filter IDs are template-specific** — Always check the actual template for element IDs (`#type-filter` vs `#body-filter`)
3. **Video file has hash in name** — Playwright creates files like `page@<hash>.webm`; find by glob
4. **`ctx.close()` required** — Must close context to finalize video file; otherwise file is 0 bytes
5. **`slow_mo` for human-like pacing** — 300-500ms makes video readable; too fast looks robotic
6. **`record_video_dir` must be writable** — Use `/tmp`; user home may have permissions issues
7. **`select_option()` fails on dynamic dropdowns** — When `<select>` options are added by JavaScript after an API call, use `page.evaluate()` to set value directly and dispatch a `change` event. See `references/playwright-dropdown-selection.md`.
8. **`launch_persistent_context()` auto-creates a page** — Access via `ctx.pages[0]` (not `ctx.new_page()` which creates a second page). Safe pattern: `page = ctx.pages[0] if ctx.pages else ctx.new_page()`.
9. **Record to `/tmp` first** — Writing directly to GoogleDrive sync folders causes I/O hangs. Write video to `/tmp`, convert, then copy to destination.

## Script Structure

```python
#!/usr/bin/env python3
import os, random, time, datetime
from playwright.sync_api import sync_playwright

OUTPUT = os.path.expanduser("~/workspace/projects/workflow.mp4")
BASE = "http://localhost:8010"

def run(p):
    ctx = p.chromium.launch_persistent_context(
        user_data_dir="/tmp/hermes-chrome-record",
        headless=True,
        slow_mo=400,
        viewport={"width": 1280, "height": 720},
        record_video_dir="/tmp",
        record_video_size={"width": 1280, "height": 720},
    )
    page = ctx.new_page()
    # ... actions ...
    ctx.close()
    time.sleep(1)  # Wait for video flush
    
    videos = [f for f in os.listdir("/tmp") if f.endswith(".webm")]
    if videos:
        src = os.path.join("/tmp", sorted(videos)[-1])
        os.system(f'ffmpeg -y -i "{src}" -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p "{OUTPUT}"')
        os.remove(src)
        print(f"Saved: {OUTPUT}")

with sync_playwright() as p:
    run(p)
```
