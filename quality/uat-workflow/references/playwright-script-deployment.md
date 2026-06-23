# Playwright Script Deployment & Safe Form Filling

## Problem

When deploying Playwright scripts via terminal, shell escaping issues arise from:
- `&` characters (interpreted as backgrounding command)
- Backticks, `$`, `\` (shell expansion)
- Single/double quote conflicts in heredocs
- Multi-line strings with complex JS evaluation

## Solution: Base64 Encoding Pattern

Encode the entire Python script as base64, then decode and write:

```python
# Step 1: Generate base64
python3 -c "
import base64
script = '''...full script...'''
b = base64.b64encode(script.encode()).decode()
print(b)
" > /tmp/script_b64.txt

# Step 2: Decode and execute
python3 -c "
import base64
b = open('/tmp/script_b64.txt').read()
s = base64.b64decode(b).decode()
open('/tmp/script.py', 'w').write(s)
"
python3 /tmp/script.py
```

### Alternative: Single-pass via pipe

```bash
python3 -c "
import base64
b = open('/tmp/script_b64.txt').read()
s = base64.b64decode(b).decode()
exec(s)
"
```

## Safe Form Filling Patterns

### The Problem

`element.fill()` fails with 30s `TimeoutError` when the target element is:
- Not visible (hidden overlay, disabled, off-screen)
- Not interactive (inside closed modal, non-active tab)
- Not yet rendered (async SPA update)

### Solution: safe_fill Helper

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
```

### Placeholder-Based Field Detection

When field types/IDs are unknown, match by placeholder text:

```python
async def fill_by_placeholder(p, keyword, value):
    for i in await p.query_selector_all('input'):
        ph = (await i.get_attribute('placeholder')) or ''
        if keyword.lower() in ph.lower():
            if await i.is_visible():
                await i.fill(value)
                return True
    return False

# Usage:
await fill_by_placeholder(p, 'email', 'user@example.com')
await fill_by_placeholder(p, 'phone', '0412345678')
await fill_by_placeholder(p, 'card', '4444444444444444')
```

### Form Data Pattern

Pass user data as script variables — never inline in shell:

```python
EMAIL = 'terry.zhou@example.com'
PHONE = '0431717191'
ADDR = '20 Gabriella CT, Ringwood, VIC 3134'
NAME = 'Terry Zhou'
CARDNUM = '4444444444444444'
EXP = '12/28'
CVV = '111'
```

## Button Interaction: safe_click Helpers

### By Text Content

```python
async def click_button(p, keywords):
    for b in await p.query_selector_all('button'):
        txt = await b.text_content()
        if any(k in txt for k in keywords):
            try:
                if await b.is_visible():
                    await b.click()
                    return True
            except:
                pass
    return False

# Usage:
await click_button(p, ['Next'])
await click_button(p, ['Submit', 'Send'])
await click_button(p, ['Pay', 'Confirm'])
```

### By Link/Anchor

```python
async def click_link(p, keywords):
    for l in await p.query_selector_all('a, button'):
        txt = await l.text_content()
        if any(k in txt for k in keywords):
            try:
                if await l.is_visible():
                    await l.click()
                    return True
            except:
                pass
    return False
```

## Complete Journey Script Template

```python
import asyncio, glob, os, shutil
from pathlib import Path
from playwright.async_api import async_playwright

VD = Path('/tmp/video_dir')
shutil.rmtree(VD, ignore_errors=True)
VD.mkdir()
O = Path('/home/terry/GoogleDrive/workspace/EV_Group')
B = 'http://pop-os:8010'
# ... data variables ...

async def sc(p, y, d=1.5):
    await p.evaluate('window.scrollTo(0,' + str(y) + ')')
    await asyncio.sleep(d)

async def safe_fill(p, selector, value):
    # ... see above ...
    
async def click_button(p, keywords):
    # ... see above ...

async def main():
    async with async_playwright() as pw:
        br = await pw.chromium.launch(headless=True)
        ctx = await br.new_context(
            viewport=dict(width=1280, height=900),
            record_video_dir=str(VD),
            record_video_size=dict(width=1280, height=900)
        )
        p = await ctx.new_page()
        
        # Journey steps...
        
        # Finalize video
        await p.close()
        await ctx.close()
        await br.close()
        
        vs = glob.glob(str(VD / '*.webm'))
        if vs:
            src = Path(vs[0])
            dst = O / 'journey.webm'
            shutil.copy2(str(src), str(dst))
            print('DONE:', dst, src.stat().st_size / 1024 / 1024, 'MB')

asyncio.run(main())
```

## Error Recovery Patterns

### Element Not Visible → Try JS Click

```python
# If element.click() fails, fall back to JS
await p.evaluate('Array.from(document.querySelectorAll("button")).find(b=>b.textContent.trim()==="Next").click();')
```

### Multi-Step Form Auto-Advance

```python
async def advance_steps(p, count=5):
    for _ in range(count):
        # Select first option
        opts = await p.query_selector_all('.option-card')
        if opts and await opts[0].is_visible():
            await opts[0].click()
        await asyncio.sleep(0.5)
        # Click Next
        await p.evaluate('Array.from(document.querySelectorAll("button")).find(b=>b.textContent.trim()==="Next").click();')
        await asyncio.sleep(1.5)
```

### Handling 30s TimeoutError

When `fill()` hangs on invisible elements:
1. Add `await el.is_visible()` check
2. Wrap in try/except
3. Use placeholder-based discovery as fallback
4. Add `await asyncio.sleep()` between steps for SPA rendering