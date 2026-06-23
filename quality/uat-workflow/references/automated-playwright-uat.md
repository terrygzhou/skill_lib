# Automated Playwright UAT

Run automated browser UAT scripts for repeatable, comprehensive validation.

## Installation

```bash
pip install playwright
python -m playwright install chromium
python -m playwright install-deps chromium  # requires sudo on Linux
```

## Script Structure

```python
#!/usr/bin/env python3
from playwright.sync_api import sync_playwright

BASE = "http://localhost:<port>"
passed = 0
failed = 0

def test(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  ✅ {name}")
    else:
        failed += 1
        print(f"  ❌ {name} {detail}")

def run_uat():
    global passed, failed
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        # T1: Page loads
        print("\n🧪 T1: Page loads correctly")
        page.goto(BASE)
        test("Page title", page.title() == "Expected Title")
        test("Header present", "Expected Header" in page.content())
        test("Form present", page.locator("#form-id").is_visible())
        test("Submit button visible", page.locator('button:has-text("Submit")').is_visible())

        # T2: Form submission
        print("\n🧪 T2: Form submission")
        page.fill("#field1", "value1")
        page.fill("#field2", "value2")
        page.select_option("#dropdown", "option_value")
        page.click('button:has-text("Submit")')
        page.wait_for_timeout(1000)

        result = page.locator("#result-section").is_visible()
        test("Result displayed", result)

        browser.close()

    print(f"\nUAT: {passed} passed, {failed} failed")
    return failed == 0

if __name__ == "__main__":
    import sys
    sys.exit(0 if run_uat() else 1)
```

## Form Interaction Patterns

| Action | Playwright Method | Notes |
|--------|------------------|-------|
| Text input | `page.fill("#id", "text")` | Clears first, then types |
| Select dropdown | `page.select_option("#id", "value")` | Works for `<select>` elements |
| Click button | `page.click('button:has-text("text")')` | More reliable than CSS selectors |
| Wait for element | `page.wait_for_selector("#id")` | Waits until visible |
| Check visibility | `locator.is_visible()` | Returns True/False |
| Get text | `locator.inner_text()` | Returns visible text |

## Dropdown Interaction Issue (browser tool fallback)

When using the **browser tool** (not Playwright), `browser_click` on `<option>` elements inside `<select>` often fails with "Could not compute box model". 

**Workaround using `browser_console`:**
```js
document.querySelector('#overall_condition').value = 'Good';
```

Or use `browser_click` on the combobox first, then click the option by its reference.

## Validation Patterns

```python
# Check numeric value
price = page.locator("#price").inner_text()
price_val = float(price.replace("$", "").replace(",", ""))
test("Price > 0", price_val > 0)

# Compare condition-based results
page.select_option("#condition", "Excellent")
page.click('button:has-text("Submit")')
page.wait_for_timeout(1000)
excellent = float(page.locator("#price").inner_text().replace("$", "").replace(",", ""))

page.select_option("#condition", "Poor")
page.click('button:has-text("Submit")')
page.wait_for_timeout(1000)
poor = float(page.locator("#price").inner_text().replace("$", "").replace(",", ""))

test("Excellent > Poor", excellent > poor)
```

## Running Against Docker Container

Ensure the Docker container is running before launching:
```bash
cd <project> && docker compose up -d --build api
```

Verify it's healthy:
```bash
docker inspect --format='{{.State.Health.Status}}' <container>
curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>/
```

## Integration with pytest

For projects with both API tests and browser UAT:
1. Run `pytest tests/` first (API tests)
2. Run `python uat_browser.py` second (browser UAT)
3. Report combined results: "API: X passed, Browser: Y passed"

## Common Pitfalls

- **Dropdown selection fails**: Use `select_option()` with the exact value attribute, not the display text
- **Race conditions**: Always `wait_for_timeout()` after click before checking results
- **CSS selectors**: Prefer `locator('button:has-text("X")')` over CSS for reliability
- **Headless vs headed**: Scripts run headless by default; use `headless=False` for debugging
- **Page state pollution**: Each test should start fresh or clean previous state