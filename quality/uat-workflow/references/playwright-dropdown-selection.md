# Playwright Dropdown Selection — Pitfalls & Workarounds

## Problem

`page.locator("#selector").select_option(label="...")` fails on dynamically populated `<select>` elements with:
```
TimeoutError: did not find some options
```

This happens when options are added to the `<select>` via JavaScript after an API call (e.g., time slots loaded when a date input changes).

## Root Cause

Playwright's `select_option()` waits for the element to be "enabled" and visible, then checks if the target option exists in the DOM. When options are populated asynchronously:
- The `<select>` element exists and is enabled
- But the target `<option>` hasn't been added to the DOM yet
- Or the JS framework re-renders the options in a way Playwright doesn't detect

## Workaround: JavaScript Direct Selection

```python
def select_by_js(page, selector, value):
    """Bypass Playwright's select_option by manipulating the DOM directly."""
    page.evaluate(f"""
        const sel = document.querySelector('{selector}');
        const options = Array.from(sel.options);
        const opt = options.find(o => o.value === '{value}');
        if (opt) {{
            sel.value = opt.value;
            sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }}
    """)
```

**Key details:**
- Dispatch `change` event with `bubbles: true` so any JS listeners still fire
- This works because the API call has already populated the options; you're just bypassing Playwright's safety checks
- Always set `value` (not `label`) since labels may vary by i18n or whitespace

## Alternative Workaround: Explicit Wait for Option Count

If you want to keep using `select_option()`, add an explicit wait for the right number of options:

```python
# Wait for time slots to be populated
for _ in range(30):
    count = page.locator("#booking-time option[value]").count()
    if count > 1:  # More than just the placeholder
        break
    time.sleep(0.5)

# Now safe to select
page.locator("#booking-time").select_option(label="10:00-11:00")
```

**Pitfall:** Even after waiting for options to exist, Playwright may still reject the selection if it doesn't match its internal "enabled" state check. The JS direct approach is more reliable.

## Context Page Handling

`launch_persistent_context()` auto-creates a page (access via `ctx.pages[0]`).
`new_context()` does NOT create a page — you must call `ctx.new_page()`.

Safe pattern:
```python
page = ctx.pages[0] if ctx.pages else ctx.new_page()
```

## Recording Output

Always record to `/tmp` — writing directly to GoogleDrive sync folders causes I/O hangs.

```python
record_video_dir="/tmp"  # Not ~/GoogleDrive/...
# After ctx.close(), video path:
video_path = page.video.path()
```

Then convert and copy:
```python
import subprocess, shutil
ffmpeg -y -i video_path -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p output.mp4
shutil.move(output_mp4, final_destination)
```

## Session Example

Garage service booking workflow: vehicle select → service type → date → time slots → notes → submit → feedback.
- Vehicle/service type selects used static options → `select_option()` worked
- Time slots loaded dynamically via date change event → `select_option()` failed 6 times
- Switched to `select_by_js()` → immediate success
- Feedback record select also used `select_by_js()` for reliability

See also: `references/playwright-video-recording.md` for full video recording patterns.
